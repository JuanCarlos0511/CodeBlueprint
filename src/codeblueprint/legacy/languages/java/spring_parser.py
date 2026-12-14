"""
languages/java/spring_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos Java con Spring Boot.

Detecta la dependencia ``spring-boot-starter`` dentro de ``pom.xml``
o ``build.gradle`` y extrae la versión del framework desde el bloque
``<parent>`` de Maven o la versión declarada en Gradle.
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

# Mismo patrón de métodos Java que el parser vanilla.
JAVA_METHOD_PATTERN: str = (
    r"(?:(?:public|private|protected)\s+)?"
    r"(?:static\s+)?"
    r"(?:final\s+)?"
    r"([a-zA-Z0-9_<>\[\]]+)\s+"
    r"([a-zA-Z0-9_]+)\s*\("
)


@register_parser
class SpringBootParser(BaseParser):
    """Parser para proyectos Java con Spring Boot.

    Tiene prioridad superior al parser vanilla de Java para que,
    cuando se detecte Spring Boot, se use este parser en su lugar.
    """

    language: str = "Java"
    framework: str = "Spring Boot"
    priority: int = 15

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicador basado en contenido: la cadena se busca dentro de
        ``pom.xml`` / ``build.gradle`` automáticamente por
        ``_indicator_in_config_files``."""
        return ["spring-boot-starter"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".java"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Spring Boot del proyecto.

        Busca en ``pom.xml`` el bloque ``<parent>`` que contenga
        ``spring-boot-starter-parent`` y extrae su ``<version>``.
        Si no se encuentra, busca la versión de ``spring-boot-starter``
        en ``build.gradle``.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Versión de Spring Boot (p. ej. ``"3.2.5"``) o ``"unknown"``.
        """
        root = Path(project_path)

        # --- Intentar con pom.xml ----------------------------------------
        pom_path = root / "pom.xml"
        if pom_path.exists():
            content = self.safe_read_file(str(pom_path))
            if content:
                version = self._parse_spring_version_pom(content)
                if version:
                    return version

        # --- Intentar con build.gradle -----------------------------------
        gradle_path = root / "build.gradle"
        if gradle_path.exists():
            content = self.safe_read_file(str(gradle_path))
            if content:
                version = self._parse_spring_version_gradle(content)
                if version:
                    return version

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae métodos Java del contenido de un archivo ``.java``.

        Utiliza la misma expresión regular que el parser vanilla de Java,
        con ``name_group=2`` y ``return_type_group=1``.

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
        logger.debug(
            "Extrayendo métodos Java (Spring Boot) de: %s",
            file_path or "<stdin>",
        )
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
    def _parse_spring_version_pom(content: str) -> Optional[str]:
        """Extrae la versión de Spring Boot desde el bloque ``<parent>``
        de un ``pom.xml``.

        Busca un bloque ``<parent>`` que contenga
        ``spring-boot-starter-parent`` y lee su ``<version>``.
        """
        # Extraer bloque <parent>...</parent>
        parent_match = re.search(
            r"<parent>(.*?)</parent>",
            content,
            re.DOTALL,
        )
        if parent_match:
            parent_block = parent_match.group(1)
            if "spring-boot-starter-parent" in parent_block:
                version_match = re.search(
                    r"<version>\s*(.+?)\s*</version>",
                    parent_block,
                )
                if version_match:
                    return version_match.group(1).strip()

        # Alternativa: buscar versión en dependencia directa
        # <artifactId>spring-boot-starter</artifactId>
        # <version>3.2.5</version>
        dep_pattern = re.compile(
            r"<dependency>.*?"
            r"<artifactId>\s*spring-boot-starter\s*</artifactId>.*?"
            r"<version>\s*(.+?)\s*</version>.*?"
            r"</dependency>",
            re.DOTALL,
        )
        dep_match = dep_pattern.search(content)
        if dep_match:
            return dep_match.group(1).strip()

        return None

    @staticmethod
    def _parse_spring_version_gradle(content: str) -> Optional[str]:
        """Extrae la versión de Spring Boot de un ``build.gradle``.

        Busca patrones como:
        - ``id 'org.springframework.boot' version '3.2.5'``
        - ``implementation 'org.springframework.boot:spring-boot-starter:3.2.5'``
        """
        # Plugin de Spring Boot
        match = re.search(
            r"""id\s+['"]org\.springframework\.boot['"]\s+version\s+['"]([^'"]+)['"]""",
            content,
        )
        if match:
            return match.group(1).strip()

        # Dependencia con versión explícita
        match = re.search(
            r"""spring-boot-starter[^:]*:(\d+\.\d+\.\d+[^'"]*)""",
            content,
        )
        if match:
            return match.group(1).strip()

        return None
