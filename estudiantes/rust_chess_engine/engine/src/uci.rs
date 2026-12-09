use std::io::{self, BufRead};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread::{self, JoinHandle};

use crate::board::Board;
use crate::book::{Book, time_seed};
use crate::movegen::{divide, legal_moves};
use crate::search::Searcher;
use crate::time::Limits;
use crate::tt::{Rng, TranspositionTable};
use crate::types::*;

pub const ENGINE_NAME: &str = "rust_chess_engine";
pub const ENGINE_AUTHOR: &str = "rust_chess_engine team";
pub const DEFAULT_HASH_MB: usize = 16;
pub const MAX_HASH_MB: usize = 1024;

pub struct Uci {
    pub board: Board,
    pub game_keys: Vec<u64>,
    pub stop: Arc<AtomicBool>,
    pub searcher: Option<Searcher>,
    pub thread: Option<JoinHandle<Searcher>>,
    pub hash_mb: usize,
    pub book: Book,
    pub own_book: bool,
    rng: Rng,
    hash_changed: bool,
    clear_pending: bool,
}

pub fn run() {
    let mut uci = Uci::new();
    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        let line = match line {
            Ok(line) => line,
            Err(_) => break,
        };
        if !uci.handle(&line) {
            return;
        }
    }
    uci.handle("quit");
}

impl Default for Uci {
    fn default() -> Self {
        Self::new()
    }
}

impl Uci {
    pub fn new() -> Self {
        let board = Board::from_fen(START_FEN).expect("START_FEN is valid");
        Uci {
            board,
            game_keys: vec![board.hash],
            stop: Arc::new(AtomicBool::new(false)),
            searcher: None,
            thread: None,
            hash_mb: DEFAULT_HASH_MB,
            book: Book::new(),
            own_book: true,
            rng: Rng::new(time_seed()),
            hash_changed: false,
            clear_pending: false,
        }
    }

    pub fn handle(&mut self, line: &str) -> bool {
        let line = line.trim();
        let (command, args) = match line.split_once(char::is_whitespace) {
            Some((command, args)) => (command, args.trim()),
            None => (line, ""),
        };

        match command {
            "" => {}
            "uci" => self.cmd_uci(),
            "isready" => println!("readyok"),
            "ucinewgame" => self.cmd_ucinewgame(),
            "position" => self.cmd_position(args),
            "go" => self.cmd_go(args),
            "stop" => self.cmd_stop(),
            "setoption" => self.cmd_setoption(args),
            "d" => println!("{}", self.board.to_fen()),
            "quit" => {
                self.cmd_stop();
                return false;
            }
            _ => println!("info string unknown command: {}", command),
        }
        true
    }

    fn cmd_uci(&self) {
        println!("id name {}", ENGINE_NAME);
        println!("id author {}", ENGINE_AUTHOR);
        println!("option name Hash type spin default {} min 1 max {}", DEFAULT_HASH_MB, MAX_HASH_MB);
        println!("option name OwnBook type check default true");
        println!("uciok");
    }

    fn cmd_ucinewgame(&mut self) {
        self.finish_search();
        self.clear_pending = true;
    }

    fn cmd_position(&mut self, args: &str) {
        self.finish_search();

        let (setup, moves) = match args.split_once("moves") {
            Some((setup, moves)) => (setup.trim(), moves.trim()),
            None => (args.trim(), ""),
        };

        let parsed = if setup == "startpos" {
            Board::from_fen(START_FEN)
        } else if let Some(fen) = setup.strip_prefix("fen") {
            Board::from_fen(fen.trim())
        } else {
            Err(format!("expected 'startpos' or 'fen', got '{}'", setup))
        };

        let mut board = match parsed {
            Ok(board) => board,
            Err(error) => {
                println!("info string bad position: {}", error);
                return;
            }
        };

        let mut keys = vec![board.hash];
        for text in moves.split_whitespace() {
            match parse_uci_move(&board, text) {
                Some(mv) => {
                    board = board.make_move(mv);
                    keys.push(board.hash);
                }
                None => {
                    println!("info string illegal move '{}', ignoring the rest of the moves", text);
                    break;
                }
            }
        }

        self.board = board;
        self.game_keys = keys;
    }

