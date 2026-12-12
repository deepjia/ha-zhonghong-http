"""Local ZhongHong CGI client. No shell, redirects, proxies or external services."""

import asyncio
import json
import math
from base64 import b64encode
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address
from urllib.parse import urlencode

from .interlock import ModeConflict, group, plan


class GatewayError(Exception):
    """Transport, protocol or command confirmation failure."""


class ExpiredCommand(GatewayError):
    """The write was discarded before transmission."""


class AuthError(GatewayError):
    """Web credentials rejected."""


def validate_host(host):
    ip = IPv4Address(host)
    if (
        not ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_unspecified
    ):
        raise ValueError("Expected a LAN address")
    return str(ip)


@dataclass(frozen=True)
class Unit:
    key: str
    name: str
    idx: int
    on: int
    mode: int
    tempSet: int
    fan: int
    room: float
    alarm: int

    @property
    def outdoor(self):
        return int(self.key.split("_", 1)[0])

    @classmethod
    def parse(cls, row):
        oa, ia, idx, on, mode, target, fan = (
            int(row[k]) for k in ("oa", "ia", "idx", "on", "mode", "tempSet", "fan")
        )
        room = float(row["tempIn"])
        if (
            min(oa, ia, idx, fan, mode) < 0
            or on not in (0, 1)
            or not math.isfinite(room)
        ):
            raise ValueError()
        return cls(
            f"{oa}_{ia}",
            str(row.get("nm") or f"AC {oa}-{ia}"),
            idx,
            on,
            mode,
            target,
            fan,
            room,
            int(row.get("alarm", 0)),
        )


def decode(raw):
    if raw.startswith(b"HTTP/"):
        status = raw.split(b"\r\n", 1)[0].split()[1:2]
        if status in ([b"401"], [b"403"]):
            raise AuthError("Web authentication failed")
        if status != [b"200"]:
            raise GatewayError("Unexpected HTTP status")
        raw = raw.partition(b"\r\n\r\n")[2]
    try:
        obj = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise GatewayError("Invalid CGI response") from exc
    if not isinstance(obj, dict) or str(obj.get("err")) != "0":
        raise GatewayError("Gateway rejected request")
    return obj


