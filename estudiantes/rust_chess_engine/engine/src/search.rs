use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use crate::board::Board;
use crate::eval::{evaluate, piece_value};
use crate::movegen::{MoveList, captures, legal_moves};
use crate::time::{Limits, TimeManager};
use crate::tt::TranspositionTable;
use crate::types::*;
use crate::uci::DEFAULT_HASH_MB;

pub struct SearchResult {
    pub best: Move,
    pub score: i32,
    pub depth: u32,
}

pub struct Searcher {
    pub stop: Arc<AtomicBool>,
    pub nodes: u64,
    pub time: Option<TimeManager>,
    pub pv: [[Move; MAX_PLY]; MAX_PLY],
    pub pv_len: [usize; MAX_PLY],
    pub killers: [[Move; 2]; MAX_PLY],
    pub history: [[i32; 64]; 64],
    pub keys: Vec<u64>,
    pub tt: TranspositionTable,
}

impl Searcher {
    pub fn new(stop: Arc<AtomicBool>) -> Self {
        Searcher {
            stop,
            nodes: 0,
            time: None,
            pv: [[0;MAX_PLY];MAX_PLY],
            pv_len: [0;MAX_PLY],
            killers: [[0;2];MAX_PLY],
            history: [[0;64];64],
            keys: Vec::new(),
            tt: TranspositionTable::new(DEFAULT_HASH_MB),
        }
    }

    pub fn clear(&mut self) {
        self.killers = [[0;2];MAX_PLY];
        self.history = [[0;64];64];
        self.tt.clear();
    }

    pub fn search(&mut self, board: &Board, limits: &Limits, game_keys: &[u64]) -> SearchResult {
        self.nodes = 0;
        self.killers = [[0;2];MAX_PLY];
        self.keys = game_keys.to_vec();
        self.time = Some(TimeManager::new(limits,board.side));
        
        let max_depth = limits.depth.unwrap_or(MAX_PLY as u32 -1);
        let mut moves = legal_moves(board);
        let mut best_move = moves.moves[0];
        let mut best_score = -INF;
        let mut reached = 0;

        for row in self.history.iter_mut(){
            for h in row.iter_mut(){
                *h /= 2;
            }
        }

        for depth in 1..=max_depth{
            self.order_moves(board,&mut moves, 0, best_move);

            let mut depth_best_move = moves.moves[0];
            let mut depth_best_score = -INF;
            let mut alpha = -INF;
            let beta = INF;

            for &mv in moves.as_slice(){
                let next = board.make_move(mv);
                self.keys.push(next.hash);
                let score = -self.negamax(&next, depth as i32 -1, -beta, -alpha, 1);
                self.keys.pop();

                if score > depth_best_score {
                    depth_best_score = score;
                    depth_best_move = mv;
                }
                if score > alpha{
                    alpha = score;
                }
            }

        if self.stop.load(Ordering::Relaxed){break;}

        best_move = depth_best_move;
        best_score = depth_best_score;
        reached = depth;

        self.print_info(depth, best_score,best_move);

        if let Some(tm) = &self.time{
            if tm.soft_expired(){break;}
        }
    }

    SearchResult{best: best_move, score: best_score, depth: reached}
    }

    fn negamax(&mut self, board: &Board, depth: i32, mut alpha: i32, beta: i32, ply: usize) -> i32 {
        self.nodes += 1;

        if self.should_stop(){return 0;}
        if ply >= MAX_PLY - 1 {return evaluate(board);}
        if ply > 0 && self.is_draw(board, ply){return 0;}
        let in_check = board.in_check();
        let depth = if in_check {depth + 1} else {depth};
        if depth <= 0 {return self.quiescence(board, alpha, beta, ply)};

        let mut moves = legal_moves(board);
        if moves.len == 0{
            if in_check {return -MATE + ply as i32} else {return 0}
        }
        self.order_moves(board,&mut moves,ply,0);
        for &mv in moves.as_slice(){
            let next = board.make_move(mv);
            self.keys.push(next.hash);
            let score = -self.negamax(&next, depth-1, -beta, -alpha, ply + 1);
            self.keys.pop();
            if score >= beta {
                if Self::is_quiet(mv){
                    if mv !=self.killers[ply][0]{
                        self.killers[ply][1] = self.killers[ply][0];
                        self.killers[ply][0] = mv;
                    }
                    self.history[move_from(mv)][move_to(mv)] += depth * depth;
                }
                return beta;
            }
            if score > alpha {alpha = score;}
        }
        alpha
    }

