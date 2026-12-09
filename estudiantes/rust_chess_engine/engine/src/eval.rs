use crate::board::Board;
use crate::types::{BISHOP, EMPTY, KING, KNIGHT, PAWN, Piece, QUEEN, ROOK, Square, WHITE, color, kind};

pub const ENDGAME_MATERIAL: i32 = 2600;

const PAWN_TABLE: [i32; 64] = [
      0,   0,   0,   0,   0,   0,   0,   0,
     50,  50,  50,  55,  55,  50,  50,  50,
     22,  24,  28,  34,  34,  28,  24,  22,
      8,   8,  14,  26,  26,  14,   8,   8,
      2,   4,  10,  22,  22,   6,   0,   0,
      4,   2,   4,   8,   8,  -6,  -2,   4,
      0,   0,   0, -18, -18,   4,   6,   4,
      0,   0,   0,   0,   0,   0,   0,   0,
];

const KNIGHT_TABLE: [i32; 64] = [
    -40, -25, -20, -20, -20, -20, -25, -40,
    -25, -10,   0,   5,   5,   0, -10, -25,
    -20,   5,  10,  15,  15,  10,   5, -20,
    -20,   5,  15,  20,  20,  15,   5, -20,
    -20,   5,  15,  20,  20,  15,   5, -20,
    -20,   5,  10,  15,  15,  10,   5, -20,
    -25, -10,   0,   5,   5,   0, -10, -25,
    -40, -25, -20, -20, -20, -20, -25, -40,
];

const BISHOP_TABLE: [i32; 64] = [
    -25, -12, -12, -12, -12, -12, -12, -25,
    -12,   4,   0,   0,   0,   0,   4, -12,
    -12,   0,   6,   8,   8,   6,   0, -12,
    -12,   6,   6,  10,  10,   6,   6, -12,
    -12,   0,  12,  10,  10,  12,   0, -12,
    -12,  10,   8,   4,   4,   8,  10, -12,
    -12,   8,   0,   4,   4,   0,   8, -12,
    -25, -12, -18, -12, -12, -18, -12, -25,
];

const ROOK_TABLE: [i32; 64] = [
      4,   4,   6,   8,   8,   6,   4,   4,
     14,  18,  18,  18,  18,  18,  18,  14,
     -4,   0,   0,   0,   0,   0,   0,  -4,
     -4,   0,   0,   0,   0,   0,   0,  -4,
     -4,   0,   0,   0,   0,   0,   0,  -4,
     -4,   0,   0,   0,   0,   0,   0,  -4,
     -6,   0,   0,   0,   0,   0,   0,  -6,
     -6,  -4,   2,   8,   8,   4,  -4,  -6,
];

const QUEEN_TABLE: [i32; 64] = [
    -20, -12, -10,  -6,  -6, -10, -12, -20,
    -12,   0,   0,   0,   0,   0,   0, -12,
    -10,   0,   4,   4,   4,   4,   0, -10,
     -6,   0,   4,   6,   6,   4,   0,  -6,
     -6,   0,   4,   6,   6,   4,   0,  -6,
    -10,   2,   4,   4,   4,   4,   2, -10,
    -12,   0,   2,   2,   2,   0,   0, -12,
    -20, -12, -10,   0,  -6, -10, -12, -20,
];

const KING_MID_TABLE: [i32; 64] = [
    -60, -60, -60, -65, -65, -60, -60, -60,
    -55, -55, -55, -60, -60, -55, -55, -55,
    -50, -50, -50, -55, -55, -50, -50, -50,
    -45, -45, -50, -55, -55, -50, -45, -45,
    -40, -40, -45, -50, -50, -45, -40, -40,
    -30, -30, -35, -40, -40, -35, -30, -30,
    -10, -10, -20, -30, -30, -20, -10, -10,
     12,  28,  14,  -6,   0,  -6,  30,  14,
];

const KING_END_TABLE: [i32; 64] = [
    -50, -35, -25, -20, -20, -25, -35, -50,
    -30, -12,   0,   6,   6,   0, -12, -30,
    -25,   0,  14,  20,  20,  14,   0, -25,
    -20,   6,  20,  28,  28,  20,   6, -20,
    -20,   6,  20,  28,  28,  20,   6, -20,
    -25,   0,  14,  20,  20,  14,   0, -25,
    -30, -12,   0,   6,   6,   0, -12, -30,
    -50, -35, -25, -20, -20, -25, -35, -50,
];

