"""Module-level names. Traps: private names, values that are never shown, names that
share a value, targets that are not names, and code that does not run on import."""

import logging
import os
from pathlib import Path

from cachetools import TTLCache

from app.config import Settings, parse_args

__all__ = ["logger", "settings"]

logger = logging.getLogger(__name__)
API_KEY = "not-a-real-key"
TIMEOUT: float = 2.5
region: str
HOST, PORT = "localhost", 8000
debug = verbose = os.getenv("DEBUG")
ROOT = Path(__file__).resolve().parent
COMMANDS = "scan mcp".split()
cache = TTLCache[str, bytes](maxsize=10)
settings = (
    Settings.builder()  # comment
    .with_key(API_KEY)
    .freeze()
)
_private = object()
first, (second, *rest) = COMMANDS

settings.debug = True
os.environ["TZ"] = "UTC"
COMMANDS += ["serve"]

try:
    import orjson

    FAST = True
except ImportError:
    FAST = False

if __name__ == "__main__":
    args = parse_args()

    def main() -> None:
        code = 0
