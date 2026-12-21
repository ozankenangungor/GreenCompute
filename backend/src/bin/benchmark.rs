fn main() -> Result<(), Box<dyn std::error::Error>> {
    let result = greencompute::experiment::run().map_err(std::io::Error::other)?;
    println!("{}", serde_json::to_string_pretty(&result)?);
    Ok(())
}
