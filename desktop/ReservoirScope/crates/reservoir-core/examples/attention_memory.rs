//! Read one bounded numerical request from stdin and emit one selection as JSON.
//! No model calls, journal text, file paths or session access.
use reservoir_core::attention_memory::{select, Request};
use std::io::{self, Read};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    const LIMIT: u64 = 64 * 1024 * 1024;
    let mut bytes = Vec::new();
    io::stdin().lock().take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err("Attention memory request exceeds 64 MiB".into());
    }
    let request: Request = serde_json::from_slice(&bytes)?;
    println!("{}", serde_json::to_string(&select(&request)?)?);
    Ok(())
}
