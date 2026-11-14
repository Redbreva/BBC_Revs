//! Locates, verifies, and (with user permission) downloads the original
//! Acornsoft REVS binaries and fonts into `Data/`.
//!
//! Mirrors `PYTHON/revs/gamedata.py` and `PYTHON/install_data.py`.

use std::io::{self, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

use crate::track_symbols::Track;

const MOXON: &str =
    "https://raw.githubusercontent.com/markmoxon/revs-source-code-bbc-micro/81ee59f5a1a4527b9fcd5ea3b2240a086216ebe4/";
const JSBEEB: &str =
    "https://raw.githubusercontent.com/mattgodbolt/jsbeeb/7bc75a1bd4225de948b9eb9ecc3462a50c9346fe/";

const DOWNLOADS: &[(&str, &str, &str)] = &[
    (
        "Revs2.bin",
        "4-reference-binaries/acornsoft/Revs2.bin",
        "13b9593b0fba171095d718c2e422a5f005a844a7aeb9e8e47e27e6e2b4799cc6",
    ),
    (
        "Silverstone.bin",
        "4-reference-binaries/acornsoft/Silverstone.bin",
        "4f2ad3d23bbedd066dcc9e3a376eeb02352cdb5b2bcfd710c7097d0e66715f36",
    ),
    (
        "BrandsHatch.bin",
        "4-reference-binaries/revsplus/BrandsHatch.bin",
        "3bd1d6bc95f9bd358ded4e9711b87f0b355ebcecac6e66e1b35cb4f951ab9777",
    ),
    (
        "DoningtonPark.bin",
        "4-reference-binaries/revsplus/DoningtonPark.bin",
        "af35d5d2237d725d3e2f48eba6548ee8779244f2b60abe02d8eba7972d6c0139",
    ),
    (
        "Nurburgring.bin",
        "4-reference-binaries/revsplus/Nurburgring.bin",
        "09f0c97123e96df5c778a3fa53a4673d0af036c14a941dcbe3a531001fe15dba",
    ),
    (
        "OultonPark.bin",
        "4-reference-binaries/revsplus/OultonPark.bin",
        "d6eee806fb856b1742c0690dc3dcce206503192ce383b9fe0d4fd709831f883a",
    ),
    (
        "Snetterton.bin",
        "4-reference-binaries/revsplus/Snetterton.bin",
        "d7014af604833a0dabd33e765db2c1e43ebe7af112a7d7a2e5090a83b5c86ba4",
    ),
    (
        "PLUSCRN.bin",
        "1-source-files/images/%24.PLUSCRN.bin",
        "d3eef773a8a8deb04b83d207fe08be6fb77afd80d7da8ae62fd8ba1820eebdea",
    ),
];

const OS_ROM_URL: &str = "public/roms/os.rom";
const OS_ROM_SHA: &str = "2d9fea69017864f6962704481829f95fee08446c8c3a13826d5d4e44000ac9de";
const TELETEXT_JS_URL: &str = "src/teletext_data.js";
const TELETEXT_JS_SHA: &str = "e9eeee7822ff6083f7ec19a5c62d498f9d3005eef1abde664b85fd8099a1572a";

const MOS_FONT_SHA: &str = "593944439d6fcef5c1dab4b0ae18d40c02667894b2e979af9b17c49121a51a6e";
const TELETEXT_FONT_SHA: &str = "c0d271eda351a0744a8c8bbd6a0832ad6a705ee755857f48f6f0b3798e3117a6";

const ALL_FILES: &[&str] = &[
    "Revs2.bin",
    "Silverstone.bin",
    "BrandsHatch.bin",
    "DoningtonPark.bin",
    "Nurburgring.bin",
    "OultonPark.bin",
    "Snetterton.bin",
    "PLUSCRN.bin",
    "mos_font.bin",
    "teletext_font.bin",
];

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

fn has_all_files(dir: &Path) -> bool {
    ALL_FILES.iter().all(|name| dir.join(name).is_file())
}

fn app_bundle_sibling_data(exe: &Path) -> Option<PathBuf> {
    let macos_dir = exe.parent()?;
    let contents_dir = macos_dir.parent()?;
    let app_dir = contents_dir.parent()?;
    if macos_dir.file_name()?.to_str() == Some("MacOS")
        && contents_dir.file_name()?.to_str() == Some("Contents")
        && app_dir.extension()?.to_str() == Some("app")
    {
        return app_dir.parent().map(|p| p.join("Data"));
    }
    None
}

fn candidate_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    if let Ok(env_dir) = std::env::var("REVS_DATA_DIR") {
        dirs.push(PathBuf::from(env_dir));
    }
    if let Ok(cwd) = std::env::current_dir() {
        dirs.push(cwd.join("Data"));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(d) = exe.parent() {
            dirs.push(d.join("Data"));
        }
        if let Some(d) = app_bundle_sibling_data(&exe) {
            dirs.push(d);
        }
    }
    if let Some(d) = user_data_dir() {
        dirs.push(d);
    }
    dirs
}

