"""
languages/javascript/nestjs_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos **NestJS** (framework TypeScript).

Detecta el proyecto mediante ``nest-cli.json`` o la dependencia
``@nestjs/core`` en ``package.json``.  Extrae métodos de clase con
anotaciones de tipo TypeScript (modificadores de acceso, ``async``,
tipo de retorno explícito).
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import List, Optional

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  Patrón de extracción para métodos TypeScript de clase               #
# ------------------------------------------------------------------ #

_RE_TS_METHOD = (
    r"^\s+(?:(?:public|private|protected)\s+)?(?:async\s+)?"
    r"([a-zA-Z0-9_]+)\s*\([^)]*\)\s*"
    r"(?::\s*([a-zA-Z0-9_<>\[\]\s|,]+))?\s*\{"
)


@register_parser
class NestJSParser(BaseParser):
    """Parser para proyectos NestJS (TypeScript)."""

    language: str = "TypeScript"
    framework: str = "NestJS"
    priority: int = 20

    # -------------------------------------------------------------- #
    #  Métodos abstractos requeridos                                   #
    # -------------------------------------------------------------- #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto NestJS.

        ``nest-cli.json`` es un indicador de archivo directo.
        ``@nestjs/core`` es un indicador basado en contenido que se
        busca dentro de ``package.json``.
        """
        return ["nest-cli.json", "@nestjs/core"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones procesadas por este parser (TypeScript)."""
        return [".ts"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de ``@nestjs/core`` en ``package.json``.

        Busca en ``dependencies`` primero y luego en
        ``devDependencies``.  Elimina prefijos semver.

        Returns
        -------
        str
            Versión de ``@nestjs/core`` o ``"unknown"``.
        """
        pkg = self._read_package_json(project_path)
        if pkg is None:
            return "unknown"

        for section in ("dependencies", "devDependencies"):
            try:
                version_raw: str = pkg[section]["@nestjs/core"]
                return self._strip_semver_prefix(version_raw)
            except (KeyError, TypeError):
                continue

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae métodos de clase TypeScript con anotaciones de tipo.

        El patrón captura:
        - Grupo 1: nombre del método.
        - Grupo 2: tipo de retorno (opcional, e.g. ``Promise<User>``).

        Parameters
        ----------
        file_content:
            Código fuente TypeScript completo.
        file_path:
            Ruta del archivo (informativo / logging).

        Returns
        -------
        List[FunctionModel]
        """
        functions = self.apply_regex(
            _RE_TS_METHOD,
            file_content,
            name_group=1,
            return_type_group=2,
            default_return_type="unknown",
        )

        # Ordenar por número de línea.
        functions.sort(key=lambda fn: fn.line)

        logger.debug(
            "nestjs_parser: %d métodos extraídos de %s",
            len(functions),
            file_path or "<stdin>",
        )
        return functions

    # -------------------------------------------------------------- #
    #  Override — matches_project                                      #
    # -------------------------------------------------------------- #

    def matches_project(self, project_path: str) -> bool:
        """Devuelve ``True`` si el proyecto contiene ``nest-cli.json``
        o ``@nestjs/core`` como dependencia en ``package.json``."""
        root = Path(project_path)

        # Indicador de archivo directo.
        if (root / "nest-cli.json").exists():
            return True

        # Indicador basado en contenido — buscar en package.json.
        pkg = self._read_package_json(project_path)
        if pkg is None:
            return False

        deps = set(pkg.get("dependencies", {}).keys())
        dev_deps = set(pkg.get("devDependencies", {}).keys())

        return "@nestjs/core" in deps or "@nestjs/core" in dev_deps

    # -------------------------------------------------------------- #
    #  Helpers internos                                                #
    # -------------------------------------------------------------- #

    def _read_package_json(self, project_path: str) -> Optional[dict]:
        """Lee y parsea ``package.json`` del proyecto."""
        pkg_file = Path(project_path) / "package.json"
        content = self.safe_read_file(str(pkg_file))
        if content is None:
            return None
        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Error al parsear package.json: %s", exc)
            return None

    @staticmethod
    def _strip_semver_prefix(version: str) -> str:
        """Elimina prefijos semver comunes (``^``, ``~``, ``>=``, etc.)."""
        return re.sub(r"^[~^>=<!\s]+", "", version.strip())
