"""
languages/csharp/vanilla_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos C# estándar (.NET).

Detecta proyectos C# mediante la presencia de archivos ``.csproj``
en la raíz del proyecto y extrae métodos de archivos ``.cs`` usando
expresiones regulares.

La detección de proyecto sobrescribe ``matches_project`` para usar
glob en lugar de verificación directa de archivo, ya que el nombre
del ``.csproj`` varía por proyecto.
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

# Patrón regex para métodos C#:
#   [modificador] [static] [async] [virtual] [override] TipoRetorno NombreMetodo(
# Grupo 1 = tipo de retorno, Grupo 2 = nombre del método.
CSHARP_METHOD_PATTERN: str = (
    r"(?:(?:public|private|protected|internal)\s+)?"
    r"(?:static\s+)?"
    r"(?:async\s+)?"
    r"(?:virtual\s+)?"
    r"(?:override\s+)?"
    r"([a-zA-Z0-9_<>\[\]?]+)\s+"
    r"([a-zA-Z0-9_]+)\s*\("
)


@register_parser
class CSharpVanillaParser(BaseParser):
    """Parser para proyectos C# / .NET estándar."""

    language: str = "C#"
    framework: str = "vanilla"
    priority: int = 1

    # ------------------------------------------------------------------ #
    #  Métodos abstractos implementados                                   #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicador genérico de proyecto C#.

        Se usa ``.csproj`` como indicador, pero ``matches_project``
        está sobrescrito para usar glob y encontrar cualquier archivo
        con extensión ``.csproj``.
        """
        return [".csproj"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".cs"]

    def matches_project(self, project_path: str) -> bool:
        """Verifica si el proyecto contiene al menos un archivo ``.csproj``.

        Sobrescribe el método base para usar glob/pathlib en lugar de
        buscar un archivo con nombre exacto ``.csproj``, ya que los
        archivos de proyecto C# tienen nombres variables como
        ``MiApp.csproj``.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        bool
            ``True`` si se encontró al menos un ``.csproj`` en la raíz.
        """
        root = Path(project_path)
        csproj_files = list(root.glob("*.csproj"))
        if csproj_files:
            logger.debug(
                "Encontrado(s) %d archivo(s) .csproj en %s",
                len(csproj_files),
                project_path,
            )
            return True
        return False

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión del target framework de .NET.

        Lee el primer archivo ``.csproj`` encontrado y busca la
        etiqueta ``<TargetFramework>`` para extraer la versión
        (p. ej. ``net8.0``, ``net6.0``, ``netstandard2.1``).

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        str
            Target framework (p. ej. ``"net8.0"``) o ``"unknown"``.
        """
        root = Path(project_path)
        csproj_files = list(root.glob("*.csproj"))

        if not csproj_files:
            # Buscar recursivamente si no hay en la raíz
            csproj_files = list(root.rglob("*.csproj"))

        if not csproj_files:
            return "unknown"

        # Leer el primer .csproj encontrado
        content = self.safe_read_file(str(csproj_files[0]))
        if not content:
            return "unknown"

        # <TargetFramework>net8.0</TargetFramework>
        match = re.search(
            r"<TargetFramework>\s*(.+?)\s*</TargetFramework>",
            content,
        )
        if match:
            return match.group(1).strip()

        # <TargetFrameworks>net6.0;net7.0;net8.0</TargetFrameworks>
        match = re.search(
            r"<TargetFrameworks>\s*(.+?)\s*</TargetFrameworks>",
            content,
        )
        if match:
            # Devolver la primera versión del multi-target
            frameworks = match.group(1).strip()
            first = frameworks.split(";")[0].strip()
            if first:
                return first

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae métodos C# del contenido de un archivo ``.cs``.

        Utiliza ``apply_regex`` con ``name_group=2`` y
        ``return_type_group=1`` porque en C# el tipo de retorno
        precede al nombre del método (como en Java).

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
        logger.debug("Extrayendo métodos C# de: %s", file_path or "<stdin>")
        return self.apply_regex(
            CSHARP_METHOD_PATTERN,
            file_content,
            name_group=2,
            return_type_group=1,
            default_return_type="void",
        )
