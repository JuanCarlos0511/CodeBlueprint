//! Traps for the v1 Rust regex: trait methods without a body, `impl Trait`
//! return types, where clauses, trait impls and code inside doc comments.
//!
//! ```
//! fn example_in_docs() -> u32 { 42 }
//! ```

use std::collections::HashMap;
use std::fmt;

pub trait Shape {
    fn area(&self) -> f64;
    fn name(&self) -> String {
        String::from("shape")
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Circle {
    pub radius: f64,
}

pub enum Kind {
    Round,
    Polygon { sides: u32 },
}

pub type Registry = HashMap<String, Box<dyn Shape>>;

impl Circle {
    pub const fn new(radius: f64) -> Self {
        Circle { radius }
    }

    pub(crate) fn scaled(&self, factor: f64) -> Result<Circle, String> {
        if factor <= 0.0 {
            return Err(format!("invalid factor {factor}"));
        }
        Ok(Circle { radius: self.radius * factor })
    }
}

impl Shape for Circle {
    fn area(&self) -> f64 {
        std::f64::consts::PI * self.radius * self.radius
    }
}

impl fmt::Display for Circle {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Circle({})", self.radius)
    }
}

pub fn largest<'a, T>(items: &'a [T]) -> Option<&'a T>
where
    T: PartialOrd,
{
    let mut best = items.first()?;
    for item in items {
        if item > best {
            best = item;
        }
    }
    Some(best)
}

pub fn evens(limit: u32) -> impl Iterator<Item = u32> {
    (0..limit).filter(|n| n % 2 == 0)
}

pub async fn fetch_all(
    urls: Vec<String>,
    retries: usize,
) -> Result<Vec<String>, Box<dyn std::error::Error>> {
    let _ = retries;
    Ok(urls)
}
