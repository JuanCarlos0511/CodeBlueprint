"""
languages — Paquete raíz de parsers por lenguaje.

Al importar este paquete se activa la auto-registración de todos los
parsers concretos via el decorador ``@register_parser``.
"""

# Importar cada sub-paquete para activar la auto-registración de parsers.
# El orden no importa porque la prioridad se define en cada clase.
import codeblueprint.legacy.languages.csharp  # noqa: F401
import codeblueprint.legacy.languages.go  # noqa: F401
import codeblueprint.legacy.languages.java  # noqa: F401
import codeblueprint.legacy.languages.javascript  # noqa: F401
import codeblueprint.legacy.languages.python  # noqa: F401
import codeblueprint.legacy.languages.rust  # noqa: F401
