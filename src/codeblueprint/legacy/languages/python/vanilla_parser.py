"""
languages/python/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser genérico para proyectos Python sin framework específico.

Detecta proyectos que contengan ``requirements.txt``, ``pyproject.toml``
o ``setup.py`` y **no** presenten indicadores de Django ni FastAPI.
Extrae funciones (sync y async) con sus tipos de retorno opcionales.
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
#  Patrón para funciones Python (sync/async con tipo de retorno)      #
# ------------------------------------------------------------------ #

_PYTHON_DEF_PATTERN = (
    r"^\s*(?:async\s+)?def\s+"          # opcional async, luego def
    r"([a-zA-Z0-9_]+)"                  # grupo 1 → nombre
    r"\s*\(.*?\)\s*"                     # parámetros (no capturados)
    r"(?:->\s*([a-zA-Z0-9_\[\], |\"']+))?"  # grupo 2 → tipo de retorno opcional
    r"\s*:"                              # dos puntos que cierran la firma
)

# Indicadores de frameworks que descartamos para el parser vanilla
_FRAMEWORK_INDICATORS = {"manage.py", "django", "fastapi"}


@register_parser
class PythonVanillaParser(BaseParser):
    """Parser vanilla para proyectos Python estándar (sin framework)."""

    language: str = "Python"
    framework: str = "vanilla"
    priority: int = 1

    # ------------------------------------------------------------------ #
    #  Métodos abstractos                                                 #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Archivos que indican un proyecto Python genérico."""
        return ["requirements.txt", "pyproject.toml", "setup.py"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".py"]

    def detect_version(self, project_path: str) -> str:
        """Intenta obtener la versión de Python desde ``pyproject.toml``.

        Busca el campo ``requires-python`` para determinar la versión
        mínima requerida.  Si no se encuentra, devuelve ``'unknown'``.
        """
        pyproject = Path(project_path) / "pyproject.toml"
        content = self.safe_read_file(str(pyproject))
        if content is None:
            return "unknown"

        try:
            # Buscar requires-python = ">=3.x" o similar
            match = re.search(
                r'requires-python\s*=\s*["\']([^"\']+)["\']',
                content,
            )
            if match:
                return match.group(1).strip()
        except (ValueError, AttributeError) as exc:
            logger.debug("Error parseando pyproject.toml: %s", exc)

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones ``def`` / ``async def`` con tipo de retorno.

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
        return self.apply_regex(
            _PYTHON_DEF_PATTERN,
            file_content,
            return_type_group=2,
            default_return_type="unknown",
        )

    # ------------------------------------------------------------------ #
    #  Override de matches_project                                        #
    # ------------------------------------------------------------------ #

    def matches_project(self, project_path: str) -> bool:
        """Coincide si hay indicadores Python **y** no hay indicadores de framework.

        Esto evita que el parser vanilla se active cuando Django o FastAPI
        son más apropiados.
        """
        root = Path(project_path)

        # Primero verificar que al menos un indicador genérico exista
        has_indicator = any(
            (root / ind).exists() for ind in self.get_indicators()
        )
        if not has_indicator:
            return False

        # Descartar si se detectan indicadores de frameworks específicos
        for fw_indicator in _FRAMEWORK_INDICATORS:
            # Indicador de archivo directo (e.g. manage.py)
            if (root / fw_indicator).exists():
                return False

            # Indicador basado en contenido (e.g. "django" en requirements.txt)
            if not fw_indicator.endswith((".py", ".txt", ".toml")):
                if self._indicator_in_config_files(root, fw_indicator):
                    return False

        return True
