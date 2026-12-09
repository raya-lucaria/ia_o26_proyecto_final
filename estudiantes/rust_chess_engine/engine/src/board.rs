use std::process::Termination;

use crate::types::*;
use crate ::tt::{ZOBRIST};

#[derive(Clone, Copy)]
pub struct Board {
    pub squares: [u8; 64],
    pub side: usize,
    pub castling: u8,
    pub ep: Option<Square>,
    pub halfmove: u32,
    pub fullmove: u32,
    pub king: [Square; 2],
    pub hash: u64,
}

impl Board {
    pub fn new() -> Self {
        Board {
            squares: [0; 64],
            side: WHITE,
            castling: 0,
            ep: None,
            halfmove: 0,
            fullmove: 1,
            king: [0; 2],
            hash: 0,
        }
    }

    pub fn from_fen(fen: &str) -> Result<Board, String> {
        let mut parts = fen.split_whitespace();
        let board_state = parts.next().ok_or("FEN has missing info")?;
        let side = parts.next().ok_or("FEN has missing info")?;
        let castling = parts.next().ok_or("FEN has missing info")?;
        let enpassant = parts.next().ok_or("FEN has missing info")?;
        let halfmove = parts.next().unwrap_or("0");
        let fullmoves = parts.next().unwrap_or("1");
        let mut board = Board::new();
        let mut counter: usize = 0;

        for c in board_state.chars(){
            match c {
                '/' => {},
                '1'..='8' => counter+= c.to_digit(10).unwrap() as usize,
                _ => {let color = if c.is_ascii_uppercase() {WHITE} else {BLACK};
                      let kind = match c.to_ascii_lowercase(){
                        'p' => PAWN,
                        'n' => KNIGHT,
                        'b' => BISHOP,
                        'r' => ROOK,
                        'q' => QUEEN,
                        'k' => KING,
                        _ => return Err(format!("invalid piece '{}'",c))
                      };
                      if counter >= 64 {return Err("Overflow de contador".to_string())};
                      board.squares[counter] = make_piece(kind, color);
                      if kind == KING {board.king[color] = counter;}
                      counter+=1;  
                    }
            }
        }
        if counter != 64 {return Err("Overflow del counter".to_string())};

        board.side = match side {
            "w" => WHITE,
            "b" => BLACK,
            _ => return Err("Error al determinar turno activo".to_string())
        };

        for c in castling.chars(){
            match c{
                'K' => board.castling |= WHITE_KINGSIDE,
                'Q' => board.castling |= WHITE_QUEENSIDE,
                'k' => board.castling |= BLACK_KINGSIDE,
                'q' => board.castling |= BLACK_QUEENSIDE,
                '-' => {},
                _ => return Err("Error al determinar estado del enroque".to_string())
            }
        }
        
        board.ep = parse_square(enpassant);
        board.halfmove = halfmove.parse().unwrap_or(0);
        board.fullmove = fullmoves.parse().unwrap_or(1);

        board.hash = ZOBRIST.hash((&board));
        Ok(board)
    }

    pub fn to_fen(&self) -> String {
        let mut fen = String::new();

        for row in 0..8{
            let mut empty = 0;
            for col in 0..8{
                let piece = self.squares[square(row, col)];               
                if piece == EMPTY{
                    empty += 1;
                }                  
                else {
                    if empty > 0{
                        fen.push_str(&empty.to_string());
                        empty = 0;
                    }
                    
                    let letter = match kind(piece) {
                        PAWN => 'p',
                        KNIGHT => 'n',
                        BISHOP => 'b',
                        ROOK => 'r',
                        QUEEN => 'q',
                        _ => 'k',
                        };
                    
                    let letter = if color(piece) == WHITE {letter.to_ascii_uppercase()} else {letter};
                    fen.push(letter)
                }
            };
            if empty > 0{fen.push_str(&empty.to_string());}
            if row < 7 {fen.push('/')};
        };
        fen.push(' ');
        if self.side == 0 {fen.push('w')} else {fen.push('b')};
        fen.push(' ');
        if self.castling == 0{
            fen.push('-');
        }else {
            if self.castling & WHITE_KINGSIDE != 0 { fen.push('K'); }
            if self.castling & WHITE_QUEENSIDE != 0 { fen.push('Q'); }
            if self.castling & BLACK_KINGSIDE != 0 { fen.push('k'); }
            if self.castling & BLACK_QUEENSIDE != 0 { fen.push('q'); }
        }
        fen.push(' ');
        if let Some(temp) = self.ep{
            fen.push_str(&square_name(temp));
        }else {
            fen.push('-');
        }
        fen.push(' ');
        fen.push_str(&self.halfmove.to_string());
        fen.push(' ');
        fen.push_str(&self.fullmove.to_string());

        fen
    }

