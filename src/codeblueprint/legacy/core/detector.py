"""
core/detector.py
~~~~~~~~~~~~~~~~
Orquestador de detección de entorno (Chain of Responsibility).

Flujo:
  1. Obtiene todos los parsers registrados, ordenados por prioridad
     (frameworks específicos primero, vanilla después).
  2. Itera sobre cada parser y llama a ``matches_project()``.
  3. Al primer match, extrae la versión y devuelve el resultado.
  4. Si ningún parser coincide, devuelve un entorno "unknown".
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Tuple

from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import DetectedEnvironment
from codeblueprint.legacy.core.registry import get_all_parsers

logger = logging.getLogger(__name__)


class EnvironmentDetector:
    """Detecta el lenguaje, framework y versión de un proyecto."""

    def __init__(self) -> None:
        self._parsers = get_all_parsers()
        logger.debug(
            "Detector inicializado con %d parsers: %s",
            len(self._parsers),
            [repr(p) for p in self._parsers],
        )

    def detect(self, project_path: str) -> Tuple[DetectedEnvironment, Optional[BaseParser]]:
        """Ejecuta la cadena de detección sobre *project_path*.

        Parameters
        ----------
        project_path:
            Ruta absoluta al directorio raíz del proyecto.

        Returns
        -------
        Tuple[DetectedEnvironment, Optional[BaseParser]]
            Tupla con el entorno detectado y el parser correspondiente
            (o ``None`` si no se encontró coincidencia).
        """
        root = Path(project_path)
        if not root.is_dir():
            logger.error("La ruta '%s' no es un directorio válido.", project_path)
            return DetectedEnvironment(), None

        logger.info("Escaneando proyecto en: %s", project_path)

        # -------------------------------------------------------------- #
        #  Cadena de responsabilidad: evaluar cada parser por prioridad   #
        # -------------------------------------------------------------- #
        for parser in self._parsers:
            try:
                if parser.matches_project(project_path):
                    logger.info(
                        "✔ Match encontrado: %s (%s / %s) [prio=%d]",
                        parser.__class__.__name__,
                        parser.language,
                        parser.framework,
                        parser.priority,
                    )

                    # Extraer versión
                    version = "unknown"
                    try:
                        version = parser.detect_version(project_path)
                    except Exception as exc:
                        logger.warning(
                            "Error al detectar versión con %s: %s",
                            parser.__class__.__name__,
                            exc,
                        )

                    env = DetectedEnvironment(
                        language=parser.language,
                        framework=parser.framework,
                        version=version,
                    )
                    return env, parser

            except Exception as exc:
                logger.warning(
                    "Error al evaluar parser %s: %s",
                    parser.__class__.__name__,
                    exc,
                )
                continue

        logger.warning("No se detectó ningún entorno conocido en '%s'.", project_path)
        return DetectedEnvironment(), None

    def list_available_parsers(self) -> None:
        """Imprime todos los parsers registrados (útil para --verbose)."""
        for p in self._parsers:
            print(f"  [{p.priority:3d}] {p.language:15s} / {p.framework:15s}  -> {p.__class__.__name__}")
