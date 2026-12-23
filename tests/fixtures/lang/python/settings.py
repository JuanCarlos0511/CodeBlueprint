"""Class attributes and unusual headers. Traps: tuple and chained assignments,
conditional members, line continuations, brackets inside string defaults,
comments inside signatures, and local classes."""

import sys


class Settings:
    host, port = "localhost", 8000
    debug = verbose = False
    names: list[str] = ["a"]
    names[0:0] = ["b"]

    if sys.platform == "win32":
        sep: str = "\\"

        def normalize(self, path):
            return path.replace("/", self.sep)
    else:
        sep = "/"

    class Config: frozen = True

    def url(self, scheme="http", \
            *, path: str = "/") -> str:
        return f"{scheme}://{self.host}{path}"
        # A comment that closes the body is still inside the method.


def make_settings(
    base: type[Settings] = Settings,  # the class to extend
    labels: tuple[str, ...] = ("a, b", "(c  d"),
    /,
    **overrides: object,
) -> Settings:
    class Local(base):
        pass

    return Local()


TIMEOUT: int = 3
