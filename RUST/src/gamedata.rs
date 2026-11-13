//! Locates and loads the original Acornsoft REVS binaries and fonts.
//!
//! Searches `REVS_DATA_DIR`, `./Data`, `./PYTHON/Data`, `../PYTHON/Data`,
//! `../Acornsoft REVS (Model B)/PYTHON/Data`, and paths relative to the
//! executable. Falls back to `REFERENCE/` layout if `Revs2.bin` is not in a
//! flat `Data/` folder.

use std::path::{Path, PathBuf};

use crate::track_symbols::Track;

pub fn track_filename(track: Track) -> &'static str {
    match track {
        Track::Silverstone => "Silverstone.bin",
        Track::BrandsHatch => "BrandsHatch.bin",
        Track::DoningtonPark => "DoningtonPark.bin",
        Track::Nurburgring => "Nurburgring.bin",
        Track::OultonPark => "OultonPark.bin",
        Track::Snetterton => "Snetterton.bin",
    }
}

pub fn track_from_name(name: &str) -> Option<Track> {
    match name.to_ascii_lowercase().as_str() {
        "silverstone" => Some(Track::Silverstone),
        "brandshatch" | "brands_hatch" | "brands" => Some(Track::BrandsHatch),
        "doningtonpark" | "donington_park" | "donington" => Some(Track::DoningtonPark),
        "nurburgring" => Some(Track::Nurburgring),
        "oultonpark" | "oulton_park" | "oulton" => Some(Track::OultonPark),
        "snetterton" => Some(Track::Snetterton),
        _ => None,
    }
}

pub struct GameData {
    pub revs2: Vec<u8>,
    pub track_bin: Vec<u8>,
    pub pluscrn: Vec<u8>,
    pub mos_font: Vec<u8>,
    pub teletext_font: Vec<u8>,
}

fn candidate_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    if let Ok(env_dir) = std::env::var("REVS_DATA_DIR") {
        dirs.push(PathBuf::from(env_dir));
    }
    if let Ok(cwd) = std::env::current_dir() {
        dirs.push(cwd.join("Data"));
        dirs.push(cwd.join("PYTHON/Data"));
        if let Some(p) = cwd.parent() {
            dirs.push(p.join("Data"));
            dirs.push(p.join("PYTHON/Data"));
            dirs.push(p.join("Acornsoft REVS (Model B)/PYTHON/Data"));
            if let Some(pp) = p.parent() {
                dirs.push(pp.join("Acornsoft REVS (Model B)/PYTHON/Data"));
            }
        }
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(d) = exe.parent() {
            dirs.push(d.join("Data"));
            if let Some(p) = d.parent() {
                dirs.push(p.join("Data"));
            }
        }
    }
    dirs
}

pub fn find_data_dir() -> Option<PathBuf> {
    candidate_dirs()
        .into_iter()
        .find(|d| d.join("Revs2.bin").is_file() && d.join("mos_font.bin").is_file())
}

fn load_file(dir: &Path, name: &str) -> Result<Vec<u8>, String> {
    let p = dir.join(name);
    std::fs::read(&p).map_err(|e| format!("Failed to read {}: {e}", p.display()))
}

impl GameData {
    pub fn load(track: Track) -> Result<Self, String> {
        let dir = find_data_dir().ok_or_else(|| {
            "Could not find game data directory (expected Revs2.bin and mos_font.bin in Data/ or REVS_DATA_DIR)".to_string()
        })?;
        Self::load_from_dir(&dir, track)
    }

    pub fn load_from_dir(dir: &Path, track: Track) -> Result<Self, String> {
        Ok(Self {
            revs2: load_file(dir, "Revs2.bin")?,
            track_bin: load_file(dir, track_filename(track))?,
            pluscrn: load_file(dir, "PLUSCRN.bin")?,
            mos_font: load_file(dir, "mos_font.bin")?,
            teletext_font: load_file(dir, "teletext_font.bin")?,
        })
    }
}

