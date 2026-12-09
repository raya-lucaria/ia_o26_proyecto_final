use crate::board::Board;
use crate::types::*;

#[derive(Clone, Copy)]
pub struct MoveList {
    pub moves: [Move; MAX_MOVES],
    pub len: usize,
}

impl MoveList {
    pub fn new() -> Self {
        MoveList {
            moves: [0;MAX_MOVES],
            len:0,
        }
    }

    pub fn push(&mut self, mv: Move) {
        self.moves[self.len] = mv;
        self.len += 1;
    }

    pub fn as_slice(&self) -> &[Move] {
        &self.moves[0..self.len]
    }
}

fn gen_steps(board: &Board, from: Square, dirs: &[(i32,i32)], list: &mut MoveList){
    for &(dr, dc) in dirs{
        if let Some(to) = step(from,dr,dc){
            let target = board.squares[to];
            if target != EMPTY{
                if color(target) != board.side {
                    list.push(encode_move(from, to, EMPTY, CAPTURE))
                }
            } else{list.push(encode_move(from, to, EMPTY, QUIET))}
        }
    }
}

fn gen_slides(board: &Board, from: Square, dirs: &[(i32,i32)], list: &mut MoveList){
    
        for &(dr,dc) in dirs{
            let mut cur = from;
            loop{
                if let Some(to) = step(cur,dr,dc){
                let target = board.squares[to];
                if target != EMPTY{
                    if color(target) != board.side {
                        list.push(encode_move(from, to, EMPTY, CAPTURE));
                    }
                    break;
                } else {
                    list.push(encode_move(from, to, EMPTY, QUIET));
                    cur = to;
                }
            } else {break;}
            }
        }
    
}

fn push_pawn_move(from:Square, to:Square, flag:u32, promo_row:usize, list: &mut MoveList){
    if row(to) == promo_row{
        for promo in [QUEEN, ROOK, BISHOP, KNIGHT]{
            list.push(encode_move(from, to, promo, flag))
        }
    } else{
        list.push(encode_move(from, to, EMPTY, flag));
    }
}

fn gen_pawn(board: &Board ,from: Square, list: &mut MoveList){
    let side = board.side;
    let dir: i32 = if side == WHITE {-1} else {1};
    let start_row = if side == WHITE {6} else {1};
    let promo_row = if side == WHITE {0} else {7};

    if let Some(one) = step(from,dir,0){
        if board.squares[one] == EMPTY{
            push_pawn_move(from, one, QUIET, promo_row, list);

            if row(from) == start_row{
                if let Some(two) = step(from, 2 * dir, 0){
                    if board.squares[two] == EMPTY{
                        list.push(encode_move(from, two, EMPTY, DOUBLE_PUSH));
                    }
                }
            }
        }
    }
        for dc in [-1, 1] {
        if let Some(to) = step(from, dir, dc) {
            let target = board.squares[to];
            if target != EMPTY && color(target) != side {
                push_pawn_move(from, to, CAPTURE, promo_row, list);
            } else if board.ep == Some(to) {
                list.push(encode_move(from, to, EMPTY, EN_PASSANT));
            }
        }
    }
}

fn gen_castling(board: &Board, list: &mut MoveList){
    let side = board.side;
    let enemy = side ^ 1;
    let base = if side == WHITE {56} else {0};
    let (kingside, queenside) = if side == WHITE {
        (WHITE_KINGSIDE, WHITE_QUEENSIDE)
    } else {
        (BLACK_KINGSIDE, BLACK_QUEENSIDE)
    };
    let e = base + 4;
    if board.squares[e] != make_piece(KING, side) || board.is_attacked(e, enemy) {
        return;
    }

    if board.castling & kingside != 0
        && board.squares[base + 5] == EMPTY
        && board.squares[base + 6] == EMPTY
        && !board.is_attacked(base + 5, enemy)
        && !board.is_attacked(base + 6, enemy)
    {
        list.push(encode_move(e, base + 6, EMPTY, CASTLE));
    }

    if board.castling & queenside != 0
        && board.squares[base + 1] == EMPTY
        && board.squares[base + 2] == EMPTY
        && board.squares[base + 3] == EMPTY
        && !board.is_attacked(base + 3, enemy)
        && !board.is_attacked(base + 2, enemy)
    {
        list.push(encode_move(e, base + 2, EMPTY, CASTLE));
    }
}

pub fn pseudo_legal_moves(board: &Board, list: &mut MoveList) {
    for from in 0..64{
        let piece = board.squares[from];
        if piece == EMPTY || color(piece) != board.side{
            continue;
        }
        match kind(piece){
            KNIGHT => gen_steps(board, from, &KNIGHT_DIRS, list),
            BISHOP => gen_slides(board, from, &BISHOP_DIRS,list),
            ROOK => gen_slides(board, from, &ROOK_DIRS, list),
            QUEEN => gen_slides(board, from, &KING_DIRS, list),
            KING => {
                gen_steps(board,from, &KING_DIRS, list);
                 gen_castling(board, list);},
            PAWN => gen_pawn(board, from, list),
            _ => {}
        }
    }
}

