"""
languages — Paquete raíz de parsers por lenguaje.

Al importar este paquete se activa la auto-registración de todos los
parsers concretos via el decorador ``@register_parser``.
"""

# Importar cada sub-paquete para activar la auto-registración de parsers.
# El orden no importa porque la prioridad se define en cada clase.
import skeletonizer.languages.javascript  # noqa: F401
import skeletonizer.languages.python  # noqa: F401
import skeletonizer.languages.rust  # noqa: F401
import skeletonizer.languages.java  # noqa: F401
import skeletonizer.languages.go  # noqa: F401
import skeletonizer.languages.csharp  # noqa: F401
