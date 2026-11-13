#![allow(non_snake_case)]

use crate::state::GameState;

pub fn ScanKeyboard(g: &mut GameState) {
    g.a = 129;
    g.y = 0xFF;
    g.osbyte();
    g.cmp(g.x, 0xFF);
}

pub fn WaitForSpace(_g: &mut GameState) {}

pub fn WaitForSpaceReturn(_g: &mut GameState) {}