pub fn legal_moves(board: &Board) -> MoveList {
    let mut pseudo = MoveList::new();
    pseudo_legal_moves(board,&mut pseudo);
    let mut legal = MoveList::new();

    for &mv in pseudo.as_slice(){
        let next = board.make_move(mv);
        if !next.is_attacked(next.king[board.side], next.side){legal.push(mv);}
    }
    legal
}

pub fn captures(board: &Board) -> MoveList {
    let mut pseudo = MoveList::new();
    pseudo_legal_moves(board,&mut pseudo);
    
    let mut list = MoveList::new();
    for &mv in pseudo.as_slice() {
        let flag = move_flag(mv);
        if !(flag == CAPTURE || flag == EN_PASSANT || move_promo(mv) != EMPTY) {
            continue;
        }
        let next = board.make_move(mv);

        if !next.is_attacked(next.king[board.side],next.side){list.push(mv);}
    }
    list
}

pub fn perft(board: &Board, depth: u32) -> u64 {
    if depth == 0 {return 1;}
    let mut total = 0;

    for &mv in legal_moves(board).as_slice(){
        total += perft(&board.make_move(mv), depth-1);
    }
    total
}

pub fn divide(board: &Board, depth: u32) -> Vec<(Move, u64)> {
    let mut result = Vec::new();
    if depth == 0 {
        return result;
    }
    for &mv in legal_moves(board).as_slice() {
        let count = perft(&board.make_move(mv), depth - 1);
        result.push((mv, count));
    }
    result
}
#[cfg(test)]
mod tests {
    use super::*;

    fn count(fen: &str) -> usize {
        let b = Board::from_fen(fen).unwrap();
        let mut list = MoveList::new();
        pseudo_legal_moves(&b, &mut list);
        list.len
    }

    #[test]
    fn pieces() {
        assert_eq!(count("8/8/8/3N4/8/8/8/8 w - - 0 1"), 8);
        assert_eq!(count("N7/8/8/8/8/8/8/8 w - - 0 1"), 2);
        assert_eq!(count("8/8/8/3R4/8/8/8/8 w - - 0 1"), 14);
        assert_eq!(count("8/8/8/3B4/8/8/8/8 w - - 0 1"), 13);
        assert_eq!(count("8/8/8/3Q4/8/8/8/8 w - - 0 1"), 27);
        assert_eq!(count("8/8/8/8/8/8/8/R6R w - - 0 1"), 26);
        assert_eq!(count("8/8/8/3K4/8/8/8/8 w - - 0 1"), 8);
    }

    #[test]
    fn pawns() {
        assert_eq!(count(START_FEN), 20);
        assert_eq!(count("8/8/8/8/4p3/4P3/8/8 w - - 0 1"), 0);
        assert_eq!(count("3r4/4P3/8/8/8/8/8/8 w - - 0 1"), 8);
        assert_eq!(count("8/8/8/3pP3/8/8/8/8 w - d6 0 1"), 2);
    }

    #[test]
    fn castling() {
        assert_eq!(count("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), 26);
        assert_eq!(count("r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1"), 24);
        assert_eq!(count("4k3/8/8/8/8/8/8/R3K2r w Q - 0 1"), 15);
        assert_eq!(count("5r2/4k3/8/8/8/8/8/R3K2R w KQ - 0 1"), 25);
    }

    #[test]
    fn captures_only_noisy() {
        assert_eq!(captures(&Board::from_fen(START_FEN).unwrap()).len, 0);
        assert_eq!(captures(&Board::from_fen("4k3/8/8/3p1p2/4P3/8/8/4K3 w - - 0 1").unwrap()).len, 2);
        assert_eq!(captures(&Board::from_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1").unwrap()).len, 4);
        assert_eq!(captures(&Board::from_fen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1").unwrap()).len, 1);
    }

    #[test]
    fn divide_matches_perft() {
        let b = Board::from_fen(START_FEN).unwrap();
        let parts = divide(&b, 3);
        assert_eq!(parts.len(), 20);
        let total: u64 = parts.iter().map(|&(_, n)| n).sum();
        assert_eq!(total, 8902);
    }

    #[test]
    fn perft_suite() {
        let cases: [(&str, u32, u64); 6] = [
            ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 4, 197281),
            ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862),
            ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4, 43238),
            ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 3, 9467),
            ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379),
            ("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 3, 89890),
        ];
        for (fen, depth, expected) in cases {
            assert_eq!(perft(&Board::from_fen(fen).unwrap(), depth), expected, "{}", fen);
        }
    }
}