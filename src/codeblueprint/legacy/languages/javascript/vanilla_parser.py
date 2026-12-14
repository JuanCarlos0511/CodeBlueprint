"""
languages/javascript/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos JavaScript *sin* framework principal reconocido.

Detecta funciones regulares y arrow functions, lee la versión de Node
desde ``package.json → engines.node`` y se auto-descarta cuando el
proyecto contiene dependencias de frameworks conocidos (Express, NestJS,
React, Vue, Angular, etc.).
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

# Frameworks / bibliotecas que descartan el parser vanilla cuando
# aparecen como dependencia principal en package.json.
_FRAMEWORK_INDICATORS = frozenset({
    "express",
    "@nestjs/core",
    "@nestjs/common",
    "react",
    "react-dom",
    "next",
    "vue",
    "nuxt",
    "@angular/core",
    "svelte",
    "@sveltejs/kit",
    "gatsby",
    "remix",
    "fastify",
    "koa",
    "hapi",
    "@hapi/hapi",
})

# ------------------------------------------------------------------ #
#  Patrones de extracción                                             #
# ------------------------------------------------------------------ #

_RE_REGULAR_FUNCTION = (
    r"(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z0-9_$]+)\s*\("
)

_RE_ARROW_FUNCTION = (
    r"(?:export\s+)?(?:const|let|var)\s+([a-zA-Z0-9_$]+)"
    r"\s*=\s*(?:async\s*)?\(.*?\)\s*=>"
)


@register_parser
class JavaScriptVanillaParser(BaseParser):
    """Parser genérico para JavaScript puro (sin framework)."""

    language: str = "JavaScript"
    framework: str = "vanilla"
    priority: int = 1

    # -------------------------------------------------------------- #
    #  Métodos abstractos requeridos                                   #
    # -------------------------------------------------------------- #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto JavaScript genérico."""
        return ["package.json"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones procesadas por este parser."""
        return [".js", ".mjs"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Node desde ``engines.node`` en package.json.

        Elimina prefijos semver como ``^``, ``~``, ``>=``, etc.

        Returns
        -------
        str
            Versión detectada o ``"unknown"``.
        """
        pkg = self._read_package_json(project_path)
        if pkg is None:
            return "unknown"

        try:
            version_raw: str = pkg["engines"]["node"]
            return self._strip_semver_prefix(version_raw)
        except (KeyError, TypeError):
            return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones regulares y arrow functions del contenido JS.

        Parameters
        ----------
        file_content:
            Código fuente completo del archivo.
        file_path:
            Ruta del archivo (informativo / logging).

        Returns
        -------
        List[FunctionModel]
        """
        regular = self.apply_regex(
            _RE_REGULAR_FUNCTION,
            file_content,
            name_group=1,
            default_return_type="unknown",
        )
        arrows = self.apply_regex(
            _RE_ARROW_FUNCTION,
            file_content,
            name_group=1,
            default_return_type="unknown",
        )

        all_functions = regular + arrows
        # Ordenar por número de línea para una salida determinista.
        all_functions.sort(key=lambda fn: fn.line)

        logger.debug(
            "vanilla_parser: %d funciones extraídas de %s",
            len(all_functions),
            file_path or "<stdin>",
        )
        return all_functions

    # -------------------------------------------------------------- #
    #  Override — matches_project                                      #
    # -------------------------------------------------------------- #

    def matches_project(self, project_path: str) -> bool:
        """Devuelve ``True`` solo si ``package.json`` existe y NO contiene
        dependencias de frameworks conocidos (Express, React, etc.)."""
        root = Path(project_path)
        pkg_path = root / "package.json"

        if not pkg_path.exists():
            return False

        pkg = self._read_package_json(project_path)
        if pkg is None:
            # Si no se puede leer/parsear, asumimos que no es vanilla.
            return False

        # Revisar dependencies y devDependencies.
        deps = set(pkg.get("dependencies", {}).keys())
        dev_deps = set(pkg.get("devDependencies", {}).keys())
        all_deps = deps | dev_deps

        # Si alguna dependencia es un framework conocido → no es vanilla.
        if all_deps & _FRAMEWORK_INDICATORS:
            return False

        return True

    # -------------------------------------------------------------- #
    #  Helpers internos                                                #
    # -------------------------------------------------------------- #

    def _read_package_json(self, project_path: str) -> Optional[dict]:
        """Lee y parsea ``package.json`` del proyecto.

        Returns
        -------
        dict | None
            Diccionario con el contenido, o ``None`` si falla.
        """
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