pub fn piece_value(kind: Piece) -> i32 {

    let val = match kind{
        PAWN => 100,
        KNIGHT => 320,
        BISHOP => 330,
        ROOK => 500,
        QUEEN => 900,
        _ => 0

    };
    return val
}

pub fn piece_square(piece: Piece, sq: Square, endgame: bool) -> i32 {
    let index = if color(piece) == WHITE { sq } else { sq ^ 56 };
    match kind(piece) {
        PAWN => PAWN_TABLE[index],
        KNIGHT => KNIGHT_TABLE[index],
        BISHOP => BISHOP_TABLE[index],
        ROOK => ROOK_TABLE[index],
        QUEEN => QUEEN_TABLE[index],
        KING => {
            if endgame {
                KING_END_TABLE[index]
            } else {
                KING_MID_TABLE[index]
            }
        }
        _ => 0,
    }
}

pub fn is_endgame(board: &Board) -> bool {
    let mut material = 0;
    for sq in 0..64 {
        let k = kind(board.squares[sq]);
        if k != PAWN {
            material += piece_value(k);
        }
    }
    return material <= ENDGAME_MATERIAL
}

pub fn evaluate(board: &Board) -> i32 {
    let mut score = 0;
    let endgame = is_endgame(board);

    for i in 0..64{
        let piece = board.squares[i];
        if piece != EMPTY{
            let value = piece_value(kind(piece)) + piece_square(piece, i, endgame);

            if color(piece) == WHITE {
                score += value;
            } else {
                score -= value;
            }
        }
    }
    let final_score = if board.side == WHITE {score} else {-score};
    return final_score
}
#[cfg(test)]
mod tests {
    use super::*;
    use crate::types::*;

    fn eval(fen: &str) -> i32 {
        evaluate(&Board::from_fen(fen).unwrap())
    }

    #[test]
    fn material_still_dominates() {
        assert!(eval("4k3/8/8/8/8/8/8/3QK3 w - - 0 1") > 800);
        assert!(eval("4k3/8/8/8/8/8/8/3QK3 b - - 0 1") < -800);
        assert!(eval("3qk3/8/8/8/8/8/8/R3K3 w - - 0 1") < -300);
        assert!(eval("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1") < -800);
    }

    #[test]
    fn symmetric() {
        assert_eq!(eval(START_FEN), 0);
        let white = eval("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1");
        let black = eval("rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1");
        assert_eq!(white, black);
        let w = eval("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4");
        let b = eval("rnbqk2r/pppp1ppp/5n2/2b1p3/4P3/2N2N2/PPPP1PPP/R1BQKB1R b KQkq - 4 4");
        assert_eq!(w, b);
    }

    #[test]
    fn opening_preferences() {
        let after = |fen: &str| -eval(fen);
        let e4 = after("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1");
        let d4 = after("rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1");
        let a3 = after("rnbqkbnr/pppppppp/8/8/8/P7/1PPPPPPP/RNBQKBNR b KQkq - 0 1");
        let f3 = after("rnbqkbnr/pppppppp/8/8/8/5P2/PPPPP1PP/RNBQKBNR b KQkq - 0 1");
        let nc3 = after("rnbqkbnr/pppppppp/8/8/8/2N5/PPPPPPPP/R1BQKBNR b KQkq - 0 1");
        let na3 = after("rnbqkbnr/pppppppp/8/8/8/N7/PPPPPPPP/R1BQKBNR b KQkq - 0 1");
        assert!(e4 > a3 && d4 > a3 && a3 > f3);
        assert!(nc3 > na3);
        assert!(e4 > na3);
    }

    #[test]
    fn castling_is_rewarded() {
        let before = eval("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 6 5");
        let after = -eval("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 7 5");
        assert!(after > before + 20);
    }

    #[test]
    fn king_comes_out_in_the_endgame() {
        let central = eval("8/8/8/4k3/8/8/4P3/4K3 b - - 0 1");
        let corner = eval("7k/8/8/8/8/8/4P3/4K3 b - - 0 1");
        assert!(central > corner);
        assert!(is_endgame(&Board::from_fen("8/8/8/4k3/8/8/4P3/4K3 b - - 0 1").unwrap()));
        assert!(!is_endgame(&Board::from_fen(START_FEN).unwrap()));
    }
}
