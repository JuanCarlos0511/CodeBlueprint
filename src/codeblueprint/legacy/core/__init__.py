"""
core — Núcleo del Skeletonizer.

Exporta los componentes fundamentales: modelos de datos, interfaz base,
registro de parsers y detector de entorno.
"""

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.detector import EnvironmentDetector
from codeblueprint.legacy.core.models import (
    DetectedEnvironment,
    FileNode,
    FunctionModel,
    ProjectSkeleton,
)
from codeblueprint.legacy.core.registry import get_all_parsers, register_parser

__all__ = [
    "BaseParser",
    "EnvironmentDetector",
    "DetectedEnvironment",
    "FileNode",
    "FunctionModel",
    "ProjectSkeleton",
    "get_all_parsers",
    "register_parser",
]