/// The app's own folder for the game data on a Mac:
/// ~/Library/Application Support/Acornsoft Revs/Data. A downloaded app runs
/// from a read-only place until it is moved (macOS's App Translocation), and
/// may be in /Applications, so the data cannot go beside it.
fn user_data_dir() -> Option<PathBuf> {
    #[cfg(target_os = "macos")]
    {
        let home = std::env::var_os("HOME")?;
        Some(PathBuf::from(home).join("Library/Application Support/Acornsoft Revs/Data"))
    }
    #[cfg(not(target_os = "macos"))]
    {
        None
    }
}

/// Default directory into which `install_data` writes `Data/`:
/// `REVS_DATA_DIR` if set, else (on a Mac, in an app bundle) the user's
/// Application Support folder, else `Data/` next to the executable.
fn default_install_dir() -> PathBuf {
    if let Ok(env_dir) = std::env::var("REVS_DATA_DIR") {
        return PathBuf::from(env_dir);
    }
    if let Ok(exe) = std::env::current_exe() {
        if app_bundle_sibling_data(&exe).is_some() {
            if let Some(d) = user_data_dir() {
                return d;
            }
        }
        if let Some(d) = app_bundle_sibling_data(&exe) {
            return d;
        }
        if let Some(d) = exe.parent() {
            return d.join("Data");
        }
    }
    PathBuf::from("Data")
}

pub fn find_data_dir() -> Option<PathBuf> {
    candidate_dirs().into_iter().find(|d| has_all_files(d))
}

fn load_file(dir: &Path, name: &str) -> Result<Vec<u8>, String> {
    let p = dir.join(name);
    std::fs::read(&p).map_err(|e| format!("Failed to read {}: {e}", p.display()))
}

// ------------------------------------------------------------------- SHA-256

fn sha256_hex(data: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let bit_len = (data.len() as u64) * 8;
    let mut msg = Vec::with_capacity(data.len() + 72);
    msg.extend_from_slice(data);
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes(chunk[i * 4..i * 4 + 4].try_into().unwrap());
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);
            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }
        for (slot, delta) in h.iter_mut().zip([a, b, c, d, e, f, g, hh]) {
            *slot = slot.wrapping_add(delta);
        }
    }
    let mut out = String::with_capacity(64);
    for word in h {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{word:08x}");
    }
    out
}

fn check_sha(name: &str, data: &[u8], expected: &str) -> Result<(), String> {
    let got = sha256_hex(data);
    if got != expected {
        return Err(format!(
            "{name} is not the expected file (SHA-256 {got}, expected {expected})"
        ));
    }
    Ok(())
}

fn fetch_and_check(name: &str, url: &str, expected_sha: &str) -> Result<Vec<u8>, String> {
    println!("  {name:<18} {url}");
    let out = Command::new("curl")
        .args(["-fsSL", "--max-time", "60", url])
        .output()
        .map_err(|e| format!("could not run curl to download {name}: {e}"))?;
    if !out.status.success() {
        let err = String::from_utf8_lossy(&out.stderr);
        return Err(format!("could not download {name}: {}", err.trim()));
    }
    check_sha(name, &out.stdout, expected_sha)?;
    Ok(out.stdout)
}

fn build_mos_font(rom: &[u8]) -> Result<Vec<u8>, String> {
    if rom.len() != 16384 {
        return Err(format!("expected 16384-byte os.rom, got {}", rom.len()));
    }
    let font = rom[..768].to_vec();
    check_sha("mos_font.bin", &font, MOS_FONT_SHA)?;
    Ok(font)
}

fn build_teletext_font(js: &str) -> Result<Vec<u8>, String> {
    let start = js
        .find("new Uint8Array([")
        .ok_or_else(|| "teletext_data.js: missing Uint8Array".to_string())?;
    let end = js
        .rfind("]);")
        .ok_or_else(|| "teletext_data.js: missing ]);".to_string())?;
    let slice = &js[start..end];
    let bracket = slice
        .find('[')
        .ok_or_else(|| "teletext_data.js: missing [".to_string())?;
    let body = &slice[bracket + 1..];

    let mut bits = Vec::with_capacity(96 * 60);
    for line in body.lines() {
        let code = line.split("//").next().unwrap_or("");
        for tok in code.split(|c: char| !c.is_ascii_digit()) {
            match tok {
                "0" => bits.push(0u8),
                "1" => bits.push(1u8),
                "" => {}
                other => return Err(format!("teletext_data.js: unexpected token '{other}'")),
            }
        }
    }
    if bits.len() != 96 * 60 {
        return Err(format!(
            "teletext_data.js: expected {} bits, got {}",
            96 * 60,
            bits.len()
        ));
    }
    let mut rows = Vec::with_capacity(96 * 10);
    for chunk in bits.chunks_exact(6) {
        let mut v = 0u8;
        for &b in chunk {
            v = (v << 1) | b;
        }
        rows.push(v);
    }
    check_sha("teletext_font.bin", &rows, TELETEXT_FONT_SHA)?;
    Ok(rows)
}

