"""
utils/regex_loader.py
~~~~~~~~~~~~~~~~~~~~~
Carga y parsea el archivo ``syntax_rules.txt`` en un diccionario
estructurado que los parsers pueden consultar por clave
``"language:framework"``.

Formato del archivo de reglas::

    [javascript:vanilla]
    INDICATORS: package.json
    FUNCTION_REGEX: (?:async\\s+)?function\\s+([a-zA-Z0-9_]+)\\s*\\(
    RETURN_TYPE: unknown

Resultado::

    {
        "javascript:vanilla": {
            "INDICATORS": "package.json",
            "FUNCTION_REGEX": "(?:async\\s+)?function...",
            "RETURN_TYPE": "unknown"
        }
    }
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Tipo del diccionario de reglas cargado.
SyntaxRulesMap = Dict[str, Dict[str, str]]

# Regex para parsear las secciones y los key-value del archivo.
_SECTION_RE = re.compile(r"^\[([^\]]+)\]\s*$")
_KV_RE = re.compile(r"^([A-Z_]+)\s*:\s*(.+)$")


def load_syntax_rules(rules_path: str | Path) -> SyntaxRulesMap:
    """Carga las reglas de sintaxis desde un archivo de texto.

    Parameters
    ----------
    rules_path:
        Ruta al archivo ``syntax_rules.txt``.

    Returns
    -------
    SyntaxRulesMap
        Diccionario ``{ "lang:framework": { "KEY": "value", ... } }``.
    """
    path = Path(rules_path)
    if not path.is_file():
        logger.warning("Archivo de reglas no encontrado: %s", rules_path)
        return {}

    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except (OSError, PermissionError) as exc:
        logger.error("No se pudo leer '%s': %s", rules_path, exc)
        return {}

    rules: SyntaxRulesMap = {}
    current_section: Optional[str] = None

    for raw_line in content.splitlines():
        line = raw_line.strip()

        # Saltar líneas vacías y comentarios
        if not line or line.startswith("#"):
            continue

        # Detectar inicio de sección
        section_match = _SECTION_RE.match(line)
        if section_match:
            current_section = section_match.group(1).strip().lower()
            if current_section not in rules:
                rules[current_section] = {}
            continue

        # Parsear key: value dentro de la sección actual
        if current_section is not None:
            kv_match = _KV_RE.match(line)
            if kv_match:
                key = kv_match.group(1).strip()
                value = kv_match.group(2).strip()
                rules[current_section][key] = value
            else:
                logger.debug(
                    "Línea ignorada en sección '%s': %s",
                    current_section,
                    line,
                )

    logger.info(
        "Reglas de sintaxis cargadas: %d secciones desde '%s'",
        len(rules),
        rules_path,
    )
    return rules


def get_rule(
    rules: SyntaxRulesMap, section: str, key: str, default: str = ""
) -> str:
    """Obtiene un valor específico del mapa de reglas.

    Parameters
    ----------
    rules:
        Mapa de reglas cargado.
    section:
        Clave de sección (e.g. ``"python:vanilla"``).
    key:
        Nombre del campo (e.g. ``"FUNCTION_REGEX"``).
    default:
        Valor por defecto si no se encuentra.

    Returns
    -------
    str
    """
    return rules.get(section.lower(), {}).get(key, default)