    pub fn make_move(&self, mv: Move) -> Board {
        let mut temp = *self;
        let from = move_from(mv);
        let to = move_to(mv);
        let flag = move_flag(mv);
        let promo = move_promo(mv);
        let piece = temp.squares[from];
        let side = temp.side;
        let z = &*ZOBRIST;
        let mut h = self.hash;
        let victim = temp.squares[to];
        let old_castling = temp.castling;
        let old_ep = temp.ep;
        let capture_happened = temp.squares[to] != EMPTY || flag == EN_PASSANT;

        if kind(piece) == PAWN || capture_happened {
            temp.halfmove = 0;
        } else {
            temp.halfmove +=1;
        }

        h^= z.pieces[piece as usize][from];
        if victim != EMPTY{h^= z.pieces[victim as usize][to];}
        temp.squares[to] = piece;
        temp.squares[from] = EMPTY;
        if side == BLACK {temp.fullmove += 1;}
        let placed = if promo != EMPTY {make_piece(promo, side)} else {piece};
        temp.squares[to] = placed;
        h ^= z.pieces[placed as usize][to];
        if flag == EN_PASSANT {
            let cap_sq = square(row(from),col(to));
            h^= z.pieces[temp.squares[cap_sq] as usize][cap_sq];
            temp.squares[cap_sq] = EMPTY;
        }
        temp.ep = None;
        if flag == DOUBLE_PUSH{temp.ep = Some((from+to)/2)}
        if let Some(sq) = old_ep {h^= z.ep_file[col(sq)];}
        if let Some(sq) = temp.ep {h^= z.ep_file[col(sq)];}
        
        for sq in [from,to]{
            match sq{
                60 => temp.castling &= !(WHITE_KINGSIDE | WHITE_QUEENSIDE),
                63 => temp.castling &= !WHITE_KINGSIDE,
                56 => temp.castling &= !WHITE_QUEENSIDE,
                4 => temp.castling &= !(BLACK_KINGSIDE | BLACK_QUEENSIDE),
                7 => temp.castling &= !BLACK_KINGSIDE,
                0 => temp.castling &= !BLACK_QUEENSIDE,
                _ => {}
            }
        }
        h^= z.castling[old_castling as usize];
        h^= z.castling[temp.castling as usize];
        if flag == CASTLE{
            let r = row(from);
            if(col(to)) == 6{
                let rook = temp.squares[square(r,7)];
                h^= z.pieces[rook as usize][square(r,7)];
                h^= z.pieces[rook as usize][square(r, 5)];
                temp.squares[square(r, 5)] = rook;
                temp.squares[square(r, 7)] = EMPTY;
            } else{
                let rook = temp.squares[square(r,0)];
                h^= z.pieces[rook as usize][square(r,3)];
                h^= z.pieces[rook as usize][square(r, 0)];
                temp.squares[square(r, 3)] = rook;
                temp.squares[square(r, 0)] = EMPTY;
            }
        }
        if kind(piece) == KING{temp.king[side] = to;}

        temp.side ^=1;
        h ^= z.black_to_move;
        temp.hash = h;
        debug_assert_eq!(temp.hash,ZOBRIST.hash(&temp));
        temp
    }

