"""Parsers para proyectos JavaScript / TypeScript."""
from skeletonizer.languages.javascript.vanilla_parser import JavaScriptVanillaParser
from skeletonizer.languages.javascript.express_parser import ExpressParser
from skeletonizer.languages.javascript.nestjs_parser import NestJSParser

__all__ = ["JavaScriptVanillaParser", "ExpressParser", "NestJSParser"]
