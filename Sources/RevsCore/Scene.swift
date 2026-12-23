// What the game draws, in its own terms: the drawing interface the Hi-Res
// renderer draws from (RUST/src/scene.rs).

struct VergePoint {
    var yaw: Int16
    var pitch: UInt8
    var colour: UInt8
    var drawn: Bool
}

struct VergeEdge {
    var kind: UInt8
    var points: [VergePoint] = []
}

struct ObjectPart {
    var top_line: UInt8
    var bottom_line: UInt8
    var left_col: Int32
    var right_col: Int32
    var fill_byte: UInt8
    var outline_byte: UInt8
    var extra_edges: [(Int32, UInt8)] = []
}

struct DrawnObject {
    var kind: UInt8
    var number: UInt8
    var scale_up: UInt8
    var scale_down: UInt8
    var x: UInt8
    var y: UInt8
    var parts: [ObjectPart] = []
}

struct DashboardState {
    var revs: UInt8 = 0
    var gear: UInt8 = 0
    var speed: UInt8 = 0
    var steering: (UInt8, UInt8) = (0, 0)
    var assist = false
    var engine = false
    var lights: (UInt8, UInt8) = (0, 0)
}

struct TextPos: Hashable {
    let x: UInt8
    let y: UInt8
}

struct Scene {
    var edges: [VergeEdge] = []
    var objects: [DrawnObject] = []
    var background = [UInt8](repeating: 0, count: 80)
    var horizon: UInt8 = 0
    var fence = false
    var mirrors: [UInt8: (UInt8, UInt8)?] = [:]
    var text: [TextPos: UInt8] = [:]
    var dashboard = DashboardState()
    /// Where it was all seen from (the scenery is drawn from here too)
    var eye = Eye()
    /// A new number each time a view is shown
    var serial = 0
}

/// `DrawTrack`: a pass starts drawing the track view (text and mirrors carry over).
func new_pass(_ g: GameState) {
    var s = Scene()
    s.text = g.scene.text
    s.mirrors = g.scene.mirrors
    s.eye = Eye(g.m)
    g.scene = s
}

/// `DrawVergeEdge`: a new verge edge of type `kind`.
func verge_edge(_ g: GameState, _ kind: UInt8) {
    g.scene.edges.append(VergeEdge(kind: kind))
}

/// `DrawSegmentEdge`: the edge's next point, verge buffer entries `x` (yaw) and `y` (pitch).
func verge_point(_ g: GameState, _ x: UInt8, _ y: UInt8, _ colour: UInt8, _ drawn: Bool) {
    guard !g.scene.edges.isEmpty else { return }
    let yaw = Int16(bitPattern: UInt16(g.m[S.xVergeRightLo + Int(x)]) | (UInt16(g.m[S.xVergeRightHi + Int(x)]) << 8))
    g.scene.edges[g.scene.edges.count - 1].points.append(
        VergePoint(yaw: yaw, pitch: g.m[S.yVergeRight + Int(y)], colour: colour, drawn: drawn))
}

/// `DrawFence`: the view is all fence.
func fence(_ g: GameState) { g.scene.fence = true }

/// `DrawObject`: an object goes into the view.
func drawn_object(_ g: GameState) {
    g.scene.objects.append(DrawnObject(
        kind: g.m[S.objectType], number: g.x, scale_up: g.m[S.scaleUp], scale_down: g.m[S.scaleDown],
        x: g.m[S.xPixelCoord], y: g.m[S.yPixelCoord]))
}

private func column(_ m: Mem, _ v: UInt8) -> Int32 {
    let sv = Int32(Int8(bitPattern: v))
    return sv / 2 + Int32(m[S.xPixelCoord])
}

/// `DrawObjectEdges`: the part about to be drawn.
func object_part(_ g: GameState) {
    guard !g.scene.objects.isEmpty else { return }
    let c = g.m[S.colourData]
    g.scene.objects[g.scene.objects.count - 1].parts.append(ObjectPart(
        top_line: g.m[S.topTrackLine], bottom_line: g.m[S.bottomTrackLine],
        left_col: column(g.m, g.m[S.thisEdge]), right_col: column(g.m, g.m[S.nextEdge]),
        fill_byte: g.m[S.objectPalette + Int(c & 3)],
        outline_byte: g.m[S.objectPalette + Int((c >> 2) & 3)]))
}

/// `DrawObjectEdges` (`Drob10`): an extra edge inside the part being drawn.
func object_extra_edge(_ g: GameState) {
    guard let oi = g.scene.objects.indices.last, let pi = g.scene.objects[oi].parts.indices.last else { return }
    let col = column(g.m, g.m[S.nextEdge])
    let fill = g.m[S.objectPalette + Int(g.m[S.colourData] & 3)]
    g.scene.objects[oi].parts[pi].extra_edges.append((col, fill))
}

/// `DrawCarInMirror`: segment shows a car from line `first` to `last - 1` (none if `last == 0`).
func mirror(_ g: GameState, _ segment: UInt8, _ first: UInt8, _ last: UInt8) {
    g.scene.mirrors[segment] = .some(last != 0 ? (first, last) : nil)
}

/// `PrintCharacter` (custom screen): `code` at `(xCursor, yCursor)`.
func character(_ g: GameState, _ code: UInt8) {
    g.scene.text[TextPos(x: g.m[S.xCursor], y: g.m[S.yCursor])] = code
}

private var scenes_shown = 0

/// `DrawTrackView`: the pass goes on the screen.
func show(_ g: GameState) {
    g.scene.background = g.m[S.backgroundColour ..< S.backgroundColour + 80]
    g.scene.horizon = g.m[S.horizonLine]
    g.scene.dashboard = DashboardState(
        revs: g.m[S.revCount], gear: g.m[S.gearNumber], speed: g.m[S.playerSpeedHi],
        steering: (g.m[S.steeringHi], g.m[S.steeringLo]),
        assist: g.m[S.configAssist] & 0x80 != 0, engine: g.m[S.engineStatus] & 0x80 != 0,
        lights: (g.m[S.raceStarted], g.m[S.raceStarting]))
    scenes_shown += 1
    g.scene.serial = scenes_shown
    g.scene_shown = g.scene
}