    pub fn is_attacked(&self, sq: Square, by: usize) -> bool {
        let knight = make_piece(KNIGHT, by);
        let king = make_piece(KING, by);
        let rook = make_piece(ROOK, by);
        let bishop = make_piece(BISHOP, by);
        let queen = make_piece(QUEEN, by);
        let pawn = make_piece(PAWN, by);

        for (dr, dc) in KNIGHT_DIRS {
            if let Some(to) = step(sq, dr, dc) {
                if self.squares[to] == knight {
                    return true;
                }
            }
        }
        for (dr, dc) in ROOK_DIRS {
            let mut cur = sq;
            loop {
                if let Some(to) = step(cur,dr,dc){
                    let piece = self.squares[to];
                    if piece != EMPTY{
                        if piece == rook || piece == queen {return true;}
                        break;
                    }
                    cur = to;
                } else {
                    break;
                }
            }
        }
        for (dr, dc) in BISHOP_DIRS {
             let mut cur = sq;
            loop {
                if let Some(to) = step(cur,dr,dc){
                    let piece = self.squares[to];
                    if piece != EMPTY{
                        if piece == bishop || piece == queen {return true;}
                        break;
                    }
                    cur = to;
                } else {
                    break;
                }
            }
        }
        for (dr, dc) in KING_DIRS {
            if let Some(to) = step(sq, dr, dc) {
                if self.squares[to] == king {
                    return true;
                }
            }
        }

        let dr = if by == WHITE {1} else {-1};
        
        for dc in [-1,1]{
            if let Some(to) = step(sq, dr, dc){
                if self.squares[to] == pawn {
                    return true;
                }
            }
        }
        return false
    }

    pub fn in_check(&self) -> bool {
        self.is_attacked(self.king[self.side], self.side^1)
    }

}
#[cfg(test)]
mod tests {
    use super::*;

    fn sq(s: &str) -> Square {
        parse_square(s).unwrap()
    }

    fn play(fen: &str, mv: Move) -> Board {
        Board::from_fen(fen).unwrap().make_move(mv)
    }

    #[test]
    fn fen_start_position() {
        let b = Board::from_fen(START_FEN).unwrap();
        assert_eq!(b.squares[60], make_piece(KING, WHITE));
        assert_eq!(b.squares[4], make_piece(KING, BLACK));
        assert_eq!(b.squares[0], make_piece(ROOK, BLACK));
        assert_eq!(b.squares[52], make_piece(PAWN, WHITE));
        assert_eq!(b.squares[36], EMPTY);
        assert_eq!(b.king, [60, 4]);
        assert_eq!(b.side, WHITE);
        assert_eq!(b.castling, 15);
        assert_eq!(b.ep, None);
        assert_eq!(b.halfmove, 0);
        assert_eq!(b.fullmove, 1);
    }

    #[test]
    fn fen_round_trip() {
        for fen in [
            START_FEN,
            "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "8/8/8/4k3/8/8/8/4K3 b Kq - 12 40",
        ] {
            assert_eq!(Board::from_fen(fen).unwrap().to_fen(), fen);
        }
    }

    #[test]
    fn fen_missing_clocks_default() {
        let b = Board::from_fen("8/8/8/4k3/8/8/8/4K3 w - -").unwrap();
        assert_eq!(b.to_fen(), "8/8/8/4k3/8/8/8/4K3 w - - 0 1");
    }

    #[test]
    fn fen_rejects_bad_input() {
        assert!(Board::from_fen("").is_err());
        assert!(Board::from_fen("8/8/8 w - - 0 1").is_err());
        assert!(Board::from_fen("9/8/8/8/8/8/8/8 w - - 0 1").is_err());
        assert!(Board::from_fen("8/8/8/8/8/8/8/8 x - - 0 1").is_err());
        assert!(Board::from_fen("8/8/8/8/8/8/8/7X w - - 0 1").is_err());
        assert!(Board::from_fen("8/8/8/8/8/8/8/8 w KX - 0 1").is_err());
    }

