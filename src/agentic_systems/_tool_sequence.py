"""Immutable positional/name access; no registry, discovery or new permissions."""
from typing import Protocol, SupportsIndex, TypeVar, overload


class NamedTool(Protocol):
    @property
    def name(self) -> str: ...


T = TypeVar("T", bound=NamedTool)


class ToolSequence(tuple[T, ...]):
    """Tuple-compatible view; slicing and concatenation retain tuple semantics."""

    __slots__ = ()

    @overload
    def __getitem__(self, key: SupportsIndex, /) -> T: ...
    @overload
    def __getitem__(self, key: slice, /) -> tuple[T, ...]: ...
    @overload
    def __getitem__(self, key: str, /) -> T: ...

    def __getitem__(self, key: SupportsIndex | slice | str, /) -> T | tuple[T, ...]:
        if isinstance(key, str):
            matches = [item for item in self if item.name == key]
            if not matches:
                raise KeyError(key)
            if len(matches) != 1:
                raise ValueError("Ambiguous Tool name")
            return matches[0]
        return super().__getitem__(key)
