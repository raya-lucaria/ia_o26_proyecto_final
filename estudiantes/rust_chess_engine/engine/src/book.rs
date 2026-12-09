use std::collections::HashMap;

use crate::board::Board;
use crate::movegen::legal_moves;
use crate::tt::Rng;
use crate::types::*;
use crate::uci::parse_uci_move;

pub struct Book {
    pub moves: HashMap<u64, Vec<Move>>,
}

impl Default for Book {
    fn default() -> Self {
        Self::new()
    }
}

impl Book {
    pub fn new() -> Self {
        Self::from_lines(BOOK_LINES)
    }

    pub fn from_lines(lines: &[&str]) -> Self {
        let mut moves: HashMap<u64, Vec<Move>> = HashMap::new();
        for line in lines {
            let mut board = Board::from_fen(START_FEN).expect("START_FEN is valid");
            for text in line.split_whitespace() {
                let mv = match parse_uci_move(&board, text) {
                    Some(mv) => mv,
                    None => break,
                };
                moves.entry(board.hash).or_default().push(mv);
                board = board.make_move(mv);
            }
        }
        Book { moves }
    }

    pub fn pick(&self, board: &Board, rng: &mut Rng) -> Option<Move> {
        let choices = self.moves.get(&board.hash)?;
        let mv = choices[rng.next_u64() as usize % choices.len()];
        if legal_moves(board).as_slice().contains(&mv) {
            Some(mv)
        } else {
            None
        }
    }
}

pub fn time_seed() -> u64 {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos() as u64)
        .unwrap_or(0x2545_F491_4F6C_DD1D);
    nanos | 1
}

pub const BOOK_LINES: &[&str] = &[
    // Ruy Lopez
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7",
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7 f1e1 b7b5 a4b3 d7d6 c2c3 e8g8",
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5c6 d7c6 e1g1 f7f6",
    "e2e4 e7e5 g1f3 b8c6 f1b5 g8f6 e1g1 f6e4 d2d4",
    // Italian Game and Two Knights
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6 d2d3 d7d6",
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4 c5b4 c2c3 b4a5",
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8e7 e1g1 e8g8",
    "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 f3g5 d7d5 e4d5 c6a5 c4b5 c7c6 d5c6 b7c6",
    // Other 1.e4 e5
    "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4 g8f6 d4c6 b7c6",
    "e2e4 e7e5 g1f3 g8f6 f3e5 d7d6 e5f3 f6e4 d2d4 d6d5",
    "e2e4 e7e5 g1f3 d7d6 d2d4 g8f6 b1c3 b8d7",
    "e2e4 e7e5 b1c3 g8f6 g1f3 b8c6 f1b5 f8b4",
    "e2e4 e7e5 b1c3 g8f6 f2f4 d7d5 f4e5 f6e4 g1f3",
    "e2e4 e7e5 f2f4 e5f4 g1f3 g7g5 h2h4 g5g4 f3e5",
    // Sicilian Defence
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6",
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6 c1e3 e7e5 d4b3 c8e6",
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6 c1e3 f8g7 f2f3 e8g8",
    "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 g8f6 b1c3 e7e5",
    "e2e4 c7c5 g1f3 e7e6 d2d4 c5d4 f3d4 a7a6 f1d3",
    "e2e4 c7c5 g1f3 e7e6 d2d4 c5d4 f3d4 b8c6 b1c3 d8c7",
    "e2e4 c7c5 g1f3 b8c6 f1b5 g7g6 e1g1 f8g7",
    "e2e4 c7c5 g1f3 d7d6 f1b5 c8d7 b5d7 d8d7",
    "e2e4 c7c5 c2c3 g8f6 e4e5 f6d5 d2d4 c5d4 g1f3",
    "e2e4 c7c5 b1c3 b8c6 g2g3 g7g6 f1g2 f8g7 d2d3 d7d6",
    // French Defence
    "e2e4 e7e6 d2d4 d7d5 b1c3 g8f6 c1g5 f8e7 e4e5 f6d7",
    "e2e4 e7e6 d2d4 d7d5 b1c3 f8b4 e4e5 c7c5 a2a3 b4c3 b2c3 g8e7",
    "e2e4 e7e6 d2d4 d7d5 e4e5 c7c5 c2c3 b8c6 g1f3",
    "e2e4 e7e6 d2d4 d7d5 b1d2 g8f6 e4e5 f6d7 f1d3 c7c5 c2c3 b8c6",
    // Caro-Kann Defence
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5 e4g3 f5g6",
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6",
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 c2c4 g8f6 b1c3 e7e6 g1f3",
    // Other replies to 1.e4
    "e2e4 d7d5 e4d5 d8d5 b1c3 d5a5 d2d4 g8f6 g1f3",
    "e2e4 d7d5 e4d5 g8f6 d2d4 f6d5 g1f3 g7g6",
    "e2e4 g7g6 d2d4 f8g7 b1c3 d7d6 g1f3 g8f6",
    "e2e4 d7d6 d2d4 g8f6 b1c3 g7g6 g1f3 f8g7 f1e2 e8g8 e1g1",
    "e2e4 g8f6 e4e5 f6d5 d2d4 d7d6 g1f3 c8g4 f1e2 e7e6",
    // Queen's Gambit
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7 e2e3 e8g8",
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c4d5 e6d5 c1g5 c7c6 e2e3 f8e7",
    "d2d4 d7d5 c2c4 e7e6 b1c3 c7c5 c4d5 e6d5 g1f3 b8c6 g2g3 g8f6",
    "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 d5c4 a2a4",
    "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 e7e6 e2e3 b8d7 f1d3 d5c4 d3c4 b7b5",
    "d2d4 d7d5 c2c4 d5c4 g1f3 g8f6 e2e3 e7e6 f1c4 c7c5",
    "d2d4 d7d5 g1f3 g8f6 c1f4 e7e6 e2e3 c7c5 c2c3",
    // Indian defences
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4 e2e3 e8g8 f1d3 d7d5",
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4 d1c2 e8g8 a2a3 b4c3 c2c3",
    "d2d4 g8f6 c2c4 e7e6 g1f3 b7b6 g2g3 c8b7 f1g2 f8e7",
    "d2d4 g8f6 c2c4 e7e6 g1f3 f8b4 c1d2 d8e7",
    "d2d4 g8f6 c2c4 e7e6 g2g3 d7d5 f1g2 f8e7 g1f3 e8g8 e1g1 d5c4",
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8",
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8 f1e2 e7e5 e1g1 b8c6 d4d5 c6e7",
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 f2f3 e8g8 c1e3",
    "d2d4 g8f6 c2c4 g7g6 b1c3 d7d5 c4d5 f6d5 e2e4 d5c3",
    "d2d4 g8f6 c2c4 c7c5 d4d5 e7e6 b1c3 e6d5 c4d5 d7d6",
    "d2d4 g8f6 c2c4 c7c5 d4d5 b7b5 c4b5 a7a6 b5a6 c8a6",
    "d2d4 g8f6 c1g5 f6e4 g5f4 d7d5 e2e3",
    "d2d4 g8f6 g1f3 g7g6 c1f4 f8g7 e2e3 e8g8 f1e2 d7d6",
    // Dutch Defence
    "d2d4 f7f5 g2g3 g8f6 f1g2 e7e6 g1f3 f8e7 e1g1 e8g8",
    "d2d4 f7f5 g1f3 g8f6 g2g3 g7g6 f1g2 f8g7 e1g1 e8g8 c2c4 d7d6",
    // English Opening
    "c2c4 e7e5 b1c3 g8f6 g1f3 b8c6 g2g3 d7d5 c4d5 f6d5",
    "c2c4 e7e5 b1c3 b8c6 g2g3 g7g6 f1g2 f8g7 e2e4 d7d6 g1e2",
    "c2c4 g8f6 b1c3 e7e6 e2e4 c7c5 e4e5 f6g8",
    "c2c4 c7c5 g1f3 g8f6 b1c3 b8c6 g2g3 g7g6 f1g2 f8g7",
    // Reti, King's Indian Attack and others
    "g1f3 d7d5 g2g3 g8f6 f1g2 e7e6 e1g1 f8e7 d2d3 e8g8",
    "g1f3 d7d5 g2g3 c7c5 f1g2 b8c6 e1g1 e7e6 d2d3 g8f6 b1d2 f8e7 e2e4",
    "g1f3 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 d2d4 e8g8",
    "f2f4 d7d5 g1f3 g8f6 e2e3 g7g6",
    "b2b3 e7e5 c1b2 b8c6 e2e3 d7d5 f1b5",
];

