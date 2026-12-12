"""Export timing and counters only. Do not collect URLs or indoor unit data."""


async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    g = c.gateway
    return {
        "options": c.options,
        "unit_count": len(c.data),
        "pages": g.pages,
        "requests": g.requests,
        "failed_requests": g.failures,
        "consecutive_poll_failures": c.consecutive_failures,
        "latency_ms": g.latency_ms,
        "last_success": g.last_success.isoformat() if g.last_success else None,
        "poll_seconds": c.update_interval.total_seconds(),
    }
