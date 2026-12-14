"""CodeBlueprint: compact repository outlines for AI coding agents."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("codeblueprint")
except PackageNotFoundError:  # running from a source tree without installing
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
