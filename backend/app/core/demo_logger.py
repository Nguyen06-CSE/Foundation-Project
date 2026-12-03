"""Small, opt-in console logger for recording product demos."""

from __future__ import annotations

import logging
import os


_enabled = os.getenv("DEMO_MODE", "false").lower() in {"1", "true", "yes", "on"}
_logger = logging.getLogger("foundation.demo")

if not _logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
    _logger.propagate = False

_logger.setLevel(logging.INFO if _enabled else logging.CRITICAL)


def demo_info(message: str) -> None:
    """Print a concise demo message only when DEMO_MODE is enabled."""
    _logger.info(message)


def demo_warning(message: str) -> None:
    """Print a concise demo warning only when DEMO_MODE is enabled."""
    _logger.warning(message)
