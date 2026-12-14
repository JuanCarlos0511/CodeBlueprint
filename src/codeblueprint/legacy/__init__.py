"""
Code Skeletonizer
~~~~~~~~~~~~~~~~~
Herramienta de análisis estático que escanea un proyecto de software,
detecta su lenguaje/framework, mapea su estructura de carpetas y
extrae los nombres de funciones con sus tipos de retorno para generar
un JSON ultra-ligero que sirve como mapa de contexto para LLMs.

Uso::

    python -m codeblueprint.legacy.main --path /ruta/al/proyecto [--output salida.json] [--verbose]
"""

__version__ = "1.0.0"
__author__ = "Code Skeletonizer"
