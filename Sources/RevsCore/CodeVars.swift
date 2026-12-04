// The values the original keeps inside its own instructions (RUST/src/code_vars.rs):
// operands, branch offsets and opcodes it rewrites, as named fields.

func draw_byte_addr(_ i: Int) -> Int {
    if i < 16 { return S.DrawTrackBytes + 17 * i }
    if i < 26 { return S.byte1 + 17 * (i - 16) }
    return S.byte2 + 17 * (i - 26)
}

func draw_byte_index(_ addr: Int) -> Int? {
    (0 ..< 40).first { draw_byte_addr($0) + 15 == addr }
}

struct CodeVars {
    var segment_table: UInt16 = 0
    var tyre_edge_pointer: UInt8 = 0
    var tyre_edge_branch: UInt8 = 0
    var tyre_edge_black: UInt8 = 0
    var tyre_edge_block: UInt16 = 0
    var dash_line_short_step: UInt8 = 0
    var dash_line_step: UInt8 = 0
    var verge_left_step_in: UInt8 = 0
    var verge_right_step_in: UInt8 = 0
    var verge_left_step_out: UInt8 = 0
    var verge_right_step_out: UInt8 = 0
    var verge_left_table: UInt16 = 0
    var verge_right_table: UInt16 = 0
    var steep_left_step: UInt8 = 0
    var steep_right_entry: UInt8 = 0
    var steep_left_entry: UInt8 = 0
    var shallow_right_entry: UInt8 = 0
    var shallow_left_entry: UInt8 = 0
    var grass_left_op: UInt8 = 0
    var grass_right_op: UInt8 = 0
    var track_bytes_end_op: UInt8 = 0
    var view3: UInt8 = 0
    var view4: UInt8 = 0
    var view6: UInt8 = 0
    var view8: UInt8 = 0
    var view9: UInt8 = 0
    var view13: UInt8 = 0
    var view14: UInt8 = 0
    var view15: UInt8 = 0
    var view17: UInt8 = 0
    var view20: UInt8 = 0
    var view21: UInt8 = 0
    var view22: UInt8 = 0
    var object_fill_block: UInt16 = 0
    var section_angles_limit: UInt8 = 0
    var object_horizon_line: UInt8 = 0
    var move_code_op: UInt8 = 0
    var move_code_operand: UInt8 = 0
    var draw_byte_op = [UInt8](repeating: 0, count: 40)
    var track_code: [Int: UInt8] = [:]

    private func r8(_ m: Mem, _ addr: Int) -> UInt8 { track_code[addr] ?? m[addr] }
    private func r16(_ m: Mem, _ addr: Int) -> UInt16 { UInt16(r8(m, addr)) | (UInt16(r8(m, addr + 1)) << 8) }

    /// Take every value from the code in memory (and the track's changes).
    mutating func load_from_mem(_ m: Mem) {
        segment_table = r16(m, S.maps5 + 1)
        tyre_edge_pointer = r8(m, S.edge7 + 1)
        tyre_edge_branch = r8(m, S.edge11 + 1)
        tyre_edge_black = r8(m, S.edge6 + 1)
        tyre_edge_block = r16(m, S.edge9 + 1)
        dash_line_short_step = r8(m, S.dlin2)
        dash_line_step = r8(m, S.dlin8)
        verge_left_step_in = r8(m, S.verl1)
        verge_right_step_in = r8(m, S.verb1)
        verge_left_step_out = r8(m, S.verl5)
        verge_right_step_out = r8(m, S.verb5)
        verge_left_table = r16(m, S.verl2 + 1)
        verge_right_table = r16(m, S.verb2 + 1)
        steep_left_step = r8(m, S.strl11)
        steep_right_entry = r8(m, S.stlr1 + 1)
        steep_left_entry = r8(m, S.strl1 + 1)
        shallow_right_entry = r8(m, S.shlr1 + 1)
        shallow_left_entry = r8(m, S.shrl1 + 1)
        grass_left_op = r8(m, S.DrawGrassLeft)
        grass_right_op = r8(m, S.DrawGrassRight)
        track_bytes_end_op = r8(m, S.byte3)
        view3 = r8(m, S.view3 + 1)
        view4 = r8(m, S.view4 + 1)
        view6 = r8(m, S.view6 + 1)
        view8 = r8(m, S.view8 + 1)
        view9 = r8(m, S.view9 + 1)
        view13 = r8(m, S.view13 + 1)
        view14 = r8(m, S.view14 + 1)
        view15 = r8(m, S.view15 + 1)
        view17 = r8(m, S.view17 + 1)
        view20 = r8(m, S.view20 + 1)
        view21 = r8(m, S.view21 + 1)
        view22 = r8(m, S.view22 + 1)
        object_fill_block = r16(m, S.draw27 + 1)
        section_angles_limit = r8(m, S.gsec11 + 7)
        object_horizon_line = r8(m, S.dobj4 - 1)
        move_code_op = r8(m, S.move2)
        move_code_operand = r8(m, S.move2 + 1)
        for i in 0 ..< 40 { draw_byte_op[i] = r8(m, draw_byte_addr(i) + 15) }
    }

    /// `{code address: byte}` for the values, as CopyDashData carries them into the parked code.
    func carried() -> [Int: UInt8] {
        var out: [Int: UInt8] = [:]
        func put8(_ a: Int, _ v: UInt8) { out[a] = v }
        func put16(_ a: Int, _ v: UInt16) { out[a] = UInt8(v & 0xFF); out[a + 1] = UInt8(v >> 8) }
        put16(S.maps5 + 1, segment_table)
        put8(S.edge7 + 1, tyre_edge_pointer)
        put8(S.edge11 + 1, tyre_edge_branch)
        put8(S.edge6 + 1, tyre_edge_black)
        put16(S.edge9 + 1, tyre_edge_block)
        put8(S.dlin2, dash_line_short_step)
        put8(S.dlin8, dash_line_step)
        put8(S.verl1, verge_left_step_in)
        put8(S.verb1, verge_right_step_in)
        put8(S.verl5, verge_left_step_out)
        put8(S.verb5, verge_right_step_out)
        put16(S.verl2 + 1, verge_left_table)
        put16(S.verb2 + 1, verge_right_table)
        put8(S.strl11, steep_left_step)
        put8(S.stlr1 + 1, steep_right_entry)
        put8(S.strl1 + 1, steep_left_entry)
        put8(S.shlr1 + 1, shallow_right_entry)
        put8(S.shrl1 + 1, shallow_left_entry)
        put8(S.DrawGrassLeft, grass_left_op)
        put8(S.DrawGrassRight, grass_right_op)
        put8(S.byte3, track_bytes_end_op)
        put8(S.view3 + 1, view3)
        put8(S.view4 + 1, view4)
        put8(S.view6 + 1, view6)
        put8(S.view8 + 1, view8)
        put8(S.view9 + 1, view9)
        put8(S.view13 + 1, view13)
        put8(S.view14 + 1, view14)
        put8(S.view15 + 1, view15)
        put8(S.view17 + 1, view17)
        put8(S.view20 + 1, view20)
        put8(S.view21 + 1, view21)
        put8(S.view22 + 1, view22)
        put16(S.draw27 + 1, object_fill_block)
        put8(S.gsec11 + 7, section_angles_limit)
        put8(S.dobj4 - 1, object_horizon_line)
        for i in 0 ..< 40 { out[draw_byte_addr(i) + 15] = draw_byte_op[i] }
        return out
    }
}
