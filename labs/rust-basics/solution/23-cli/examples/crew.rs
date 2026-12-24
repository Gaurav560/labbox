// Chapter 23, a worked example: a command line as a struct.  cargo run --example crew -- data/crew.csv --name Asha
use std::path::PathBuf;

use clap::Parser;

/// Show who works this week.
#[derive(Parser, Debug)]
#[command(name = "crew", version, about)]
struct CrewArgs {
    /// The crew list, a CSV file
    file: PathBuf,

    /// Only this person, like Asha
    #[arg(long)]
    name: Option<String>,

    /// The longest shift that is allowed, in hours
    #[arg(long, default_value_t = 9)]
    max_hours: u32,
}

fn main() {
    let args = CrewArgs::parse();
    println!("file:      {}", args.file.display());
    println!("name:      {:?}", args.name);
    println!("max_hours: {}", args.max_hours);
}
