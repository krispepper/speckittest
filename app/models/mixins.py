"""Behavior shared by models."""

from __future__ import annotations

from datetime import datetime, timezone


class CreatedAtUtcMixin:
    """For models with a ``created_at`` column."""

    created_at: datetime

    @property
    def created_at_utc(self) -> datetime:
        """``created_at`` in UTC. SQLite returns it without a time zone, already in UTC."""
        if self.created_at.tzinfo is None:
            return self.created_at.replace(tzinfo=timezone.utc)
        return self.created_at.astimezone(timezone.utc)
