"""
core/registry.py
~~~~~~~~~~~~~~~~
Registro global de parsers (Factory Pattern).

Los parsers se auto-registran al ser importados mediante el decorador
``@register_parser``.  El registro los ordena por prioridad descendente
para que los frameworks (más específicos) se evalúen antes que los
parsers vanilla.

Ejemplo de uso en un parser concreto::

    from codeblueprint.legacy.core.registry import register_parser

    @register_parser
    class NestJSParser(BaseParser):
        language = "TypeScript"
        framework = "NestJS"
        priority = 20
        ...
"""

from __future__ import annotations

import logging
from typing import Dict, List, Type

from codeblueprint.legacy.core.base_parser import BaseParser

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  Almacén global                                                     #
# ------------------------------------------------------------------ #

_registry: Dict[str, Type[BaseParser]] = {}


def register_parser(cls: Type[BaseParser]) -> Type[BaseParser]:
    """Decorador de clase que registra un parser en el registro global.

    Parameters
    ----------
    cls:
        Subclase concreta de ``BaseParser``.

    Returns
    -------
    Type[BaseParser]
        La misma clase, sin modificaciones.
    """
    key = f"{cls.language}:{cls.framework}".lower()
    if key in _registry:
        logger.warning(
            "Parser duplicado para clave '%s': %s reemplaza a %s",
            key,
            cls.__name__,
            _registry[key].__name__,
        )
    _registry[key] = cls
    logger.debug("Parser registrado: %s -> %s", key, cls.__name__)
    return cls


# ------------------------------------------------------------------ #
#  Consultas del registro                                             #
# ------------------------------------------------------------------ #


def get_all_parsers() -> List[BaseParser]:
    """Devuelve instancias de todos los parsers registrados,
    ordenados por prioridad descendente (frameworks primero)."""
    parsers = [cls() for cls in _registry.values()]
    parsers.sort(key=lambda p: p.priority, reverse=True)
    return parsers


def get_parser_by_key(language: str, framework: str) -> BaseParser | None:
    """Busca un parser por su clave ``language:framework``."""
    key = f"{language}:{framework}".lower()
    cls = _registry.get(key)
    return cls() if cls else None


def get_registered_keys() -> List[str]:
    """Devuelve todas las claves registradas."""
    return list(_registry.keys())


def clear_registry() -> None:
    """Limpia el registro (útil para testing)."""
    _registry.clear()