    fn cmd_go(&mut self, args: &str) {
        self.finish_search();

        let limits = parse_go(args);
        if let Some(depth) = limits.perft {
            self.cmd_perft(depth);
            return;
        }

        if legal_moves(&self.board).len == 0 {
            println!("bestmove 0000");
            return;
        }

        if self.own_book && !limits.infinite {
            if let Some(mv) = self.book.pick(&self.board, &mut self.rng) {
                println!("info string book move");
                println!("bestmove {}", move_to_uci(mv));
                return;
            }
        }

        let board = self.board;
        let keys = self.game_keys.clone();
        let stop = Arc::clone(&self.stop);
        let existing = self.searcher.take();
        let resize = self.hash_changed;
        let clear = existing.is_some() && self.clear_pending;
        let hash_mb = self.hash_mb;
        self.hash_changed = false;
        self.clear_pending = false;
        self.stop.store(false, Ordering::Relaxed);

        let handle = thread::spawn(move || {
            let mut searcher = match existing {
                Some(searcher) => searcher,
                None => Searcher::new(stop),
            };
            if resize {
                searcher.tt = TranspositionTable::new(hash_mb);
            }
            if clear {
                searcher.clear();
            }

            let result = searcher.search(&board, &limits, &keys);
            let best = checked_bestmove(&board, result.best);
            println!("bestmove {}", move_to_uci(best));
            searcher
        });
        self.thread = Some(handle);
    }

    fn cmd_stop(&mut self) {
        self.finish_search();
    }

    fn cmd_setoption(&mut self, args: &str) {
        let tokens: Vec<&str> = args.split_whitespace().collect();
        let name_at = tokens.iter().position(|&t| t == "name");
        let value_at = tokens.iter().position(|&t| t == "value");

        let name = match name_at {
            Some(i) => {
                let end = match value_at {
                    Some(v) if v > i => v,
                    _ => tokens.len(),
                };
                tokens[i + 1..end].join(" ")
            }
            None => {
                println!("info string setoption needs 'name'");
                return;
            }
        };
        let value = match value_at {
            Some(v) => tokens[v + 1..].join(" "),
            None => String::new(),
        };

        match name.to_lowercase().as_str() {
            "hash" => match value.parse::<usize>() {
                Ok(mb) if (1..=MAX_HASH_MB).contains(&mb) => {
                    self.finish_search();
                    self.hash_mb = mb;
                    self.hash_changed = true;
                }
                _ => println!("info string Hash must be a number from 1 to {}", MAX_HASH_MB),
            },
            "ownbook" => match value.to_lowercase().as_str() {
                "true" => self.own_book = true,
                "false" => self.own_book = false,
                _ => println!("info string OwnBook must be true or false"),
            },
            _ => println!("info string unknown option: {}", name),
        }
    }

    fn cmd_perft(&self, depth: u32) {
        let mut total = 0;
        for (mv, count) in divide(&self.board, depth) {
            println!("{}: {}", move_to_uci(mv), count);
            total += count;
        }
        if depth == 0 {
            total = 1;
        }
        println!();
        println!("Nodes searched: {}", total);
        println!();
    }

    fn finish_search(&mut self) {
        if let Some(handle) = self.thread.take() {
            self.stop.store(true, Ordering::Relaxed);
            match handle.join() {
                Ok(searcher) => self.searcher = Some(searcher),
                Err(_) => {
                    self.searcher = None;
                    self.hash_changed = true;
                    println!("info string the search thread stopped with an error (see stderr)");
                }
            }
        }
    }
}

