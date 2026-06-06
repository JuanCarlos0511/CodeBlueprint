"""
utils/file_system.py
~~~~~~~~~~~~~~~~~~~~
Utilidades para recorrido recursivo del sistema de archivos.

Provee:
  - ``build_folder_tree()`` — genera un diccionario jerárquico anidado.
  - ``collect_files()`` — recolecta archivos por extensión.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Set

logger = logging.getLogger(__name__)

# Directorios que se ignoran por defecto durante el recorrido.
DEFAULT_IGNORED_DIRS: Set[str] = {
    "node_modules",
    ".git",
    "__pycache__",
    "target",
    "bin",
    "obj",
    "vendor",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    ".idea",
    ".vscode",
    ".next",
    ".nuxt",
    ".svelte-kit",
    "coverage",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".gradle",
    ".mvn",
}


def build_folder_tree(
    root_path: str,
    ignored_dirs: Set[str] | None = None,
) -> Dict[str, Any]:
    """Genera un árbol jerárquico (dict anidado) del proyecto.

    Parameters
    ----------
    root_path:
        Ruta absoluta al directorio raíz del proyecto.
    ignored_dirs:
        Conjunto de nombres de directorio a excluir.
        Si es ``None``, usa ``DEFAULT_IGNORED_DIRS``.

    Returns
    -------
    Dict[str, Any]
        Diccionario anidado donde las claves son nombres de
        archivo/directorio.  Los subdirectorios son dicts internos;
        los archivos son ``None``.

    Ejemplo de salida::

        {
            "src": {
                "main.py": None,
                "utils": {
                    "helper.py": None
                }
            },
            "README.md": None
        }
    """
    if ignored_dirs is None:
        ignored_dirs = DEFAULT_IGNORED_DIRS

    root = Path(root_path)
    if not root.is_dir():
        logger.error("'%s' no es un directorio válido.", root_path)
        return {}

    return _walk_dir(root, ignored_dirs)


def _walk_dir(directory: Path, ignored: Set[str]) -> Dict[str, Any]:
    """Recorre recursivamente *directory* construyendo el árbol."""
    tree: Dict[str, Any] = {}

    try:
        entries = sorted(directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except PermissionError as exc:
        logger.warning("Permiso denegado al leer '%s': %s", directory, exc)
        return tree

    for entry in entries:
        if entry.name.startswith(".") and entry.name not in (".gitignore",):
            # Ignorar dotfiles/dotdirs excepto .gitignore
            if entry.is_dir() and entry.name in ignored:
                continue
            elif entry.is_dir():
                continue

        if entry.is_dir():
            if entry.name in ignored:
                continue
            tree[entry.name] = _walk_dir(entry, ignored)
        else:
            tree[entry.name] = None

    return tree


def collect_files(
    root_path: str,
    extensions: List[str],
    ignored_dirs: Set[str] | None = None,
) -> List[Path]:
    """Recolecta todos los archivos con las extensiones indicadas.

    Parameters
    ----------
    root_path:
        Ruta absoluta al directorio raíz del proyecto.
    extensions:
        Lista de extensiones a incluir (e.g. ``[".py", ".pyi"]``).
    ignored_dirs:
        Directorios a excluir. Usa ``DEFAULT_IGNORED_DIRS`` por defecto.

    Returns
    -------
    List[Path]
        Lista ordenada de rutas absolutas a archivos encontrados.
    """
    if ignored_dirs is None:
        ignored_dirs = DEFAULT_IGNORED_DIRS

    root = Path(root_path)
    if not root.is_dir():
        logger.error("'%s' no es un directorio válido.", root_path)
        return []

    ext_set = {ext.lower() for ext in extensions}
    results: List[Path] = []

    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in ext_set:
            # Verificar que ningún ancestro esté en la lista de ignorados
            if not _is_inside_ignored(path, root, ignored_dirs):
                results.append(path)

    results.sort(key=lambda p: str(p).lower())
    return results


def _is_inside_ignored(path: Path, root: Path, ignored: Set[str]) -> bool:
    """Verifica si algún directorio ancestro de *path* está en *ignored*."""
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False

    for part in relative.parts[:-1]:  # excluir el nombre del archivo
        if part in ignored:
            return True
    return False
