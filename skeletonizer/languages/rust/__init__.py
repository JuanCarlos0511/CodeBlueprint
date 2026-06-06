"""Parsers para proyectos Rust."""
from skeletonizer.languages.rust.vanilla_parser import RustVanillaParser
from skeletonizer.languages.rust.actix_parser import ActixParser

__all__ = ["RustVanillaParser", "ActixParser"]
