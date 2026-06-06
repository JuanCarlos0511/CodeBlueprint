"""
core/models.py
~~~~~~~~~~~~~~
Modelos de datos inmutables para la salida del Skeletonizer.

Se usan dataclasses puras (stdlib) para mantener cero dependencias externas.
Cada modelo expone un método `to_dict()` para serialización JSON limpia.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class FunctionModel:
    """Representa una función extraída de un archivo fuente."""

    name: str
    return_type: str = "unknown"
    line: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "return_type": self.return_type,
            "line": self.line,
        }


@dataclass(frozen=True)
class FileNode:
    """Metadatos de un archivo fuente analizado."""

    file_name: str
    path: str
    functions: List[FunctionModel] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file": self.path,
            "functions": [fn.to_dict() for fn in self.functions],
        }


@dataclass(frozen=True)
class DetectedEnvironment:
    """Resultado de la detección de lenguaje / framework / versión."""

    language: str = "unknown"
    framework: str = "vanilla"
    version: str = "unknown"

    def to_dict(self) -> Dict[str, str]:
        return {
            "language": self.language,
            "framework": self.framework,
            "version": self.version,
        }


@dataclass
class ProjectSkeleton:
    """Esqueleto completo del proyecto – modelo raíz de la salida JSON."""

    project_root: str = ""
    detected_environment: DetectedEnvironment = field(
        default_factory=DetectedEnvironment
    )
    folder_structure: Dict[str, Any] = field(default_factory=dict)
    skeleton: List[FileNode] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_root": self.project_root,
            "detected_environment": self.detected_environment.to_dict(),
            "folder_structure": self.folder_structure,
            "skeleton": [node.to_dict() for node in self.skeleton],
        }
