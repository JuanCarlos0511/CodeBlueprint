"""Parsers para proyectos JavaScript / TypeScript."""
from codeblueprint.legacy.languages.javascript.express_parser import ExpressParser
from codeblueprint.legacy.languages.javascript.nestjs_parser import NestJSParser
from codeblueprint.legacy.languages.javascript.vanilla_parser import JavaScriptVanillaParser

__all__ = ["JavaScriptVanillaParser", "ExpressParser", "NestJSParser"]
