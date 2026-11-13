pub mod code_vars;
pub mod game;
pub mod gamedata;
pub mod machine;
pub mod picture;
pub mod state;
pub mod symbols;
pub mod track_symbols;

fn main() {
    let _g = state::GameState::new();
    println!("Acornsoft REVS (Rust conversion in progress)");
}