#[cfg(test)]
mod tests {
    use super::*;

    fn play(moves: &str) -> Board {
        let mut board = Board::from_fen(START_FEN).unwrap();
        for text in moves.split_whitespace() {
            board = board.make_move(parse_uci_move(&board, text).unwrap());
        }
        board
    }

    #[test]
    fn every_line_is_legal() {
        for line in BOOK_LINES {
            let mut board = Board::from_fen(START_FEN).unwrap();
            for text in line.split_whitespace() {
                let mv = parse_uci_move(&board, text);
                assert!(mv.is_some(), "illegal move {} in line: {}", text, line);
                board = board.make_move(mv.unwrap());
            }
        }
    }

    #[test]
    fn every_book_move_is_recorded() {
        let total: usize = BOOK_LINES.iter().map(|l| l.split_whitespace().count()).sum();
        let stored: usize = Book::new().moves.values().map(|v| v.len()).sum();
        assert_eq!(stored, total);
    }

    #[test]
    fn start_position_has_several_first_moves() {
        let book = Book::new();
        let start = Board::from_fen(START_FEN).unwrap();
        let mut rng = Rng::new(12345);
        let mut seen = Vec::new();
        for _ in 0..200 {
            let mv = book.pick(&start, &mut rng).unwrap();
            assert!(legal_moves(&start).as_slice().contains(&mv));
            if !seen.contains(&mv) {
                seen.push(mv);
            }
        }
        assert!(seen.len() >= 4);
    }

    #[test]
    fn answers_for_black_and_leaves_the_book() {
        let book = Book::new();
        let mut rng = Rng::new(7);
        let reply = book.pick(&play("e2e4"), &mut rng).unwrap();
        assert_eq!(color(play("e2e4").squares[move_from(reply)]), BLACK);
        assert_eq!(book.pick(&play("h2h4"), &mut rng), None);
        assert_eq!(book.pick(&play("e2e4 e7e5 g1f3 b8c6 h2h3"), &mut rng), None);
    }

    #[test]
    fn transpositions_are_found() {
        let book = Book::new();
        let via_nf3 = play("g1f3 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6");
        let via_d4 = play("d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6");
        assert!(book.moves.contains_key(&via_nf3.hash));
        assert!(book.moves.contains_key(&via_d4.hash));
        assert_eq!(via_nf3.hash, play("g1f3 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6").hash);
    }

    #[test]
    fn a_broken_line_stops_without_crashing() {
        let book = Book::from_lines(&["e2e4 e7e5 e2e4 d7d5"]);
        let stored: usize = book.moves.values().map(|v| v.len()).sum();
        assert_eq!(stored, 2);
    }
}
