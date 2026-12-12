"""Plan a mode change without imposing one room's setpoint on another."""

from dataclasses import dataclass


class ModeConflict(Exception):
    """Command cannot safely determine or change the shared direction."""


def direction(mode):
    if mode in (1, 2, 5):
        return "cool"
    if mode in (8, 9, 10):
        return "heat"
    if mode == 4:
        return "fan"
    return "unknown"


def group(state, key):
    return {k: u for k, u in state.items() if u.outdoor == state[key].outdoor}


@dataclass(frozen=True)
class Step:
    key: str
    changes: dict


def plan(state, key, patch, sync):
    """Only explicit mode requests can change neighboring rooms."""
    unit = state[key]
    single = [Step(key, patch)]
    if not patch.get("on", unit.on) or not ({"mode", "on"} & patch.keys()):
        return single
    mode = patch.get("mode", unit.mode)
    demand = direction(mode)
    if demand == "fan":
        return single
    peers = [
        u for k, u in group(state, key).items() if k != key and u.on and u.mode != 4
    ]
    if not peers:
        return single
    for u in peers:
        if direction(u.mode) == "unknown":
            raise ModeConflict(f"Unknown operating mode on {u.name} ({u.key})")
    if "mode" not in patch:
        if unit.on:
            return single
        # A plain power-on must not reverse a running system.
        running = {direction(u.mode) for u in peers}
        if len(running) != 1:
            raise ModeConflict("Outdoor unit already has conflicting modes")
        if demand not in running:
            return [Step(key, {**patch, "mode": 8 if "heat" in running else 1})]
        return single
    if demand == "unknown":
        raise ModeConflict("Unknown requested mode")
    opposite = [u for u in peers if direction(u.mode) != demand]
    if not opposite:
        return single
    if not sync:
        raise ModeConflict("Conflicting rooms: " + ", ".join(u.name for u in opposite))
    # All but one old-direction unit go to neutral first. Switch that
    # last unit directly, then restore the others in the requested mode.
    target_opposite = unit.on and direction(unit.mode) not in ("fan", demand)
    parked = opposite if target_opposite else opposite[:-1]
    steps = [Step(u.key, {"mode": 4}) for u in parked]

    def change(u):
        return Step(u.key, {"mode": mode, "tempSet": u.tempSet, "fan": u.fan})

    if not target_opposite:
        steps.append(change(opposite[-1]))
    steps.extend(single)
    steps.extend(change(u) for u in parked)
    return steps
