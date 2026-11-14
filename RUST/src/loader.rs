//! Revs+ title screen (`PLUSCRN`) and Mode 7 track selection menu.
//!
//! Ported from `PYTHON/revs/loader.py`.

use crate::track_symbols::Track;

pub const TRACKS: [Track; 6] = [
    Track::BrandsHatch,
    Track::DoningtonPark,
    Track::Nurburgring,
    Track::OultonPark,
    Track::Silverstone,
    Track::Snetterton,
];

const NAMES: [&str; 6] = [
    "BRANDS HATCH",
    "DONINGTON PARK",
    "NURBURGRING",
    "OULTON PARK",
    "SILVERSTONE",
    "SNETTERTON",
];

const SCREEN: usize = 0x7C00;
pub const LOADING_FRAMES: u64 = 150;

pub struct Mode7Writer<'a> {
    scr: &'a mut [u8; 65536],
    x: usize,
    y: usize,
}

impl<'a> Mode7Writer<'a> {
    pub fn new(scr: &'a mut [u8; 65536]) -> Self {
        scr[SCREEN..SCREEN + 1000].fill(32);
        Self { scr, x: 0, y: 0 }
    }

    pub fn vdu(&mut self, codes: &[u8]) {
        for &c in codes {
            if self.y < 25 && self.x < 40 {
                self.scr[SCREEN + self.y * 40 + self.x] = c;
            }
            self.x += 1;
            if self.x == 40 {
                self.x = 0;
                self.y += 1;
            }
        }
    }

    pub fn text(&mut self, s: &str) {
        self.vdu(s.as_bytes());
    }

    pub fn newline(&mut self, n: usize) {
        self.x = 0;
        self.y += n;
    }

    pub fn tab(&mut self, x: usize, y: usize) {
        self.x = x;
        self.y = y;
    }

    pub fn scr_ref(&self) -> &[u8; 65536] {
        self.scr
    }

    pub fn into_scr(self) -> &'a mut [u8; 65536] {
        self.scr
    }
}

pub fn loading_screen(scr: &mut [u8; 65536], pluscrn: &[u8]) {
    let n = pluscrn.len().min(1000);
    scr[SCREEN..SCREEN + n].copy_from_slice(&pluscrn[..n]);
}

pub fn menu<'a>(scr: &'a mut [u8; 65536]) -> Mode7Writer<'a> {
    let mut w = Mode7Writer::new(scr);
    w.newline(2);
    w.vdu(&[151]);
    w.vdu(&[185; 39]);
    for _ in 0..2 {
        w.vdu(&[
            141, 133, 32, 32, 32, 32, 82, 131, 69, 134, 86, 130, 83, 32, 32, 32, 133, 82, 131, 69,
            134, 86, 130, 83, 32, 32, 32, 133, 82, 131, 69, 134, 86, 130, 83,
        ]);
        w.newline(1);
    }
    w.vdu(&[151]);
    w.vdu(&[185; 39]);
    w.newline(3);
    w.vdu(&[134, 136]);
    w.text("    PRESS");
    w.newline(2);
    for (i, name) in NAMES.iter().enumerate() {
        w.vdu(&[32, 32, 32, 32, 32, 132, 157, 134]);
        w.text(&format!("{}  ", i + 1));
        w.vdu(&[156, 131]);
        w.text(&format!("       {name}"));
        w.newline(2);
    }
    w
}

pub fn choose(w: &mut Mode7Writer<'_>, number: usize) {
    w.tab(5, 9 + 2 * number);
    w.vdu(&[129, 157, 131]);
    w.tab(0, 24);
    w.vdu(&[134]);
    w.text("     PRESS SPACE BAR TO CONTINUE");
}
