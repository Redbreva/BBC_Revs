//! What the game draws, in its own terms: the drawing interface a renderer
//! other than the BBC's (the F12 Hi-Res mode) draws from.
//! Transliterated from `PYTHON/revs/scene.py`.

use std::collections::HashMap;

use crate::state::GameState;
use crate::symbols as S;

#[derive(Clone, Debug)]
pub struct VergePoint {
    pub yaw: i16,
    pub pitch: u8,
    pub colour: u8,
    pub drawn: bool,
}

#[derive(Clone, Debug)]
pub struct VergeEdge {
    pub kind: u8,
    pub points: Vec<VergePoint>,
}

#[derive(Clone, Debug)]
pub struct ObjectPart {
    pub top_line: u8,
    pub bottom_line: u8,
    pub left_col: i32,
    pub right_col: i32,
    pub fill_byte: u8,
    pub outline_byte: u8,
    pub extra_edges: Vec<(i32, u8)>,
}

#[derive(Clone, Debug)]
pub struct DrawnObject {
    pub kind: u8,
    pub number: u8,
    pub scale_up: u8,
    pub scale_down: u8,
    pub x: u8,
    pub y: u8,
    pub parts: Vec<ObjectPart>,
}

#[derive(Clone, Debug, Default)]
pub struct DashboardState {
    pub revs: u8,
    pub gear: u8,
    pub speed: u8,
    pub steering: (u8, u8),
    pub assist: bool,
    pub engine: bool,
    pub lights: (u8, u8),
}

#[derive(Clone, Debug)]
pub struct Scene {
    pub edges: Vec<VergeEdge>,
    pub objects: Vec<DrawnObject>,
    pub background: [u8; 80],
    pub horizon: u8,
    pub fence: bool,
    pub mirrors: HashMap<u8, Option<(u8, u8)>>,
    pub text: HashMap<(u8, u8), u8>,
    pub dashboard: DashboardState,
}

impl Default for Scene {
    fn default() -> Self {
        Self {
            edges: Vec::new(),
            objects: Vec::new(),
            background: [0; 80],
            horizon: 0,
            fence: false,
            mirrors: HashMap::new(),
            text: HashMap::new(),
            dashboard: DashboardState::default(),
        }
    }
}

/// `DrawTrack`: a pass starts drawing the track view (text and mirrors carry over).
pub fn new_pass(g: &mut GameState) {
    let text = std::mem::take(&mut g.scene.text);
    let mirrors = std::mem::take(&mut g.scene.mirrors);
    g.scene = Scene {
        text,
        mirrors,
        ..Scene::default()
    };
}

/// `DrawVergeEdge`: a new verge edge of type `kind`.
pub fn verge_edge(g: &mut GameState, kind: u8) {
    g.scene.edges.push(VergeEdge {
        kind,
        points: Vec::new(),
    });
}

/// `DrawSegmentEdge`: the edge's next point, verge buffer entries `x` (yaw) and `y` (pitch).
pub fn verge_point(g: &mut GameState, x: u8, y: u8, colour: u8, drawn: bool) {
    let Some(edge) = g.scene.edges.last_mut() else {
        return;
    };
    let yaw = ((g.m[S::xVergeRightLo + x as usize] as u16)
        | ((g.m[S::xVergeRightHi + x as usize] as u16) << 8)) as i16;
    edge.points.push(VergePoint {
        yaw,
        pitch: g.m[S::yVergeRight + y as usize],
        colour,
        drawn,
    });
}

/// `DrawFence`: the view is all fence.
pub fn fence(g: &mut GameState) {
    g.scene.fence = true;
}

/// `DrawObject`: an object goes into the view.
pub fn drawn_object(g: &mut GameState) {
    g.scene.objects.push(DrawnObject {
        kind: g.m[S::objectType],
        number: g.x,
        scale_up: g.m[S::scaleUp],
        scale_down: g.m[S::scaleDown],
        x: g.m[S::xPixelCoord],
        y: g.m[S::yPixelCoord],
        parts: Vec::new(),
    });
}

fn column(m: &[u8; 65536], v: u8) -> i32 {
    let sv = (v as i8) as i32;
    // Python int(sv / 2): truncates toward zero, matching 6502's _half_edge.
    (sv / 2) + (m[S::xPixelCoord] as i32)
}

/// `DrawObjectEdges`: the part about to be drawn.
pub fn object_part(g: &mut GameState) {
    let Some(obj) = g.scene.objects.last_mut() else {
        return;
    };
    let c = g.m[S::colourData];
    obj.parts.push(ObjectPart {
        top_line: g.m[S::topTrackLine],
        bottom_line: g.m[S::bottomTrackLine],
        left_col: column(&g.m, g.m[S::thisEdge]),
        right_col: column(&g.m, g.m[S::nextEdge]),
        fill_byte: g.m[S::objectPalette + (c & 3) as usize],
        outline_byte: g.m[S::objectPalette + ((c >> 2) & 3) as usize],
        extra_edges: Vec::new(),
    });
}

/// `DrawObjectEdges` (`Drob10`): an extra edge inside the part being drawn.
pub fn object_extra_edge(g: &mut GameState) {
    let Some(obj) = g.scene.objects.last_mut() else {
        return;
    };
    let Some(part) = obj.parts.last_mut() else {
        return;
    };
    let col = column(&g.m, g.m[S::nextEdge]);
    let fill = g.m[S::objectPalette + (g.m[S::colourData] & 3) as usize];
    part.extra_edges.push((col, fill));
}

/// `DrawCarInMirror`: segment shows a car from line `first` to `last - 1` (none if `last == 0`).
pub fn mirror(g: &mut GameState, segment: u8, first: u8, last: u8) {
    let val = if last != 0 { Some((first, last)) } else { None };
    g.scene.mirrors.insert(segment, val);
}

/// `PrintCharacter` (custom screen): `code` at `(xCursor, yCursor)`.
pub fn character(g: &mut GameState, code: u8) {
    g.scene
        .text
        .insert((g.m[S::xCursor], g.m[S::yCursor]), code);
}

/// `DrawTrackView`: the pass goes on the screen.
pub fn show(g: &mut GameState) {
    g.scene
        .background
        .copy_from_slice(&g.m[S::backgroundColour..S::backgroundColour + 80]);
    g.scene.horizon = g.m[S::horizonLine];
    g.scene.dashboard = DashboardState {
        revs: g.m[S::revCount],
        gear: g.m[S::gearNumber],
        speed: g.m[S::playerSpeedHi],
        steering: (g.m[S::steeringHi], g.m[S::steeringLo]),
        assist: (g.m[S::configAssist] & 0x80) != 0,
        engine: (g.m[S::engineStatus] & 0x80) != 0,
        lights: (g.m[S::raceStarted], g.m[S::raceStarting]),
    };
    g.scene_shown = g.scene.clone();
}

