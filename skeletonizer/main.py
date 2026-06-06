"""
main.py
~~~~~~~
Punto de entrada CLI para Code Skeletonizer.

Uso::

    # Escanear un proyecto y generar el esqueleto JSON
    python -m skeletonizer.main --path ./mi_proyecto

    # Especificar archivo de salida personalizado
    python -m skeletonizer.main --path ./mi_proyecto --output mi_esqueleto.json

    # Modo verbose para depuración
    python -m skeletonizer.main --path ./mi_proyecto --verbose

Flujo de ejecución:
  1. Parsear argumentos CLI.
  2. Cargar reglas de sintaxis desde ``syntax_rules.txt``.
  3. Importar todos los parsers registrados (auto-registro via decorador).
  4. Ejecutar ``EnvironmentDetector`` para identificar lenguaje/framework/versión.
  5. Construir el árbol de carpetas con ``build_folder_tree()``.
  6. Recolectar archivos relevantes y extraer funciones.
  7. Ensamblar ``ProjectSkeleton`` y exportar como JSON.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import List

# ------------------------------------------------------------------ #
#  Imports internos                                                   #
# ------------------------------------------------------------------ #
from skeletonizer.core.detector import EnvironmentDetector
from skeletonizer.core.models import FileNode, FunctionModel, ProjectSkeleton
from skeletonizer.utils.file_system import build_folder_tree, collect_files
from skeletonizer.utils.regex_loader import load_syntax_rules

# Importar TODOS los paquetes de lenguaje para activar @register_parser
import skeletonizer.languages  # noqa: F401

logger = logging.getLogger("skeletonizer")


# ------------------------------------------------------------------ #
#  Configuración de logging                                           #
# ------------------------------------------------------------------ #

def _setup_logging(verbose: bool) -> None:
    """Configura el sistema de logging."""
    level = logging.DEBUG if verbose else logging.INFO
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    root_logger = logging.getLogger("skeletonizer")
    root_logger.setLevel(level)
    root_logger.addHandler(handler)


# ------------------------------------------------------------------ #
#  Lógica principal                                                   #
# ------------------------------------------------------------------ #

def run_skeletonizer(
    project_path: str,
    output_path: str = "project_skeleton.json",
    verbose: bool = False,
) -> ProjectSkeleton:
    """Ejecuta el pipeline completo del Skeletonizer.

    Parameters
    ----------
    project_path:
        Ruta absoluta al directorio raíz del proyecto a escanear.
    output_path:
        Ruta del archivo JSON de salida.
    verbose:
        Si ``True``, activa logging detallado.

    Returns
    -------
    ProjectSkeleton
        El esqueleto del proyecto generado.
    """
    _setup_logging(verbose)

    root = Path(project_path).resolve()
    if not root.is_dir():
        logger.error("❌ La ruta '%s' no es un directorio válido.", project_path)
        sys.exit(1)

    project_name = root.name
    logger.info("=" * 60)
    logger.info("  CODE SKELETONIZER v1.0.0")
    logger.info("  Proyecto: %s", project_name)
    logger.info("=" * 60)

    start_time = time.time()

    # ---------------------------------------------------------- #
    # 1. Cargar reglas de sintaxis                                #
    # ---------------------------------------------------------- #
    rules_path = Path(__file__).parent / "syntax_rules.txt"
    syntax_rules = load_syntax_rules(str(rules_path))
    logger.info("📄 Reglas de sintaxis cargadas: %d perfiles", len(syntax_rules))

    # ---------------------------------------------------------- #
    # 2. Detectar entorno (lenguaje / framework / versión)        #
    # ---------------------------------------------------------- #
    detector = EnvironmentDetector()
    environment, parser = detector.detect(str(root))

    if parser is None:
        logger.warning(
            "⚠️  No se detectó un entorno conocido. Se generará un esqueleto vacío."
        )
        skeleton = ProjectSkeleton(
            project_root=project_name,
            detected_environment=environment,
            folder_structure=build_folder_tree(str(root)),
            skeleton=[],
        )
        _export_json(skeleton, output_path)
        return skeleton

    logger.info(
        "🔍 Entorno detectado: %s / %s (v%s)",
        environment.language,
        environment.framework,
        environment.version,
    )

    # ---------------------------------------------------------- #
    # 3. Construir árbol de carpetas                              #
    # ---------------------------------------------------------- #
    folder_tree = build_folder_tree(str(root))
    logger.info("🌳 Árbol de carpetas construido")

    # ---------------------------------------------------------- #
    # 4. Recolectar y analizar archivos                           #
    # ---------------------------------------------------------- #
    extensions = parser.get_file_extensions()
    source_files = collect_files(str(root), extensions)
    logger.info(
        "📁 Archivos encontrados: %d (extensiones: %s)",
        len(source_files),
        ", ".join(extensions),
    )

    file_nodes: List[FileNode] = []
    total_functions = 0

    for file_path in source_files:
        content = parser.safe_read_file(str(file_path))
        if content is None:
            continue

        try:
            functions = parser.extract_functions(content, str(file_path))
        except Exception as exc:
            logger.warning(
                "⚠️  Error al analizar '%s': %s", file_path.name, exc
            )
            functions = []

        if functions:
            relative_path = str(file_path.relative_to(root)).replace("\\", "/")
            node = FileNode(
                file_name=file_path.name,
                path=relative_path,
                functions=functions,
            )
            file_nodes.append(node)
            total_functions += len(functions)

    logger.info(
        "⚡ Funciones extraídas: %d en %d archivos",
        total_functions,
        len(file_nodes),
    )

    # ---------------------------------------------------------- #
    # 5. Ensamblar el esqueleto final                             #
    # ---------------------------------------------------------- #
    skeleton = ProjectSkeleton(
        project_root=project_name,
        detected_environment=environment,
        folder_structure=folder_tree,
        skeleton=file_nodes,
    )

    # ---------------------------------------------------------- #
    # 6. Exportar JSON                                            #
    # ---------------------------------------------------------- #
    _export_json(skeleton, output_path)

    elapsed = time.time() - start_time
    logger.info("✅ Completado en %.2f segundos", elapsed)
    logger.info("📦 Salida: %s", output_path)

    return skeleton


def _export_json(skeleton: ProjectSkeleton, output_path: str) -> None:
    """Serializa y escribe el esqueleto como JSON."""
    try:
        data = skeleton.to_dict()
        output = Path(output_path)
        output.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except (OSError, PermissionError) as exc:
        logger.error("❌ No se pudo escribir el archivo de salida: %s", exc)
        sys.exit(1)


# ------------------------------------------------------------------ #
#  CLI Entry Point                                                    #
# ------------------------------------------------------------------ #

def main() -> None:
    """Punto de entrada para la interfaz de línea de comandos."""
    parser = argparse.ArgumentParser(
        prog="skeletonizer",
        description=(
            "Code Skeletonizer — Genera un mapa JSON ultra-ligero de la "
            "estructura y funciones de un proyecto de software."
        ),
        epilog="Ejemplo: python -m skeletonizer.main --path ./mi_proyecto --verbose",
    )
    parser.add_argument(
        "--path",
        default=None,
        help="Ruta al directorio raíz del proyecto a escanear.",
    )
    parser.add_argument(
        "--output",
        default="project_skeleton.json",
        help="Ruta del archivo JSON de salida (default: project_skeleton.json).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Activa el modo de logging detallado.",
    )
    parser.add_argument(
        "--list-parsers",
        action="store_true",
        dest="list_parsers",
        help="Muestra todos los parsers registrados y sale.",
    )

    args = parser.parse_args()

    if args.list_parsers:
        _setup_logging(verbose=False)
        print("\n[*] Parsers registrados:\n")
        detector = EnvironmentDetector()
        detector.list_available_parsers()
        print()
        return

    if args.path is None:
        parser.error("Se requiere --path para escanear un proyecto.")

    run_skeletonizer(
        project_path=args.path,
        output_path=args.output,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
