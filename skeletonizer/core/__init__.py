"""
core — Núcleo del Skeletonizer.

Exporta los componentes fundamentales: modelos de datos, interfaz base,
registro de parsers y detector de entorno.
"""

from skeletonizer.core.base_parser import BaseParser
from skeletonizer.core.detector import EnvironmentDetector
from skeletonizer.core.models import (
    DetectedEnvironment,
    FileNode,
    FunctionModel,
    ProjectSkeleton,
)
from skeletonizer.core.registry import get_all_parsers, register_parser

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
