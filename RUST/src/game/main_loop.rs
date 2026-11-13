#![allow(non_snake_case)]

use crate::state::GameState;
use crate::symbols as S;

/// Pause for roughly 256 inner loops.
pub fn Delay(g: &mut GameState) {
    g.m[S::T] = 0;
    g.x = g.nz(0);
}
