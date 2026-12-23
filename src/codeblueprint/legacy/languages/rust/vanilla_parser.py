"""
languages/rust/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser genérico para proyectos Rust puros (sin framework específico).

Detecta funciones ``fn`` (públicas, privadas, async) y extrae la
edición del compilador desde ``Cargo.toml``.
"""

from __future__ import annotations

import logging
import os
import re
from typing import List

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  Patrón regex para funciones Rust                                   #
# ------------------------------------------------------------------ #
#  Captura:                                                           #
#    - Visibilidad opcional:  pub / pub(crate) / pub(super) / etc.    #
#    - Async opcional                                                 #
#    - Nombre de la función                                           #
#    - Genéricos opcionales <T, U>                                    #
#    - Parámetros (cualquier contenido entre paréntesis)              #
#    - Tipo de retorno opcional  -> Type                              #
#    - Cláusula where opcional                                        #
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
class RustVanillaParser(BaseParser):
    """Parser para proyectos Rust sin framework específico.

    Detecta la edición de Rust leyendo ``Cargo.toml`` y extrae todas
    las declaraciones ``fn`` del código fuente ``.rs``.
    """

    language: str = "Rust"
    framework: str = "vanilla"
    priority: int = 1

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto Rust: presencia de ``Cargo.toml``."""
        return ["Cargo.toml"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".rs"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la edición de Rust desde ``Cargo.toml``.

        Busca el campo ``edition = "YYYY"`` bajo la sección ``[package]``
        y devuelve el año encontrado (e.g. ``"2021"``).

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Edición detectada o ``"unknown"``.
        """
        cargo_path = os.path.join(project_path, "Cargo.toml")
        content = self.safe_read_file(cargo_path)
        if not content:
            logger.debug("No se encontró Cargo.toml en %s", project_path)
            return "unknown"

        # Buscar edition = "YYYY" en la sección [package]
        match = re.search(
            r'edition\s*=\s*["\'](\d{4})["\']',
            content,
        )
        if match:
            edition = match.group(1)
            logger.info("Edición de Rust detectada: %s", edition)
            return edition

        logger.debug("Campo 'edition' no encontrado en Cargo.toml")
        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae todas las declaraciones ``fn`` de un archivo ``.rs``.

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
            "Extrayendo funciones Rust de %s (%d caracteres)",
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
