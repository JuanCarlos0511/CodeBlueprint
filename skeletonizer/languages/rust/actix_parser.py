"""
languages/rust/actix_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos Rust que utilizan el framework **Actix-Web**.

Extiende la detección del parser vanilla para identificar la presencia
de ``actix-web`` en las dependencias de ``Cargo.toml`` y extraer su
versión.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import List

from skeletonizer.core.base_parser import BaseParser
from skeletonizer.core.models import FunctionModel
from skeletonizer.core.registry import register_parser

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  Patrón regex para funciones Rust (mismo que vanilla)               #
# ------------------------------------------------------------------ #

_RUST_FN_PATTERN: str = (
    r"(?:pub(?:\s*\([^)]*\))?\s+)?"       # visibilidad opcional
    r"(?:async\s+)?"                       # async opcional
    r"fn\s+"                               # palabra clave fn
    r"([a-zA-Z0-9_]+)"                    # (1) nombre de la función
    r"\s*(?:<[^>]*>)?"                     # genéricos opcionales
    r"\s*\([^)]*\)"                        # parámetros
    r"\s*(?:->\s*"                         # flecha de retorno opcional
    r"([a-zA-Z0-9_<>&\[\]:,'\ \t]+))?"    # (2) tipo de retorno (sin saltos)
    r"\s*(?:where\s+[^{]*)?"              # cláusula where opcional
    r"\{"                                  # apertura del cuerpo
)


@register_parser
class ActixParser(BaseParser):
    """Parser para proyectos Rust con framework Actix-Web.

    Detecta la versión de ``actix-web`` en ``Cargo.toml`` y extrae
    las funciones ``fn`` del código fuente, incluyendo handlers
    decorados con macros de ruta de Actix (``#[get]``, ``#[post]``, etc.).
    """

    language: str = "Rust"
    framework: str = "Actix-Web"
    priority: int = 10

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto Actix-Web.

        Se requiere tanto ``Cargo.toml`` como la dependencia
        ``actix-web`` dentro de este archivo.
        """
        return ["Cargo.toml", "actix-web"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".rs"]

    def matches_project(self, project_path: str) -> bool:
        """Verifica que ``Cargo.toml`` exista y contenga ``actix-web``.

        Sobrescribe el método base para realizar una validación más
        específica: no basta con que exista ``Cargo.toml``, sino que
        debe declarar ``actix-web`` como dependencia.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        bool
            ``True`` si el proyecto usa Actix-Web.
        """
        cargo_path = os.path.join(project_path, "Cargo.toml")
        content = self.safe_read_file(cargo_path)
        if not content:
            return False

        return "actix-web" in content

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de ``actix-web`` desde ``Cargo.toml``.

        Busca patrones como:
        - ``actix-web = "4.0"``
        - ``actix-web = { version = "4.0", ... }``

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Versión detectada de actix-web o ``"unknown"``.
        """
        cargo_path = os.path.join(project_path, "Cargo.toml")
        content = self.safe_read_file(cargo_path)
        if not content:
            logger.debug("No se encontró Cargo.toml en %s", project_path)
            return "unknown"

        # Formato simple:  actix-web = "X.Y.Z"
        match = re.search(
            r'actix-web\s*=\s*["\']([^"\']+)["\']',
            content,
        )
        if match:
            version = match.group(1).strip()
            logger.info("Versión de actix-web detectada: %s", version)
            return version

        # Formato tabla inline:  actix-web = { version = "X.Y.Z", ... }
        match = re.search(
            r'actix-web\s*=\s*\{[^}]*version\s*=\s*["\']([^"\']+)["\']',
            content,
        )
        if match:
            version = match.group(1).strip()
            logger.info("Versión de actix-web detectada (tabla): %s", version)
            return version

        logger.debug("Versión de actix-web no encontrada en Cargo.toml")
        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae todas las declaraciones ``fn`` de un archivo ``.rs``.

        Utiliza el mismo patrón de extracción que el parser vanilla de
        Rust. Los handlers de Actix-Web decorados con ``#[get(...)]``,
        ``#[post(...)]``, etc. se capturan como funciones normales.

        Parameters
        ----------
        file_content:
            Contenido completo del archivo fuente Rust.
        file_path:
            Ruta del archivo (para contexto de logging).

        Returns
        -------
        List[FunctionModel]
            Lista de funciones encontradas con nombre, tipo de retorno
            y número de línea.
        """
        if not file_content or not file_content.strip():
            return []

        logger.debug(
            "Extrayendo funciones Actix-Web de %s (%d caracteres)",
            file_path or "<sin ruta>",
            len(file_content),
        )

        functions = self.apply_regex(
            _RUST_FN_PATTERN,
            file_content,
            name_group=1,
            return_type_group=2,
            default_return_type="()",
        )

        logger.debug(
            "Se encontraron %d funciones en %s",
            len(functions),
            file_path or "<sin ruta>",
        )
        return functions
