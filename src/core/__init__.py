"""Core package initialization.

Avoid importing the database manager here so importing model modules does not
eagerly initialize database connections as a package side effect.
"""
from src.core.config import settings

__all__ = ["settings"]