fn checked_bestmove(board: &Board, best: Move) -> Move {
    let legal = legal_moves(board);
    if legal.as_slice().contains(&best) {
        return best;
    }
    let fallback = legal.moves[0];
    println!("info string search returned no legal move, playing {}", move_to_uci(fallback));
    fallback
}

fn number_after(tokens: &[&str], i: usize) -> Option<u64> {
    let text = tokens.get(i + 1)?;
    let value: i64 = text.parse().ok()?;
    Some(value.max(0) as u64)
}

pub fn parse_go(args: &str) -> Limits {
    let mut limits = Limits::default();
    let tokens: Vec<&str> = args.split_whitespace().collect();
    let mut i = 0;

    while i < tokens.len() {
        let value = number_after(&tokens, i);
        let mut takes_value = true;
        match tokens[i] {
            "depth" => limits.depth = value.map(|v| v.max(1) as u32),
            "movetime" => limits.movetime = value,
            "wtime" => limits.wtime = value,
            "btime" => limits.btime = value,
            "winc" => limits.winc = value.unwrap_or(0),
            "binc" => limits.binc = value.unwrap_or(0),
            "movestogo" => limits.movestogo = value,
            "perft" => limits.perft = value.map(|v| v as u32),
            "infinite" => {
                limits.infinite = true;
                takes_value = false;
            }
            _ => takes_value = false,
        }
        i += if takes_value { 2 } else { 1 };
    }
    limits
}

