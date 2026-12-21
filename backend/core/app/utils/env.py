"""Helpers for reading typed configuration from environment variables."""

import os

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off", ""})


def env_bool(name: str, default: bool = False) -> bool:
    """Read a boolean flag from the environment.

    ``os.getenv`` returns strings, so ``bool(os.getenv("FLAG"))`` is ``True``
    for ``"False"``. Use this instead for any on/off setting.

    Accepts ``1/0``, ``true/false``, ``yes/no`` and ``on/off`` (case-insensitive).
    Returns ``default`` when the variable is unset.

    Raises:
        ValueError: if the variable is set to anything else.
    """
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ValueError(f"Environment variable {name}={raw!r} is not a boolean")