    #[test]
    fn attacks_by_knight() {
        let b = Board::from_fen("8/8/5n2/8/8/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("e4"), BLACK));
        assert!(b.is_attacked(sq("g8"), BLACK));
        assert!(!b.is_attacked(sq("e5"), BLACK));
    }

    #[test]
    fn attacks_by_sliders() {
        let b = Board::from_fen("r7/8/8/8/8/P7/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("a4"), BLACK));
        assert!(b.is_attacked(sq("a3"), BLACK));
        assert!(!b.is_attacked(sq("a2"), BLACK));
        assert!(b.is_attacked(sq("h8"), BLACK));

        let b = Board::from_fen("8/8/8/8/3q4/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("g7"), BLACK));
        assert!(b.is_attacked(sq("d8"), BLACK));
        assert!(b.is_attacked(sq("a4"), BLACK));
        assert!(!b.is_attacked(sq("e6"), BLACK));

        let b = Board::from_fen("8/8/8/8/3b4/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("a7"), BLACK));
        assert!(!b.is_attacked(sq("d5"), BLACK));
    }

    #[test]
    fn attacks_by_pawns() {
        let b = Board::from_fen("8/8/8/8/4P3/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("d5"), WHITE));
        assert!(b.is_attacked(sq("f5"), WHITE));
        assert!(!b.is_attacked(sq("e5"), WHITE));
        assert!(!b.is_attacked(sq("d3"), WHITE));

        let b = Board::from_fen("8/8/8/4p3/8/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("d4"), BLACK));
        assert!(b.is_attacked(sq("f4"), BLACK));
        assert!(!b.is_attacked(sq("d6"), BLACK));

        let b = Board::from_fen("7P/8/8/8/8/8/8/K6k w - - 0 1").unwrap();
        assert!(!b.is_attacked(sq("a7"), WHITE));
    }

    #[test]
    fn attacks_by_kings() {
        let b = Board::from_fen("8/8/8/8/8/8/8/K6k w - - 0 1").unwrap();
        assert!(b.is_attacked(sq("b2"), WHITE));
        assert!(b.is_attacked(sq("g1"), BLACK));
        assert!(!b.is_attacked(sq("c3"), WHITE));
    }

    #[test]
    fn attacks_start_position() {
        let b = Board::from_fen(START_FEN).unwrap();
        assert!(b.is_attacked(sq("f3"), WHITE));
        assert!(!b.is_attacked(sq("e4"), WHITE));
        assert!(b.is_attacked(sq("f6"), BLACK));
        assert!(!b.is_attacked(sq("e5"), BLACK));
    }

    #[test]
    fn check_detection() {
        assert!(!Board::from_fen(START_FEN).unwrap().in_check());
        assert!(Board::from_fen("4k3/8/8/8/8/8/8/4K2r w - - 0 1").unwrap().in_check());
        assert!(Board::from_fen("4k3/8/8/1B6/8/8/8/4K3 b - - 0 1").unwrap().in_check());
        assert!(!Board::from_fen("4k3/8/8/1B6/8/8/8/4K3 w - - 0 1").unwrap().in_check());
    }

    #[test]
    fn make_double_push() {
        let b = play(START_FEN, encode_move(52, 36, EMPTY, DOUBLE_PUSH));
        assert_eq!(b.to_fen(), "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1");
    }

    #[test]
    fn make_quiet_and_clocks() {
        let b = play(START_FEN, encode_move(62, 45, EMPTY, QUIET));
        assert_eq!(b.to_fen(), "rnbqkbnr/pppppppp/8/8/8/5N2/PPPPPPPP/RNBQKB1R b KQkq - 1 1");
        let b = b.make_move(encode_move(6, 21, EMPTY, QUIET));
        assert_eq!(b.to_fen(), "rnbqkb1r/pppppppp/5n2/8/8/5N2/PPPPPPPP/RNBQKB1R w KQkq - 2 2");
    }

    #[test]
    fn make_en_passant() {
        let b = play(
            "rnbqkbnr/ppp2ppp/4p3/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3",
            encode_move(28, 19, EMPTY, EN_PASSANT),
        );
        assert_eq!(b.to_fen(), "rnbqkbnr/ppp2ppp/3Pp3/8/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3");
    }

    #[test]
    fn make_castling() {
        let white = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
        let b = play(white, encode_move(60, 62, EMPTY, CASTLE));
        assert_eq!(b.to_fen(), "r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1");
        assert_eq!(b.king, [62, 4]);

        let b = play(white, encode_move(60, 58, EMPTY, CASTLE));
        assert_eq!(b.to_fen(), "r3k2r/8/8/8/8/8/8/2KR3R b kq - 1 1");
        assert_eq!(b.king, [58, 4]);

        let black = "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1";
        let b = play(black, encode_move(4, 6, EMPTY, CASTLE));
        assert_eq!(b.to_fen(), "r4rk1/8/8/8/8/8/8/R3K2R w KQ - 1 2");
        assert_eq!(b.king, [60, 6]);

        let b = play(black, encode_move(4, 2, EMPTY, CASTLE));
        assert_eq!(b.to_fen(), "2kr3r/8/8/8/8/8/8/R3K2R w KQ - 1 2");
        assert_eq!(b.king, [60, 2]);
    }

    #[test]
    fn make_castling_rights() {
        let fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
        assert_eq!(play(fen, encode_move(56, 57, EMPTY, QUIET)).castling, WHITE_KINGSIDE | BLACK_KINGSIDE | BLACK_QUEENSIDE);
        assert_eq!(play(fen, encode_move(63, 62, EMPTY, QUIET)).castling, WHITE_QUEENSIDE | BLACK_KINGSIDE | BLACK_QUEENSIDE);
        assert_eq!(play(fen, encode_move(60, 52, EMPTY, QUIET)).castling, BLACK_KINGSIDE | BLACK_QUEENSIDE);
        assert_eq!(play(fen, encode_move(63, 7, EMPTY, CAPTURE)).castling, WHITE_QUEENSIDE | BLACK_QUEENSIDE);
        assert_eq!(play(fen, encode_move(56, 0, EMPTY, CAPTURE)).castling, WHITE_KINGSIDE | BLACK_KINGSIDE);
    }

    #[test]
    fn make_king_moves_update_king() {
        let b = play("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", encode_move(4, 12, EMPTY, QUIET));
        assert_eq!(b.to_fen(), "r6r/4k3/8/8/8/8/8/R3K2R w KQ - 1 2");
        assert_eq!(b.king, [60, 12]);
    }

    #[test]
    fn make_promotions() {
        let b = play("8/4P3/8/8/8/8/8/K6k w - - 0 1", encode_move(12, 4, QUEEN, QUIET));
        assert_eq!(b.to_fen(), "4Q3/8/8/8/8/8/8/K6k b - - 0 1");

        let b = play("3r4/4P3/8/8/8/8/8/K6k w - - 0 1", encode_move(12, 3, KNIGHT, CAPTURE));
        assert_eq!(b.to_fen(), "3N4/8/8/8/8/8/8/K6k b - - 0 1");

        let b = play("8/8/8/8/8/8/1p6/R3K2k b Q - 0 1", encode_move(49, 56, ROOK, CAPTURE));
        assert_eq!(b.to_fen(), "8/8/8/8/8/8/8/r3K2k w - - 0 2");
    }

    #[test]
    fn make_does_not_change_original() {
        let b = Board::from_fen(START_FEN).unwrap();
        let _ = b.make_move(encode_move(52, 36, EMPTY, DOUBLE_PUSH));
        assert_eq!(b.to_fen(), START_FEN);
    }
}