pub fn parse_uci_move(board: &Board, text: &str) -> Option<Move> {
    let from = parse_square(text.get(0..2)?)?;
    let to = parse_square(text.get(2..4)?)?;
    let promo = match text.get(4..)?.to_ascii_lowercase().as_str() {
        "" => EMPTY,
        "q" => QUEEN,
        "r" => ROOK,
        "b" => BISHOP,
        "n" => KNIGHT,
        _ => return None,
    };

    for &mv in legal_moves(board).as_slice() {
        if move_from(mv) == from && move_to(mv) == to && move_promo(mv) == promo {
            return Some(mv);
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    fn board(fen: &str) -> Board {
        Board::from_fen(fen).unwrap()
    }

    #[test]
    fn go_movetime_and_depth() {
        let l = parse_go("movetime 1000");
        assert_eq!(l.movetime, Some(1000));
        assert_eq!(l.depth, None);
        assert_eq!(parse_go("depth 8").depth, Some(8));
        assert!(parse_go("infinite").infinite);
        assert_eq!(parse_go("perft 5").perft, Some(5));
    }

    #[test]
    fn go_clock() {
        let l = parse_go("wtime 59000 btime 61000 winc 2000 binc 1000 movestogo 20");
        assert_eq!(l.wtime, Some(59000));
        assert_eq!(l.btime, Some(61000));
        assert_eq!(l.winc, 2000);
        assert_eq!(l.binc, 1000);
        assert_eq!(l.movestogo, Some(20));
        assert_eq!(l.movetime, None);
    }

    #[test]
    fn go_odd_input() {
        assert_eq!(parse_go("wtime -150 btime 1000").wtime, Some(0));
        assert_eq!(parse_go("ponder wtime 5000").wtime, Some(5000));
        assert_eq!(parse_go("depth").depth, None);
        assert_eq!(parse_go("").depth, None);
        assert!(!parse_go("").infinite);
    }

    #[test]
    fn uci_moves_match_legal_moves() {
        let start = board(START_FEN);
        let e4 = parse_uci_move(&start, "e2e4").unwrap();
        assert_eq!(move_flag(e4), DOUBLE_PUSH);
        assert_eq!(move_to_uci(e4), "e2e4");
        assert_eq!(parse_uci_move(&start, "e2e5"), None);
        assert_eq!(parse_uci_move(&start, "e7e5"), None);
        assert_eq!(parse_uci_move(&start, "zz"), None);
        assert_eq!(parse_uci_move(&start, ""), None);
        assert_eq!(parse_uci_move(&start, "é4e5"), None);
        assert_eq!(parse_uci_move(&start, "0000"), None);
    }

    #[test]
    fn uci_castling_and_promotion() {
        let castle = parse_uci_move(&board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), "e1g1").unwrap();
        assert_eq!(move_flag(castle), CASTLE);

        let promo = board("3r4/4P3/8/8/8/8/8/K6k w - - 0 1");
        assert_eq!(move_promo(parse_uci_move(&promo, "e7e8q").unwrap()), QUEEN);
        assert_eq!(move_promo(parse_uci_move(&promo, "e7d8n").unwrap()), KNIGHT);
        assert_eq!(move_flag(parse_uci_move(&promo, "e7d8n").unwrap()), CAPTURE);
        assert_eq!(parse_uci_move(&promo, "e7e8"), None);
        assert_eq!(parse_uci_move(&promo, "e7e8k"), None);

        let ep = board("rnbqkbnr/ppp2ppp/4p3/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3");
        assert_eq!(move_flag(parse_uci_move(&ep, "e5d6").unwrap()), EN_PASSANT);
    }

    #[test]
    fn position_startpos_with_moves() {
        let mut uci = Uci::new();
        uci.handle("position startpos moves e2e4 e7e5 g1f3");
        assert_eq!(uci.board.to_fen(), "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2");
        assert_eq!(uci.game_keys.len(), 4);
    }

    #[test]
    fn position_fen_with_moves() {
        let mut uci = Uci::new();
        uci.handle("position fen r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1 moves e1g1 e8c8");
        assert_eq!(uci.board.to_fen(), "2kr3r/8/8/8/8/8/8/R4RK1 w - - 2 2");
        uci.handle("position fen 8/8/8/4k3/8/8/8/4K3 b - - 3 40");
        assert_eq!(uci.board.to_fen(), "8/8/8/4k3/8/8/8/4K3 b - - 3 40");
        assert_eq!(uci.game_keys.len(), 1);
    }

    #[test]
    fn bad_position_keeps_the_old_board() {
        let mut uci = Uci::new();
        uci.handle("position startpos moves e2e4");
        let before = uci.board.to_fen();
        uci.handle("position fen not/a/fen w - - 0 1");
        assert_eq!(uci.board.to_fen(), before);
        uci.handle("position nonsense");
        assert_eq!(uci.board.to_fen(), before);
    }

    #[test]
    fn illegal_move_stops_the_move_list() {
        let mut uci = Uci::new();
        uci.handle("position startpos moves e2e4 e2e4 d7d5");
        assert_eq!(uci.board.to_fen(), "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1");
        assert_eq!(uci.game_keys.len(), 2);
    }

    #[test]
    fn setoption_ownbook() {
        let mut uci = Uci::new();
        assert!(uci.own_book);
        uci.handle("setoption name OwnBook value false");
        assert!(!uci.own_book);
        uci.handle("setoption name OwnBook value true");
        assert!(uci.own_book);
        uci.handle("setoption name OwnBook value maybe");
        assert!(uci.own_book);
    }

    #[test]
    fn book_knows_the_start_position() {
        let uci = Uci::new();
        assert!(uci.book.moves.contains_key(&uci.board.hash));
    }

    #[test]
    fn setoption_hash() {
        let mut uci = Uci::new();
        uci.handle("setoption name Hash value 64");
        assert_eq!(uci.hash_mb, 64);
        uci.handle("setoption name Hash value 0");
        assert_eq!(uci.hash_mb, 64);
        uci.handle("setoption name Hash value lots");
        assert_eq!(uci.hash_mb, 64);
    }

    #[test]
    fn quit_ends_the_loop() {
        let mut uci = Uci::new();
        assert!(uci.handle("isready"));
        assert!(uci.handle("ucinewgame"));
        assert!(uci.handle("stop"));
        assert!(uci.handle("unknown"));
        assert!(!uci.handle("quit"));
    }
}