fn install_to(data_dir: &Path) -> Result<(), String> {
    println!("Downloading the original game data:");
    let mut files: Vec<(&str, Vec<u8>)> = Vec::new();
    for &(name, rel, sha) in DOWNLOADS {
        let url = format!("{MOXON}{rel}");
        files.push((name, fetch_and_check(name, &url, sha)?));
    }
    let os_rom = fetch_and_check("os.rom", &format!("{JSBEEB}{OS_ROM_URL}"), OS_ROM_SHA)?;
    let tt_js_bytes = fetch_and_check(
        "teletext_data.js",
        &format!("{JSBEEB}{TELETEXT_JS_URL}"),
        TELETEXT_JS_SHA,
    )?;
    let tt_js = String::from_utf8(tt_js_bytes)
        .map_err(|e| format!("teletext_data.js is not UTF-8: {e}"))?;

    files.push(("mos_font.bin", build_mos_font(&os_rom)?));
    files.push(("teletext_font.bin", build_teletext_font(&tt_js)?));

    std::fs::create_dir_all(data_dir)
        .map_err(|e| format!("Could not create {}: {e}", data_dir.display()))?;
    for (name, data) in &files {
        let tmp = data_dir.join(format!("{name}.part"));
        std::fs::write(&tmp, data)
            .map_err(|e| format!("Could not write {}: {e}", tmp.display()))?;
        std::fs::rename(&tmp, data_dir.join(name))
            .map_err(|e| format!("Could not write {}: {e}", data_dir.join(name).display()))?;
    }
    println!(
        "All {} files checked and written to {}",
        files.len(),
        data_dir.display()
    );
    Ok(())
}

fn confirm_download(target: &Path) -> bool {
    if io::stdin().is_terminal() {
        println!(
            "Revs needs the original game data (the Acornsoft files, the Revs+ tracks and two fonts,\n\
             about 85 KB),\n\
             downloaded from Mark Moxon's Revs source and jsbeeb on GitHub into {}.",
            target.display()
        );
        print!("Download it now? [Y/n] ");
        let _ = io::stdout().flush();

        let mut answer = String::new();
        if io::stdin().read_line(&mut answer).is_err() {
            return false;
        }
        let ans = answer.trim().to_ascii_lowercase();
        matches!(ans.as_str(), "" | "y" | "yes")
    } else {
        #[cfg(target_os = "macos")]
        {
            let msg = format!(
                "Revs needs the original game data (about 85 KB) downloaded from GitHub into:\\n{}",
                target.display()
            );
            let script = format!(
                "display dialog \"{}\" with title \"Acornsoft Revs\" buttons {{\"Cancel\", \"Download\"}} default button \"Download\"",
                msg.replace('\"', "\\\"")
            );
            return Command::new("osascript")
                .args(["-e", &script])
                .status()
                .map(|s| s.success())
                .unwrap_or(false);
        }
        #[cfg(not(target_os = "macos"))]
        {
            false
        }
    }
}

impl GameData {
    pub fn load(track: Track) -> Result<Self, String> {
        let dir = find_data_dir().ok_or_else(|| {
            "Could not find game data directory (expected Revs2.bin and mos_font.bin in Data/ or REVS_DATA_DIR)".to_string()
        })?;
        Self::load_from_dir(&dir, track)
    }

    pub fn load_or_prompt(track: Track) -> Result<Self, String> {
        if let Some(dir) = find_data_dir() {
            return Self::load_from_dir(&dir, track);
        }
        let target = default_install_dir();
        if !confirm_download(&target) {
            return Err("Not downloaded. Cannot start without game data.".to_string());
        }
        install_to(&target)?;
        Self::load_from_dir(&target, track)
    }

    pub fn reload_track(&mut self, track: Track) -> Result<(), String> {
        let dir = find_data_dir().ok_or_else(|| "Data directory missing".to_string())?;
        self.track_bin = load_file(&dir, track_filename(track))?;
        Ok(())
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
