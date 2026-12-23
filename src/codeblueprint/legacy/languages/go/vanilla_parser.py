"""
languages/go/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos Go estándar (sin framework específico).

Detecta proyectos Go mediante la presencia de ``go.mod`` y extrae
funciones de archivos ``.go`` usando expresiones regulares.
Go tiene una sintaxis particular para funciones: el receptor (method
receiver) aparece entre paréntesis antes del nombre, y el tipo de
retorno puede ser simple, múltiple (entre paréntesis) o estar ausente.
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

# Patrón regex para funciones Go:
#   func [( receiver )] NombreFuncion( params ) [( retornos ) | tipoRetorno] {
#
# Grupo 1 = nombre de la función
# Grupo 2 = tipo de retorno múltiple (entre paréntesis), si existe
# Grupo 3 = tipo de retorno simple, si existe
GO_FUNC_PATTERN: str = (
    r"func\s+"
    r"(?:\([^\)]+\)\s+)?"          # Receptor opcional (e.g. (s *Server))
    r"([a-zA-Z0-9_]+)\s*"          # Grupo 1: nombre de la función
    r"\([^)]*\)\s*"                # Parámetros
    r"(?:"
    r"\(([^)]+)\)"                 # Grupo 2: retorno múltiple (int, error)
    r"|"
    r"([a-zA-Z0-9_\*\[\]]+)"      # Grupo 3: retorno simple (string, *Foo)
    r")?\s*\{"
)


@register_parser
class GoVanillaParser(BaseParser):
    """Parser para proyectos Go estándar (módulos Go sin framework web)."""

    language: str = "Go"
    framework: str = "vanilla"
    priority: int = 1

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Archivo indicador de un proyecto Go."""
        return ["go.mod"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".go"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Go configurada en el proyecto.

        Lee ``go.mod`` y busca la directiva ``go X.XX`` que declara
        la versión mínima del lenguaje requerida.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Versión de Go (p. ej. ``"1.22"``) o ``"unknown"``.
        """
        go_mod_path = Path(project_path) / "go.mod"
        if not go_mod_path.exists():
            return "unknown"

        content = self.safe_read_file(str(go_mod_path))
        if not content:
            return "unknown"

        # Buscar línea: go 1.22
        match = re.search(r"^go\s+(\d+\.\d+(?:\.\d+)?)", content, re.MULTILINE)
        if match:
            return match.group(1).strip()

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones Go del contenido de un archivo ``.go``.

        Se usa extracción personalizada en lugar de ``apply_regex``
        directamente, porque Go tiene dos grupos posibles para el tipo
        de retorno (simple vs. múltiple) y se debe elegir el correcto.

        Parameters
        ----------
        file_content:
            Contenido completo del archivo fuente.
        file_path:
            Ruta del archivo (para logging / contexto).

        Returns
        -------
        List[FunctionModel]
            Lista de funciones encontradas.
        """
        logger.debug("Extrayendo funciones Go de: %s", file_path or "<stdin>")
        return self._extract_go_functions(file_content)

    # ------------------------------------------------------------------ #
    #  Helpers internos                                                    #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_go_functions(content: str) -> List[FunctionModel]:
        """Extrae funciones de código Go con manejo de retorno dual.

        El patrón captura el tipo de retorno en dos grupos alternativos:
        - Grupo 2: retorno múltiple, e.g. ``(int, error)``
        - Grupo 3: retorno simple, e.g. ``string``

        Si ninguno coincide, se asume ``void`` (Go no tiene un tipo
        void explícito, pero indica que la función no devuelve nada).
        """
        results: List[FunctionModel] = []

        try:
            compiled = re.compile(GO_FUNC_PATTERN, re.MULTILINE | re.DOTALL)
        except re.error as exc:
            logger.error("Regex inválida para Go: %s", exc)
            return results

        # Pre-computar offsets de línea para mapear posición → número de línea
        lines = content.split("\n")
        line_offsets: List[int] = []
        offset = 0
        for line in lines:
            line_offsets.append(offset)
            offset += len(line) + 1  # +1 por '\n'

        for match in compiled.finditer(content):
            func_name = match.group(1)
            if not func_name:
                continue

            # Determinar tipo de retorno: grupo 2 (múltiple) o grupo 3 (simple)
            return_type = "void"
            multiple_return = match.group(2)
            single_return = match.group(3)

            if multiple_return and multiple_return.strip():
                return_type = f"({multiple_return.strip()})"
            elif single_return and single_return.strip():
                return_type = single_return.strip()

            # Calcular número de línea (1-indexed)
            match_start = match.start()
            line_number = 1
            for i, lo in enumerate(line_offsets):
                if lo > match_start:
                    line_number = i
                    break
            else:
                line_number = len(lines)

            results.append(
                FunctionModel(
                    name=func_name,
                    return_type=return_type,
                    line=line_number,
                )
            )

        return results
