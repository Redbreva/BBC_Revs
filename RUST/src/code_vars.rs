//! The values the original 6502 game keeps inside its own instructions.
//!
//! Instead of self-modifying code, these operands, branch offsets, and opcodes
//! live here as named fields on `CodeVars`, initialized from the original code
//! bytes once loaded.

#![allow(dead_code)]

use std::collections::HashMap;
use crate::symbols as S;

#[derive(Clone, Debug)]
pub struct CodeVars {
    pub segment_table: u16,
    pub tyre_edge_pointer: u8,
    pub tyre_edge_branch: u8,
    pub tyre_edge_black: u8,
    pub tyre_edge_block: u16,
    pub dash_line_short_step: u8,
    pub dash_line_step: u8,
    pub verge_left_step_in: u8,
    pub verge_right_step_in: u8,
    pub verge_left_step_out: u8,
    pub verge_right_step_out: u8,
    pub verge_left_table: u16,
    pub verge_right_table: u16,
    pub steep_left_step: u8,
    pub steep_right_entry: u8,
    pub steep_left_entry: u8,
    pub shallow_right_entry: u8,
    pub shallow_left_entry: u8,
    pub grass_left_op: u8,
    pub grass_right_op: u8,
    pub track_bytes_end_op: u8,
    pub view3: u8,
    pub view4: u8,
    pub view6: u8,
    pub view8: u8,
    pub view9: u8,
    pub view13: u8,
    pub view14: u8,
    pub view15: u8,
    pub view17: u8,
    pub view20: u8,
    pub view21: u8,
    pub view22: u8,
    pub object_fill_block: u16,
    pub section_angles_limit: u8,
    pub object_horizon_line: u8,
    pub move_code_op: u8,
    pub move_code_operand: u8,
    pub draw_byte_op: [u8; 40],
    pub track_code: HashMap<usize, u8>,
}

pub fn draw_byte_addr(i: usize) -> usize {
    if i < 16 {
        S::DrawTrackBytes + 17 * i
    } else if i < 26 {
        S::byte1 + 17 * (i - 16)
    } else {
        S::byte2 + 17 * (i - 26)
    }
}

impl Default for CodeVars {
    fn default() -> Self {
        Self {
            segment_table: 0,
            tyre_edge_pointer: 0,
            tyre_edge_branch: 0,
            tyre_edge_black: 0,
            tyre_edge_block: 0,
            dash_line_short_step: 0,
            dash_line_step: 0,
            verge_left_step_in: 0,
            verge_right_step_in: 0,
            verge_left_step_out: 0,
            verge_right_step_out: 0,
            verge_left_table: 0,
            verge_right_table: 0,
            steep_left_step: 0,
            steep_right_entry: 0,
            steep_left_entry: 0,
            shallow_right_entry: 0,
            shallow_left_entry: 0,
            grass_left_op: 0,
            grass_right_op: 0,
            track_bytes_end_op: 0,
            view3: 0,
            view4: 0,
            view6: 0,
            view8: 0,
            view9: 0,
            view13: 0,
            view14: 0,
            view15: 0,
            view17: 0,
            view20: 0,
            view21: 0,
            view22: 0,
            object_fill_block: 0,
            section_angles_limit: 0,
            object_horizon_line: 0,
            move_code_op: 0,
            move_code_operand: 0,
            draw_byte_op: [0; 40],
            track_code: HashMap::new(),
        }
    }
}

impl CodeVars {
    fn r8(m: &[u8], tc: &HashMap<usize, u8>, addr: usize) -> u8 {
        *tc.get(&addr).unwrap_or(&m[addr])
    }

    fn r16(m: &[u8], tc: &HashMap<usize, u8>, addr: usize) -> u16 {
        (Self::r8(m, tc, addr) as u16) | ((Self::r8(m, tc, addr + 1) as u16) << 8)
    }

    /// Populate all fields from `m` (and any `track_code` overrides).
    pub fn load_from_mem(&mut self, m: &[u8; 65536]) {
        let tc = &self.track_code;
        self.segment_table = Self::r16(m, tc, S::maps5 + 1);
        self.tyre_edge_pointer = Self::r8(m, tc, S::edge7 + 1);
        self.tyre_edge_branch = Self::r8(m, tc, S::edge11 + 1);
        self.tyre_edge_black = Self::r8(m, tc, S::edge6 + 1);
        self.tyre_edge_block = Self::r16(m, tc, S::edge9 + 1);
        self.dash_line_short_step = Self::r8(m, tc, S::dlin2);
        self.dash_line_step = Self::r8(m, tc, S::dlin8);
        self.verge_left_step_in = Self::r8(m, tc, S::verl1);
        self.verge_right_step_in = Self::r8(m, tc, S::verb1);
        self.verge_left_step_out = Self::r8(m, tc, S::verl5);
        self.verge_right_step_out = Self::r8(m, tc, S::verb5);
        self.verge_left_table = Self::r16(m, tc, S::verl2 + 1);
        self.verge_right_table = Self::r16(m, tc, S::verb2 + 1);
        self.steep_left_step = Self::r8(m, tc, S::strl11);
        self.steep_right_entry = Self::r8(m, tc, S::stlr1 + 1);
        self.steep_left_entry = Self::r8(m, tc, S::strl1 + 1);
        self.shallow_right_entry = Self::r8(m, tc, S::shlr1 + 1);
        self.shallow_left_entry = Self::r8(m, tc, S::shrl1 + 1);
        self.grass_left_op = Self::r8(m, tc, S::DrawGrassLeft);
        self.grass_right_op = Self::r8(m, tc, S::DrawGrassRight);
        self.track_bytes_end_op = Self::r8(m, tc, S::byte3);
        self.view3 = Self::r8(m, tc, S::view3 + 1);
        self.view4 = Self::r8(m, tc, S::view4 + 1);
        self.view6 = Self::r8(m, tc, S::view6 + 1);
        self.view8 = Self::r8(m, tc, S::view8 + 1);
        self.view9 = Self::r8(m, tc, S::view9 + 1);
        self.view13 = Self::r8(m, tc, S::view13 + 1);
        self.view14 = Self::r8(m, tc, S::view14 + 1);
        self.view15 = Self::r8(m, tc, S::view15 + 1);
        self.view17 = Self::r8(m, tc, S::view17 + 1);
        self.view20 = Self::r8(m, tc, S::view20 + 1);
        self.view21 = Self::r8(m, tc, S::view21 + 1);
        self.view22 = Self::r8(m, tc, S::view22 + 1);
        self.object_fill_block = Self::r16(m, tc, S::draw27 + 1);
        self.section_angles_limit = Self::r8(m, tc, S::gsec11 + 7);
        self.object_horizon_line = Self::r8(m, tc, S::dobj4 - 1);
        self.move_code_op = Self::r8(m, tc, S::move2);
        self.move_code_operand = Self::r8(m, tc, S::move2 + 1);
        for i in 0..40 {
            self.draw_byte_op[i] = Self::r8(m, tc, draw_byte_addr(i) + 15);
        }
    }
}
