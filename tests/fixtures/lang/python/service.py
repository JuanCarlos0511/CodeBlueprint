"""User service fixture.

Traps for the v1 regex engine. A docstring can contain code that looks like a
definition:

    def not_a_function(x):
        return x

Also: blank lines before definitions, nested classes, local functions,
overloads, multi-line signatures and definitions inside try/except.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum
from typing import Generic, Protocol, TypeVar, overload

T = TypeVar("T")


class Role(Enum):
    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class User:
    id: int
    email: str
    roles: tuple[Role, ...] = field(default_factory=tuple)

    @property
    def is_admin(self) -> bool:
        return Role.ADMIN in self.roles

    class Meta:
        table = "users"

        def describe(cls) -> str:
            return f"table {cls.table}"


class Repository(Protocol[T]):
    def get(self, key: int) -> T | None: ...

    def add(self, item: T) -> None: ...


class UserService(Generic[T]):
    def __init__(self, repo: Repository[User], *, cache_size: int = 128) -> None:
        self._repo = repo
        self._cache_size = cache_size

    async def get_user(
        self,
        user_id: int,
        default: User | None = None,
    ) -> User | None:
        user = self._repo.get(user_id)
        if user is None and (default is not None):
            return default
        return user

    @staticmethod
    def normalize_email(email: str) -> str:
        return email.strip().lower()

    def iter_users(self, ids: list[int]) -> Iterator[User]:
        def _fetch(i: int) -> User | None:
            return self._repo.get(i)

        for i in ids:
            user = _fetch(i)
            if user:
                yield user


@overload
def parse_id(value: str) -> int: ...
@overload
def parse_id(value: int) -> int: ...
def parse_id(value: str | int) -> int:
    return int(value)


def retry(times: int = 3) -> Callable[[Callable[..., T]], Callable[..., T]]:
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            return func(*args, **kwargs)

        return wrapper

    return decorator


def build_query(table: str, filters: dict[str, object] = {"active": True}, limit: int = (10)) -> str:
    return f"SELECT * FROM {table} LIMIT {limit}"


handler = lambda event: event  # noqa: E731

try:
    import orjson

    def dumps(obj: object) -> str:
        return orjson.dumps(obj).decode()

except ImportError:
    import json

    def dumps(obj: object) -> str:
        return json.dumps(obj)
