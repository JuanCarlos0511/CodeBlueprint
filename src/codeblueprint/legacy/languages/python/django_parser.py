"""
languages/python/django_parser.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Parser para proyectos basados en **Django**.

Identifica un proyecto Django verificando que exista ``manage.py`` en la
raíz **y** que dicho archivo contenga la referencia a
``DJANGO_SETTINGS_MODULE``.  Extrae funciones con el mismo patrón regex
que el parser vanilla (``def`` / ``async def`` con tipo de retorno).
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

# ------------------------------------------------------------------ #
#  Patrón regex — idéntico al vanilla Python                          #
# ------------------------------------------------------------------ #

_PYTHON_DEF_PATTERN = (
    r"^\s*(?:async\s+)?def\s+"
    r"([a-zA-Z0-9_]+)"
    r"\s*\(.*?\)\s*"
    r"(?:->\s*([a-zA-Z0-9_\[\], |\"']+))?"
    r"\s*:"
)


@register_parser
class DjangoParser(BaseParser):
    """Parser especializado para proyectos Django."""

    language: str = "Python"
    framework: str = "Django"
    priority: int = 15

    # ------------------------------------------------------------------ #
    #  Métodos abstractos                                                 #
    # ------------------------------------------------------------------ #

    def get_indicators(self) -> List[str]:
        """Indicadores de un proyecto Django.

        ``manage.py`` debe existir como archivo **y** contener una
        referencia a ``django``.
        """
        return ["manage.py", "django"]

    def get_file_extensions(self) -> List[str]:
        """Extensiones de archivo que este parser procesa."""
        return [".py"]

    def detect_version(self, project_path: str) -> str:
        """Detecta la versión de Django desde ``requirements.txt``.

        Busca líneas como ``Django==4.2.7`` o ``django>=4.0``.
        """
        root = Path(project_path)

        # --- requirements.txt ---
        content = self.safe_read_file(str(root / "requirements.txt"))
        if content is not None:
            try:
                match = re.search(
                    r"django\s*[=~!<>]=*\s*([\d]+(?:\.[\d]+)*)",
                    content,
                    re.IGNORECASE,
                )
                if match:
                    return match.group(1).strip()
            except (ValueError, AttributeError) as exc:
                logger.debug("Error parseando requirements.txt: %s", exc)

        # --- pyproject.toml ---
        content = self.safe_read_file(str(root / "pyproject.toml"))
        if content is not None:
            try:
                match = re.search(
                    r'["\']django\s*[=~!<>]=*\s*([\d]+(?:\.[\d]+)*)',
                    content,
                    re.IGNORECASE,
                )
                if match:
                    return match.group(1).strip()
            except (ValueError, AttributeError) as exc:
                logger.debug("Error parseando pyproject.toml: %s", exc)

        return "unknown"

    def extract_functions(
        self, file_content: str, file_path: str = ""
    ) -> List[FunctionModel]:
        """Extrae funciones ``def`` / ``async def`` con tipo de retorno.

        Utiliza el mismo patrón regex que el parser vanilla Python ya
        que Django no introduce sintaxis especial para las definiciones
        de funciones.

        Parameters
        ----------
        file_content:
            Contenido completo del archivo ``.py``.
        file_path:
            Ruta del archivo (para contexto en logs).

        Returns
        -------
        List[FunctionModel]
        """
        return self.apply_regex(
            _PYTHON_DEF_PATTERN,
            file_content,
            return_type_group=2,
            default_return_type="unknown",
        )

    # ------------------------------------------------------------------ #
    #  Override de matches_project                                        #
    # ------------------------------------------------------------------ #

    def matches_project(self, project_path: str) -> bool:
        """Coincide si ``manage.py`` existe y contiene ``DJANGO_SETTINGS_MODULE``.

        Esta verificación más estricta evita falsos positivos con
        proyectos que tengan un ``manage.py`` genérico sin relación
        con Django.
        """
        root = Path(project_path)
        manage_py = root / "manage.py"

        if not manage_py.exists():
            return False

        content = self.safe_read_file(str(manage_py))
        if content is None:
            return False

        return "DJANGO_SETTINGS_MODULE" in content
