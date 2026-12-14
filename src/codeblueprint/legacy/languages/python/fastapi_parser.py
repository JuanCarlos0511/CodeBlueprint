"""
languages/python/fastapi_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos basados en **FastAPI**.

Detecta el framework buscando ``fastapi`` como dependencia en
``requirements.txt`` o ``pyproject.toml``.  Extrae tanto endpoints
decorados (``@app.get``, ``@router.post``, etc.) como funciones
regulares, deduplicando por nombre.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  Patrones regex                                                      #
# ------------------------------------------------------------------ #

# Endpoints decorados con @app.get / @router.post / etc.
_FASTAPI_ENDPOINT_PATTERN = (
    r"@(?:app|router)\."
    r"(?:get|post|put|delete|patch)"
    r"\(.*?\)\s*\n"                       # fin del decorador
    r"\s*(?:async\s+)?def\s+"
    r"([a-zA-Z0-9_]+)"                    # grupo 1 → nombre
    r"\s*\(.*?\)\s*"
    r"(?:->\s*([a-zA-Z0-9_\[\], |\"']+))?"  # grupo 2 → tipo retorno
    r"\s*:"
)

# Funciones regulares (sync / async) — mismo patrón que vanilla
_REGULAR_DEF_PATTERN = (
    r"^\s*(?:async\s+)?def\s+"
    r"([a-zA-Z0-9_]+)"
    r"\s*\(.*?\)\s*"
    r"(?:->\s*([a-zA-Z0-9_\[\], |\"']+))?"
    r"\s*:"
)


@register_parser
class FastAPIParser(BaseParser):
    """Parser especializado para proyectos FastAPI."""

    language: str = "Python"
    framework: str = "FastAPI"
    priority: int = 15

    # ------------------------------------------------------------------ #
    #  Métodos abstractos                                                 #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicador basado en contenido: ``'fastapi'`` dentro de dependencias."""
        return ["fastapi"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".py"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de FastAPI desde archivos de dependencias.

        Busca patrones como ``fastapi==0.100.0`` en ``requirements.txt``
        o la sección de dependencias de ``pyproject.toml``.
        """
        root = Path(project_path)

        # --- Buscar en requirements.txt ---
        version = self._parse_version_from_requirements(root)
        if version != "unknown":
            return version

        # --- Buscar en pyproject.toml ---
        version = self._parse_version_from_pyproject(root)
        if version != "unknown":
            return version

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae endpoints FastAPI y funciones regulares, deduplicando.

        Aplica dos pasadas de regex:
          1. Endpoints decorados (``@app.get``, ``@router.post``, …).
          2. Funciones ``def`` / ``async def`` regulares.

        Las funciones se deduplican por nombre para evitar que un
        endpoint aparezca dos veces (una por cada patrón).

        Parameters
        ----------
        file_content:
            Contenido completo del archivo ``.py``.
        file_path:
            Ruta del archivo (para contexto en logs).

        Returns
        -------
        List[FunctionModel]
        """
        # Paso 1: extraer endpoints decorados
        endpoints = self.apply_regex(
            _FASTAPI_ENDPOINT_PATTERN,
            file_content,
            return_type_group=2,
            default_return_type="unknown",
        )

        # Paso 2: extraer funciones regulares
        regular = self.apply_regex(
            _REGULAR_DEF_PATTERN,
            file_content,
            return_type_group=2,
            default_return_type="unknown",
        )

        # Deduplicar por nombre, priorizando los endpoints
        seen_names: set[str] = set()
        combined: List[FunctionModel] = []

        for func in endpoints:
            if func.name not in seen_names:
                seen_names.add(func.name)
                combined.append(func)

        for func in regular:
            if func.name not in seen_names:
                seen_names.add(func.name)
                combined.append(func)

        return combined

    # ------------------------------------------------------------------ #
    #  Helpers privados                                                    #
    # ------------------------------------------------------------------ #

    def _parse_version_from_requirements(self, root: Path) -> str:
        """Busca ``fastapi==X.X.X`` (u otro pin) en ``requirements.txt``."""
        content = self.safe_read_file(str(root / "requirements.txt"))
        if content is None:
            return "unknown"

        try:
            match = re.search(
                r"fastapi\s*[=~!<>]=*\s*([\d]+(?:\.[\d]+)*)",
                content,
                re.IGNORECASE,
            )
            if match:
                return match.group(1).strip()
        except (ValueError, AttributeError) as exc:
            logger.debug("Error parseando requirements.txt: %s", exc)

        return "unknown"

    def _parse_version_from_pyproject(self, root: Path) -> str:
        """Busca la versión de FastAPI dentro de ``pyproject.toml``."""
        content = self.safe_read_file(str(root / "pyproject.toml"))
        if content is None:
            return "unknown"

        try:
            # Coincide con "fastapi>=0.100.0" o "fastapi==0.100.0", etc.
            match = re.search(
                r'["\']fastapi\s*[=~!<>]=*\s*([\d]+(?:\.[\d]+)*)',
                content,
                re.IGNORECASE,
            )
            if match:
                return match.group(1).strip()
        except (ValueError, AttributeError) as exc:
            logger.debug("Error parseando pyproject.toml: %s", exc)

        return "unknown"
