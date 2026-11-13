pub mod code_vars;
pub mod game;
pub mod picture;
pub mod state;
pub mod symbols;

fn main() {
    let _g = state::GameState::new();
    println!("Acornsoft REVS (Rust conversion in progress)");
}

