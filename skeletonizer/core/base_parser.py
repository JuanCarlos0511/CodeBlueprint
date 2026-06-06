"""
core/base_parser.py
~~~~~~~~~~~~~~~~~~~
Interfaz abstracta (Strategy Pattern) que todos los parsers de
lenguaje/framework deben implementar.

Un parser concreto es una *estrategia* de extracción que sabe:
  1. Qué archivos indicadores lo identifican.
  2. Qué extensiones de archivo debe procesar.
  3. Cómo detectar la versión del lenguaje/framework.
  4. Cómo extraer funciones de un archivo fuente.
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from skeletonizer.core.models import FunctionModel

logger = logging.getLogger(__name__)


class BaseParser(ABC):
    """Contrato base para los parsers de cada lenguaje / framework."""

    # ------------------------------------------------------------------ #
    #  Metadata — cada subclase DEBE sobrescribir estos atributos         #
    # ------------------------------------------------------------------ #

    language: str = "unknown"
    framework: str = "vanilla"
    # Mayor prioridad = se evalúa primero (frameworks > vanilla)
    priority: int = 0

    # ------------------------------------------------------------------ #
    #  Métodos abstractos                                                 #
    # ------------------------------------------------------------------ #

    @abstractmethod
    def get_indicators(self) -> List[str]:
        """Devuelve la lista de archivos / patrones indicadores.

        Ejemplos: ``["package.json"]``, ``["nest-cli.json", "@nestjs/core"]``.
        """

    @abstractmethod
    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser sabe procesar.

        Ejemplos: ``[".py"]``, ``[".ts"]``, ``[".rs"]``.
        """

    @abstractmethod
    def detect_version(self, project_path: str) -> str:
        """Lee archivos de configuración para extraer la versión del entorno.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto escaneado.

        Returns
        -------
        str
            Versión detectada, o ``"unknown"`` si no se puede determinar.
        """

    @abstractmethod
    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae nombres de funciones, tipos de retorno y líneas.

        Parameters
        ----------
        file_content:
            Contenido completo del archivo fuente como texto.
        file_path:
            Ruta del archivo (para logging / contexto).

        Returns
        -------
        List[FunctionModel]
            Lista de funciones encontradas.
        """

    # ------------------------------------------------------------------ #
    #  Métodos concretos de conveniencia                                  #
    # ------------------------------------------------------------------ #

    def matches_project(self, project_path: str) -> bool:
        """Verifica si el proyecto en *project_path* coincide con este parser.

        Busca los archivos indicadores en la raíz del proyecto y,
        opcionalmente, dentro de archivos de configuración (para indicadores
        basados en contenido como ``"express"`` dentro de ``package.json``).
        """
        root = Path(project_path)
        indicators = self.get_indicators()

        for indicator in indicators:
            # Indicador de archivo directo (e.g. "nest-cli.json")
            if (root / indicator).exists():
                return True

            # Indicador basado en contenido — buscar el texto dentro de
            # archivos de configuración conocidos.
            if not indicator.endswith((".json", ".toml", ".xml", ".txt",
                                       ".cfg", ".py", ".mod", ".gradle",
                                       ".csproj")):
                if self._indicator_in_config_files(root, indicator):
                    return True

        return False

    def safe_read_file(self, file_path: str) -> Optional[str]:
        """Lee un archivo manejando errores de encoding y permisos."""
        try:
            path = Path(file_path)
            return path.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            logger.debug("Archivo no encontrado (esperado): %s", file_path)
            return None
        except (OSError, PermissionError) as exc:
            logger.warning("No se pudo leer %s: %s", file_path, exc)
            return None

    # ------------------------------------------------------------------ #
    #  Helpers de extracción basados en regex                             #
    # ------------------------------------------------------------------ #

    def apply_regex(
        self,
        pattern: str,
        content: str,
        *,
        name_group: int = 1,
        return_type_group: Optional[int] = None,
        default_return_type: str = "unknown",
    ) -> List[FunctionModel]:
        """Aplica una expresión regular compilada sobre el contenido.

        Parameters
        ----------
        pattern:
            Patrón regex con al menos un grupo de captura (nombre de función).
        content:
            Texto fuente completo.
        name_group:
            Índice del grupo de captura para el nombre de la función.
        return_type_group:
            Índice del grupo de captura para el tipo de retorno (opcional).
        default_return_type:
            Valor por defecto cuando el tipo de retorno no se captura.

        Returns
        -------
        List[FunctionModel]
        """
        results: List[FunctionModel] = []
        try:
            compiled = re.compile(pattern, re.MULTILINE | re.DOTALL)
        except re.error as exc:
            logger.error("Regex inválida '%s': %s", pattern, exc)
            return results

        lines = content.split("\n")
        # Pre-compute cumulative char offsets for each line
        line_offsets: List[int] = []
        offset = 0
        for line in lines:
            line_offsets.append(offset)
            offset += len(line) + 1  # +1 for '\n'

        for match in compiled.finditer(content):
            func_name = match.group(name_group)
            if not func_name:
                continue

            # Determine return type
            ret_type = default_return_type
            if return_type_group is not None:
                try:
                    captured = match.group(return_type_group)
                    if captured and captured.strip():
                        ret_type = captured.strip()
                except IndexError:
                    pass

            # Determine line number (1-indexed)
            match_start = match.start()
            line_number = 1
            for i, lo in enumerate(line_offsets):
                if lo > match_start:
                    line_number = i  # previous line (1-indexed since i starts at 0+1 effect)
                    break
            else:
                line_number = len(lines)

            results.append(
                FunctionModel(name=func_name, return_type=ret_type, line=line_number)
            )

        return results

    # ------------------------------------------------------------------ #
    #  Internos                                                           #
    # ------------------------------------------------------------------ #

    def _indicator_in_config_files(self, root: Path, indicator: str) -> bool:
        """Busca *indicator* como substring dentro de archivos de configuración."""
        config_files = [
            "package.json",
            "requirements.txt",
            "pyproject.toml",
            "Cargo.toml",
            "pom.xml",
            "build.gradle",
            "go.mod",
        ]
        for cf in config_files:
            cfg_path = root / cf
            if cfg_path.exists():
                try:
                    text = cfg_path.read_text(encoding="utf-8", errors="replace")
                    if indicator in text:
                        return True
                except (OSError, PermissionError):
                    continue
        return False

    def __repr__(self) -> str:
        return (
            f"<{self.__class__.__name__} "
            f"lang={self.language} fw={self.framework} prio={self.priority}>"
        )
