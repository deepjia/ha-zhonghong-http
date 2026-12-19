"""Polling settings, as (default, minimum, maximum)."""

LIMITS = {
    "gap_ms": (200, 100, 1000),
    "active_seconds": (5, 3, 60),
    "fast_seconds": (15, 0, 30),
    "idle_seconds": (15, 5, 300),
    "discovery_minutes": (30, 1, 1440),
}
