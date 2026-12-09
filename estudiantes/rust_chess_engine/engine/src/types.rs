pub type Square = usize;
pub type Move = u32;
pub type Piece = u8;

pub const WHITE: usize = 0;
pub const BLACK: usize = 1;

pub const EMPTY: Piece = 0;
pub const PAWN: Piece = 1;
pub const KNIGHT: Piece = 2;
pub const BISHOP: Piece = 3;
pub const ROOK: Piece = 4;
pub const QUEEN: Piece = 5;
pub const KING: Piece = 6;
pub const BLACK_BIT: Piece = 8;

pub const KNIGHT_DIRS: [(i32, i32); 8] = [(-2,-1), (-2,1), (-1,-2), (-1,2), (1,-2), (1,2), (2,-1), (2,1)];
pub const KING_DIRS:   [(i32, i32); 8] = [(-1,-1), (-1,0), (-1,1), (0,-1), (0,1), (1,-1), (1,0), (1,1)];
pub const ROOK_DIRS:   [(i32, i32); 4] = [(-1,0), (1,0), (0,-1), (0,1)];
pub const BISHOP_DIRS: [(i32, i32); 4] = [(-1,-1), (-1,1), (1,-1), (1,1)];

pub const QUIET: u32 = 0;
pub const CAPTURE: u32 = 1;
pub const DOUBLE_PUSH: u32 = 2;
pub const EN_PASSANT: u32 = 3;
pub const CASTLE: u32 = 4;

pub const WHITE_KINGSIDE: u8 = 1;
pub const WHITE_QUEENSIDE: u8 = 2;
pub const BLACK_KINGSIDE: u8 = 4;
pub const BLACK_QUEENSIDE: u8 = 8;

pub const MAX_MOVES: usize = 256;
pub const MAX_PLY: usize = 128;
pub const MATE: i32 = 30000;
pub const INF: i32 = 32000;

pub const START_FEN: &str = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

pub fn color(piece: Piece) -> usize {
    return (piece >> 3) as usize
}

pub fn kind(piece: Piece) -> Piece {
    return piece & !(1<<3)
}

pub fn make_piece(kind: Piece, color: usize) -> Piece {
    return kind + (8 * color) as Piece
}

pub fn row(sq: Square) -> usize {
    return sq / 8
}

pub fn col(sq: Square) -> usize {
    return sq % 8
}

pub fn square(row: usize, col: usize) -> Square {
    return  col + (8*row)
}

pub fn square_name(sq: Square) -> String {
    let temp_cols = b"abcdefgh";
    let temp_col = temp_cols[col(sq)] as char;
    let temp_row = 8 - row(sq);
    format!("{}{}", temp_col, temp_row)

}

pub fn parse_square(text: &str) -> Option<Square> {
    if text.len() != 2 {return None}

    let temp_bytes = text.as_bytes();
    if !(b'a'..=b'h').contains(&temp_bytes[0]) || !(b'1'..=b'8').contains(&temp_bytes[1]) {return None;}
    let temp_col = (temp_bytes[0] - b'a') as usize;
    let temp_row = 8 - (temp_bytes[1] - b'0') as usize;
    Some(square(temp_row, temp_col))

}

pub fn encode_move(from: Square, to: Square, promo: Piece, flag: u32) -> Move {
    (from as u32) + ((to as u32) << 6) + ((promo as u32) << 12) + (flag << 15)
}

pub fn move_from(mv: Move) -> Square {
    (mv & 0x3F) as usize
}

pub fn move_to(mv: Move) -> Square {
    ((mv >> 6) & 0x3F) as usize
}

pub fn move_promo(mv: Move) -> Piece {
    ((mv >> 12) & 0x7) as Piece
}

pub fn move_flag(mv: Move) -> u32 {
    (mv >> 15) & 0x7
}

pub fn move_to_uci(mv: Move) -> String {
    let from = move_from(mv);
    let to = move_to(mv);
    let promo = move_promo(mv);
    let mut text = format!("{}{}",square_name(from),square_name(to));

    match promo {
        KNIGHT => text.push('n'),
        BISHOP => text.push('b'),
        QUEEN => text.push('q'),
        ROOK => text.push('r'),
        _ => {}
    }
    return text
}

pub fn step(sq: Square, delta_row: i32, delta_col: i32) -> Option<Square>{
    let r = row(sq) as i32 + delta_row;
    let c = col(sq) as i32 + delta_col;

    if r < 0 || r > 7 || c < 0 || c > 7 {return None};
    Some(square(r as usize, c as usize))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn squares() {
        assert_eq!(square(0, 0), 0);
        assert_eq!(square(0, 7), 7);
        assert_eq!(square(7, 0), 56);
        assert_eq!(square_name(36), "e4");
        assert_eq!(parse_square("e4"), Some(36));
        assert_eq!(parse_square("h1"), Some(63));
        assert_eq!(parse_square("-"), None);
        assert_eq!(parse_square("e9"), None);
    }

    #[test]
    fn moves() {
        let mv = encode_move(12, 4, QUEEN, QUIET);
        assert_eq!(move_from(mv), 12);
        assert_eq!(move_to(mv), 4);
        assert_eq!(move_promo(mv), QUEEN);
        assert_eq!(move_flag(mv), QUIET);
        assert_eq!(move_to_uci(mv), "e7e8q");
    }

    #[test]
    fn pieces() {
        let p = make_piece(KNIGHT, BLACK);
        assert_eq!(color(p), BLACK);
        assert_eq!(kind(p), KNIGHT);
    }
}