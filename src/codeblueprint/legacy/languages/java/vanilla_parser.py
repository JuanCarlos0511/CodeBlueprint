"""
languages/java/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos Java estándar (sin framework específico).

Detecta proyectos Java mediante la presencia de ``pom.xml`` o
``build.gradle`` y extrae funciones/métodos de archivos ``.java``
usando expresiones regulares.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List, Optional

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser

logger = logging.getLogger(__name__)

# Patrón regex para métodos Java:
#   [modificador_acceso] [static] [final] TipoRetorno nombreMetodo(
# Grupo 1 = tipo de retorno, Grupo 2 = nombre del método.
JAVA_METHOD_PATTERN: str = (
    r"(?:(?:public|private|protected)\s+)?"
    r"(?:static\s+)?"
    r"(?:final\s+)?"
    r"([a-zA-Z0-9_<>\[\]]+)\s+"
    r"([a-zA-Z0-9_]+)\s*\("
)


@register_parser
class JavaVanillaParser(BaseParser):
    """Parser para proyectos Java vanilla (Maven / Gradle sin framework)."""

    language: str = "Java"
    framework: str = "vanilla"
    priority: int = 1

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Archivos indicadores de un proyecto Java."""
        return ["pom.xml", "build.gradle"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".java"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Java configurada en el proyecto.

        Busca en ``pom.xml`` las propiedades ``<maven.compiler.source>`` o
        ``<java.version>``.  Si no existe ``pom.xml``, intenta leer
        ``sourceCompatibility`` de ``build.gradle``.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Versión detectada (p. ej. ``"17"``) o ``"unknown"``.
        """
        root = Path(project_path)

        # --- Intentar con pom.xml ----------------------------------------
        pom_path = root / "pom.xml"
        if pom_path.exists():
            content = self.safe_read_file(str(pom_path))
            if content:
                version = self._parse_pom_version(content)
                if version:
                    return version

        # --- Intentar con build.gradle -----------------------------------
        gradle_path = root / "build.gradle"
        if gradle_path.exists():
            content = self.safe_read_file(str(gradle_path))
            if content:
                version = self._parse_gradle_version(content)
                if version:
                    return version

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae métodos Java del contenido de un archivo ``.java``.

        Utiliza ``apply_regex`` con ``name_group=2`` y
        ``return_type_group=1`` porque en Java el tipo de retorno
        precede al nombre del método.

        Parameters
        ----------
        file_content:
            Contenido completo del archivo fuente.
        file_path:
            Ruta del archivo (para logging / contexto).

        Returns
        -------
        List[FunctionModel]
            Lista de métodos encontrados.
        """
        logger.debug("Extrayendo métodos Java de: %s", file_path or "<stdin>")
        return self.apply_regex(
            JAVA_METHOD_PATTERN,
            file_content,
            name_group=2,
            return_type_group=1,
            default_return_type="void",
        )

    # ------------------------------------------------------------------ #
    #  Helpers internos                                                    #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_pom_version(content: str) -> Optional[str]:
        """Extrae la versión de Java desde un ``pom.xml``.

        Busca ``<maven.compiler.source>`` primero, luego
        ``<java.version>`` como alternativa.
        """
        # <maven.compiler.source>17</maven.compiler.source>
        match = re.search(
            r"<maven\.compiler\.source>\s*(.+?)\s*</maven\.compiler\.source>",
            content,
        )
        if match:
            return match.group(1).strip()

        # <java.version>17</java.version>
        match = re.search(
            r"<java\.version>\s*(.+?)\s*</java\.version>",
            content,
        )
        if match:
            return match.group(1).strip()

        return None

    @staticmethod
    def _parse_gradle_version(content: str) -> Optional[str]:
        """Extrae ``sourceCompatibility`` de un ``build.gradle``."""
        # sourceCompatibility = '17'  o  sourceCompatibility = JavaVersion.VERSION_17
        match = re.search(
            r"sourceCompatibility\s*=\s*['\"]?([^'\";\n]+)",
            content,
        )
        if match:
            value = match.group(1).strip().strip("'\"")
            # Normalizar JavaVersion.VERSION_17 → 17
            version_match = re.search(r"VERSION[_.](\d+)", value, re.IGNORECASE)
            if version_match:
                return version_match.group(1)
            return value

        return None
