"""
languages/javascript/express_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos basados en **Express.js**.

Hereda los patrones de extracción de funciones del parser vanilla de
JavaScript y añade detección específica de Express: verifica que
``express`` aparezca en ``dependencies`` o ``devDependencies`` de
``package.json`` y extrae la versión del paquete.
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
#  Patrones de extracción (idénticos a vanilla JS)                    #
# ------------------------------------------------------------------ #

_RE_REGULAR_FUNCTION = (
    r"(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z0-9_$]+)\s*\("
)

_RE_ARROW_FUNCTION = (
    r"(?:export\s+)?(?:const|let|var)\s+([a-zA-Z0-9_$]+)"
    r"\s*=\s*(?:async\s*)?\(.*?\)\s*=>"
)


@register_parser
class ExpressParser(BaseParser):
    """Parser para proyectos Express.js."""

    language: str = "JavaScript"
    framework: str = "Express"
    priority: int = 10

    # -------------------------------------------------------------- #
    #  Métodos abstractos requeridos                                   #
    # -------------------------------------------------------------- #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto Express.

        Se usa ``\"express\"`` como indicador basado en contenido;
        ``BaseParser._indicator_in_config_files`` lo buscará dentro de
        ``package.json``.
        """
        return ["express"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones procesadas por este parser."""
        return [".js", ".mjs"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Express en ``package.json``.

        Busca en ``dependencies.express`` primero y luego en
        ``devDependencies.express``.  Elimina prefijos semver.

        Returns
        -------
        str
            Versión de Express o ``"unknown"``.
        """
        pkg = self._read_package_json(project_path)
        if pkg is None:
            return "unknown"

        # Buscar en dependencies y luego devDependencies.
        for section in ("dependencies", "devDependencies"):
            try:
                version_raw: str = pkg[section]["express"]
                return self._strip_semver_prefix(version_raw)
            except (KeyError, TypeError):
                continue

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones regulares y arrow functions del código JS.

        Utiliza los mismos patrones que el parser vanilla ya que Express
        no modifica la sintaxis del lenguaje.

        Parameters
        ----------
        file_content:
            Código fuente completo.
        file_path:
            Ruta del archivo (informativo).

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
        all_functions.sort(key=lambda fn: fn.line)

        logger.debug(
            "express_parser: %d funciones extraídas de %s",
            len(all_functions),
            file_path or "<stdin>",
        )
        return all_functions

    # -------------------------------------------------------------- #
    #  Override — matches_project                                      #
    # -------------------------------------------------------------- #

    def matches_project(self, project_path: str) -> bool:
        """Devuelve ``True`` si ``package.json`` contiene ``express``
        como dependencia directa o de desarrollo."""
        pkg = self._read_package_json(project_path)
        if pkg is None:
            return False

        deps = set(pkg.get("dependencies", {}).keys())
        dev_deps = set(pkg.get("devDependencies", {}).keys())

        return "express" in deps or "express" in dev_deps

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
