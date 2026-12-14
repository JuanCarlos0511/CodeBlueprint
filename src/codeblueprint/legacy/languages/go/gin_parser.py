"""
languages/go/gin_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos Go con el framework Gin (gin-gonic/gin).

Detecta la dependencia ``gin-gonic/gin`` dentro de ``go.mod`` y
reutiliza la misma lógica de extracción de funciones del parser
vanilla de Go, ya que la sintaxis del lenguaje no cambia con el
framework.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser
from codeblueprint.legacy.languages.go.vanilla_parser import GoVanillaParser

logger = logging.getLogger(__name__)


@register_parser
class GinParser(BaseParser):
    """Parser para proyectos Go con el framework Gin.

    Tiene prioridad superior al parser vanilla de Go para que,
    cuando se detecte Gin, se use este parser en su lugar.
    """

    language: str = "Go"
    framework: str = "Gin"
    priority: int = 10

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicadores del framework Gin.

        ``go.mod`` se verifica como archivo directo y ``gin-gonic/gin``
        se busca como contenido dentro de archivos de configuración
        por ``_indicator_in_config_files``.
        """
        return ["go.mod", "gin-gonic/gin"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".go"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Gin desde ``go.mod``.

        Busca la línea de ``require`` que contenga ``gin-gonic/gin``
        y extrae la versión asociada.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Versión de Gin (p. ej. ``"v1.9.1"``) o ``"unknown"``.
        """
        go_mod_path = Path(project_path) / "go.mod"
        if not go_mod_path.exists():
            return "unknown"

        content = self.safe_read_file(str(go_mod_path))
        if not content:
            return "unknown"

        # Buscar en bloque require o línea require individual
        # Ejemplos:
        #   require github.com/gin-gonic/gin v1.9.1
        #   github.com/gin-gonic/gin v1.9.1
        match = re.search(
            r"github\.com/gin-gonic/gin\s+(v[\d.]+(?:-[a-zA-Z0-9.]+)?)",
            content,
        )
        if match:
            return match.group(1).strip()

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones Go del contenido de un archivo ``.go``.

        Reutiliza la lógica del parser vanilla de Go ya que la
        sintaxis de funciones es idéntica independientemente del
        framework utilizado.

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
        logger.debug(
            "Extrayendo funciones Go (Gin) de: %s",
            file_path or "<stdin>",
        )
        # Reutilizar la lógica de extracción del parser vanilla
        return GoVanillaParser._extract_go_functions(file_content)