    fn quiescence(&mut self, board: &Board,mut alpha: i32, beta: i32, ply: usize) -> i32 {
        self.nodes += 1;
        if self.should_stop() {return 0;}
        if ply >= MAX_PLY - 1 {return evaluate(board);}
        if board.in_check(){
            let mut moves = legal_moves(board);
            if moves.len == 0 {return -MATE + ply as i32}
            
            self.order_moves(board, &mut moves, ply, 0);

            for &mv in moves.as_slice(){
                let next_move = board.make_move(mv);
                let score = -self.quiescence(&next_move, -beta, -alpha, ply+1);

                if score >= beta {return beta;}
                if score >= alpha {alpha = score;}
            }
            return alpha;
        }
        let mut caps = captures(board);
        let best_non_capture = evaluate(board);

        if best_non_capture >= beta {return beta;}
        if best_non_capture >= alpha {
            alpha = best_non_capture;
        }

        self.order_moves(board, &mut caps, ply, 0);
        for &mv in caps.as_slice(){
            let next_move = board.make_move(mv);
            let score = -self.quiescence(&next_move, -beta, -alpha, ply+1);

            if score >= beta {return beta;}
            if score >= alpha {alpha = score;}
        }
        return alpha;
    }

    fn move_score(board: &Board, mv: Move) -> i32{
        let attacker = board.squares[move_from(mv)];
        let victim = board.squares[move_to(mv)];
        let mut score = 0;

        if move_flag(mv) == EN_PASSANT{
            score += 10 * piece_value(PAWN) - piece_value(PAWN);
        } else if  victim != EMPTY{
            score += 10 * piece_value(kind(victim)) - piece_value(kind(attacker));
        }

        if move_promo(mv) != EMPTY{
            score += piece_value(move_promo(mv));
        }
        return score;
    }

    fn is_quiet(mv: Move) -> bool {
        let flag = move_flag(mv);
        flag != EN_PASSANT && flag != CAPTURE && move_promo(mv) == EMPTY
    }
    
    fn order_moves(&self, board: &Board, list: &mut MoveList, ply: usize, hash_move: Move) {
        let n = list.len;
        list.moves[0..n].sort_by_key(|&mv|{
            let score = if mv == hash_move{
                1000000
            } else if !Self::is_quiet(mv){
                100000 + Self::move_score(board, mv)
            } else if mv == self.killers[ply][0]{
                90000
            } else if mv == self.killers[ply][1]{
                80000
            } else{
                self.history[move_from(mv)][move_to(mv)].min(70000)
            };
            -score
        });
    }

    fn is_draw(&self, board: &Board, ply: usize) -> bool {
        if board.halfmove >= 100{
            let mated = board.in_check() && legal_moves(board).len == 0;
            
            if !mated {return true;}

            return false;
        }

        let n = self.keys.len();

        for i in 0..n.saturating_sub(1){
            if self.keys[i] == board.hash{return true;}
        }
        return false;
    }

    fn should_stop(&mut self) -> bool {
        if self.nodes % 2048 == 0{
            if let Some(tm) = &self.time{
                if tm.hard_expired(){
                    self.stop.store(true,Ordering::Relaxed);
                }
            }
        }
        self.stop.load(Ordering::Relaxed)
    }

    fn print_info(&self, depth: u32, score: i32, best: Move) {
        let ms = match &self.time{
            Some(tm) => tm.elapsed_ms(),
            None => 0,
        };
        let nps = self.nodes * 1000 / ms.max(1);
        let score_text = if score.abs() >= MATE - MAX_PLY as i32 {
            let n = (MATE - score.abs() + 1) / 2;
            let n = if score > 0 { n } else { -n };
            format!("mate {}", n)
        } else {
            format!("cp {}", score)
        };
        println!("info depth {} score {} nodes {} nps {} time {} pv {}", depth, score_text, self.nodes, nps, ms, move_to_uci(best));
    }
}
