"""
utils — Utilidades del Skeletonizer.
"""

from codeblueprint.legacy.utils.file_system import build_folder_tree, collect_files
from codeblueprint.legacy.utils.regex_loader import get_rule, load_syntax_rules

__all__ = [
    "build_folder_tree",
    "collect_files",
    "load_syntax_rules",
    "get_rule",
]
