use std::time::Instant;

use crate::types::WHITE;

pub const MOVE_OVERHEAD_MS: u64 = 30;

#[derive(Clone, Copy, Default)]
pub struct Limits {
    pub depth: Option<u32>,
    pub movetime: Option<u64>,
    pub wtime: Option<u64>,
    pub btime: Option<u64>,
    pub winc: u64,
    pub binc: u64,
    pub movestogo: Option<u64>,
    pub infinite: bool,
    pub perft: Option<u32>,
}

pub struct TimeManager {
    pub start: Instant,
    pub soft_ms: Option<u64>,
    pub hard_ms: Option<u64>,
}

impl TimeManager {
    pub fn new(limits: &Limits, side: usize) -> Self {
        let (soft_ms, hard_ms) = budget(limits, side);
        TimeManager { start: Instant::now(), soft_ms, hard_ms }
    }

    pub fn elapsed_ms(&self) -> u64 {
        self.start.elapsed().as_millis() as u64
    }

    pub fn soft_expired(&self) -> bool {
        match self.soft_ms {
            Some(ms) => self.elapsed_ms() >= ms,
            None => false,
        }
    }

    pub fn hard_expired(&self) -> bool {
        match self.hard_ms {
            Some(ms) => self.elapsed_ms() >= ms,
            None => false,
        }
    }
}

pub fn budget(limits: &Limits, side: usize) -> (Option<u64>, Option<u64>) {
    if limits.infinite {
        return (None, None);
    }

    if let Some(movetime) = limits.movetime {
        let ms = movetime.saturating_sub(MOVE_OVERHEAD_MS).max(1);
        return (Some(ms), Some(ms));
    }

    let (time, inc) = if side == WHITE {
        (limits.wtime, limits.winc)
    } else {
        (limits.btime, limits.binc)
    };

    let time = match time {
        Some(t) => t,
        None => return (None, None),
    };

    let available = time.saturating_sub(MOVE_OVERHEAD_MS).max(1);
    let moves_left = match limits.movestogo {
        Some(n) if n > 0 => n.min(30),
        _ => 30,
    };

    let mut hard = available / moves_left + inc / 2;
    if hard > available / 2 {
        hard = available / 2;
    }
    let hard = hard.max(1);
    let soft = (hard / 2).max(1);
    (Some(soft), Some(hard))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::types::BLACK;

    #[test]
    fn no_limit_without_a_clock() {
        assert_eq!(budget(&Limits::default(), WHITE), (None, None));
        let depth = Limits { depth: Some(8), ..Limits::default() };
        assert_eq!(budget(&depth, WHITE), (None, None));
        let infinite = Limits { infinite: true, wtime: Some(60_000), ..Limits::default() };
        assert_eq!(budget(&infinite, WHITE), (None, None));
    }

    #[test]
    fn movetime_minus_overhead() {
        let l = Limits { movetime: Some(1000), ..Limits::default() };
        assert_eq!(budget(&l, WHITE), (Some(970), Some(970)));
        let tiny = Limits { movetime: Some(10), ..Limits::default() };
        assert_eq!(budget(&tiny, BLACK), (Some(1), Some(1)));
    }

    #[test]
    fn clock_uses_own_side() {
        let l = Limits { wtime: Some(60_030), btime: Some(30_030), winc: 1000, binc: 0, ..Limits::default() };
        assert_eq!(budget(&l, WHITE), (Some(1250), Some(2500)));
        assert_eq!(budget(&l, BLACK), (Some(500), Some(1000)));
    }

    #[test]
    fn never_more_than_half_the_clock() {
        let l = Limits { wtime: Some(1030), winc: 5000, ..Limits::default() };
        assert_eq!(budget(&l, WHITE), (Some(250), Some(500)));
        let flagging = Limits { wtime: Some(5), ..Limits::default() };
        assert_eq!(budget(&flagging, WHITE), (Some(1), Some(1)));
    }

    #[test]
    fn movestogo_spreads_the_time() {
        let l = Limits { wtime: Some(10_030), movestogo: Some(5), ..Limits::default() };
        assert_eq!(budget(&l, WHITE), (Some(1000), Some(2000)));
    }

    #[test]
    fn movetime_wins_over_clock() {
        let l = Limits { movetime: Some(500), wtime: Some(60_000), ..Limits::default() };
        assert_eq!(budget(&l, WHITE), (Some(470), Some(470)));
    }
}