class Gateway:
    def __init__(
        self,
        host,
        username,
        password,
        port=80,
        *,
        gap_ms=200,
        discovery_minutes=30,
        sync_modes=True,
    ):
        self.host = validate_host(host)
        self.port = int(port)
        self._auth = b64encode(f"{username}:{password}".encode()).decode()
        self.sync_modes = sync_modes
        self.lock = asyncio.Lock()
        self.gap = gap_ms / 1000
        self.discovery_period = discovery_minutes * 60
        self.pages = None
        self._discovery_at = 0
        self._ready = 0
        self.latency_ms = None
        self.last_success = None
        self.failures = 0
        self.requests = 0

    async def _paced(self, *, deadline=None, **params):
        """Space all requests, including page reads and failed exchanges."""
        clock = asyncio.get_running_loop().time
        if (delay := self._ready - clock()) > 0:
            await asyncio.sleep(delay)
        start = clock()
        if deadline is not None and start >= deadline:
            raise ExpiredCommand("Command expired")
        self.requests += 1
        try:
            result = await self._request(**params)
        except GatewayError:
            self.failures += 1
            raise
        finally:
            self._ready = clock() + self.gap
        self.latency_ms = round((clock() - start) * 1000, 1)
        return result

    async def _request(self, **params):
        path = "/cgi-bin/api.html?" + urlencode(params)
        request = (
            f"GET {path} HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n"
            f"Authorization: Basic {self._auth}\r\nAccept: */*\r\nConnection: close\r\n\r\n"
        )
        try:
            async with asyncio.timeout(4):
                reader, writer = await asyncio.open_connection(self.host, self.port)
                try:
                    writer.write(request.encode("ascii"))
                    await writer.drain()
                    raw = bytearray()
                    while chunk := await reader.read(8192):
                        raw.extend(chunk)
                        if len(raw) > 262144:
                            raise GatewayError("Oversized response")
                        if raw.rstrip().endswith(b"}"):
                            try:
                                return decode(bytes(raw))
                            except GatewayError:
                                if not raw.startswith(
                                    b"HTTP/"
                                ) and not raw.lstrip().startswith(b"{"):
                                    raise
                    return decode(bytes(raw))
                finally:
                    writer.close()
        except OSError as exc:
            raise GatewayError("Gateway unreachable or timed out") from exc

    async def _snapshot(self, *, full=False):
        units = {}
        indices = set()
        now = asyncio.get_running_loop().time()
        discover = full or self.pages is None or now >= self._discovery_at
        limit = 32 if discover else self.pages
        for page in range(limit):
            rows = (await self._paced(f=17, p=page)).get("unit")
            if not isinstance(rows, list):
                raise GatewayError("Missing unit list")
            if not rows:
                if not units:
                    raise GatewayError("No indoor units")
                self.pages = page
                self._discovery_at = now + self.discovery_period
                break
            for row in rows:
                try:
                    u = Unit.parse(row)
                except (ValueError, OverflowError, KeyError, TypeError) as exc:
                    raise GatewayError("Invalid unit data") from exc
                if u.key in units or u.idx in indices:
                    raise GatewayError("Duplicate unit address or index")
                units[u.key] = u
                indices.add(u.idx)
        else:
            if discover:
                raise GatewayError("Missing end of unit list")
        self.last_success = datetime.now(UTC)
        return units

    async def read(self):
        async with self.lock:
            return await self._snapshot()

    @staticmethod
    def _fields(u, patch):
        fields = {k: getattr(u, k) for k in ("on", "mode", "tempSet", "fan")}
        if not patch.keys() <= fields.keys() or not all(
            type(v) is int for v in patch.values()
        ):
            raise GatewayError("Invalid command")
        fields.update(patch)
        if (
            fields["on"] not in (0, 1)
            or not 16 <= fields["tempSet"] <= 32
            or fields["mode"] not in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10)
            or fields["fan"] not in (0, 1, 2, 4, 6)
        ):
            raise GatewayError("Unsupported unit settings")

        return fields

    async def apply(self, key, patch, deadline):
        async with self.lock:
            # A new page of rooms may have appeared since discovery.
            full = bool(patch.get("on") or "mode" in patch)
            state = await self._snapshot(full=full)
            if key not in state:
                raise GatewayError("Unit not found")
            self._fields(state[key], patch)
            steps = plan(state, key, patch, self.sync_modes)
            if len(steps) == 1:
                return await self._write(state, key, steps[0].changes, deadline)
            # Validate every room before touching the first one.
            expected = {
                k: self._fields(u, {})
                for k, u in group(state, key).items()
                if u.on or k == key
            }
            for step in steps:
                self._fields(state[step.key], step.changes)
            for step in steps:
                try:
                    before = group(state, key)
                    state = await self._write(
                        state, step.key, step.changes, deadline, verify_all=True
                    )
                    expected[step.key].update(step.changes)
                    if key not in state:
                        raise GatewayError("Target disappeared")
                    current = group(state, key)
                    if before.keys() != current.keys():
                        raise GatewayError("Indoor unit list changed")
                    for k, u in current.items():
                        if k not in expected and u.on:
                            raise GatewayError("Another room was turned on")
                        if k in expected and self._fields(u, {}) != expected[k]:
                            raise GatewayError(f"Settings changed on {u.name}")
                except GatewayError as exc:
                    raise ModeConflict(
                        f"Stopped switching at {step.key} ({exc}). Check all rooms including fan-only units."
                    ) from exc
            return state

    async def _write(self, state, key, patch, deadline, *, verify_all=False):
        u = state[key]
        fields = self._fields(u, patch)
        verify = fields if verify_all else patch

        def matches():
            return key in state and all(
                getattr(state[key], k) == v for k, v in verify.items()
            )

        if matches():
            return state
        if asyncio.get_running_loop().time() > deadline:
            raise ExpiredCommand("Command expired")
        try:
            await self._paced(f=18, idx=u.idx, deadline=deadline, **fields)
        except (AuthError, ExpiredCommand):
            raise
        except GatewayError:
            # A timeout can happen after the device accepted the write.
            # Verify before reporting failure. Never replay a write.
            pass
        for delay in (0.7, 1.0, 1.5):
            await asyncio.sleep(delay)
            try:
                state = await self._snapshot()
            except AuthError:
                raise
            except GatewayError:
                continue
            if matches():
                return state
        raise GatewayError("Command not confirmed by gateway")
