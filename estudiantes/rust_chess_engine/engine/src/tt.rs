use std::sync::LazyLock;

use crate::board::Board;
use crate::types::{BLACK, EMPTY, Move, col};

pub struct Rng {
    pub state: u64,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        Rng {state: seed}
    }

    pub fn next_u64(&mut self) -> u64 {
        self.state ^= self.state << 13;
        self.state ^= self.state >> 7;
        self.state ^= self.state << 17;
        self.state
    }
}

pub struct Zobrist {
    pub pieces: [[u64; 64]; 15],
    pub black_to_move: u64,
    pub castling: [u64; 16],
    pub ep_file: [u64; 8],
}

impl Zobrist {
    pub fn new() -> Self {
        let mut rng = Rng::new(67);
        let mut pieces = [[0u64;64];15];

        for p in 0..15{
            for sq in 0..64{
                pieces[p][sq] = rng.next_u64();
            }
        }
        let black_to_move = rng.next_u64();
        let mut castling = [0u64;16];

        for i in 0..16{
            castling[i] = rng.next_u64();
        }
        let mut ep_file =[0u64;8];

        for f in 0..8{
            ep_file[f] = rng.next_u64();
        }

        Zobrist { pieces, black_to_move, castling, ep_file }
    }

    pub fn hash(&self, board: &Board) -> u64 {
        let mut h = 0;

        for sq in 0..64{
            let piece = board.squares[sq];
            if piece != EMPTY { h^= self.pieces[piece as usize][sq]}
        }
        if board.side == BLACK{h^= self.black_to_move;}

        h^= self.castling[board.castling as usize];

        if let Some(ep) = board.ep{
            h ^= self.ep_file[col(ep)];
        }
        return h
    }
}

pub static ZOBRIST: LazyLock<Zobrist> = LazyLock::new(Zobrist::new);

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Bound {
    Exact,
    Lower,
    Upper,
}

#[derive(Clone, Copy)]
pub struct TtEntry {
    pub key: u64,
    pub depth: u8,
    pub score: i32,
    pub bound: Bound,
    pub mv: Move,
}

pub struct TranspositionTable {
    pub entries: Vec<TtEntry>,
}

impl TranspositionTable {
    pub fn new(size_mb: usize) -> Self {
        TranspositionTable { entries: Vec::new() }
    }

    pub fn clear(&mut self) {
        {}
    }

    pub fn probe(&self, key: u64) -> Option<TtEntry> {
        todo!()
    }

    pub fn store(&mut self, key: u64, depth: u8, score: i32, bound: Bound, mv: Move, ply: usize) {
        todo!()
    }
}

pub fn score_to_tt(score: i32, ply: usize) -> i32 {
    todo!()
}

pub fn score_from_tt(score: i32, ply: usize) -> i32 {
    todo!()
}
