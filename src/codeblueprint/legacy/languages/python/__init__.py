"""Parsers para proyectos Python."""

from codeblueprint.legacy.languages.python.django_parser import DjangoParser
from codeblueprint.legacy.languages.python.fastapi_parser import FastAPIParser
from codeblueprint.legacy.languages.python.vanilla_parser import PythonVanillaParser

__all__ = ["PythonVanillaParser", "FastAPIParser", "DjangoParser"]
