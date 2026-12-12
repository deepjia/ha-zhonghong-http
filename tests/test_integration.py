"""Run against Home Assistant Core with no real network traffic."""

import asyncio
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, core, loader
from custom_components.zhonghong_http.gateway import (
    Gateway,
    GatewayError,
    AuthError,
    decode,
    validate_host,
)


class Tests(unittest.IsolatedAsyncioTestCase):
    def test_wire(self):
        for prefix in (b"", b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n"):
            self.assertEqual(decode(prefix + b'{"err":0}')["err"], 0)
        with self.assertRaises(AuthError):
            decode(b"HTTP/1.1 401 Unauthorized\r\n\r\n")
        for bad in (b"", b"{}", b'{"err":1}', b"HTTP/1.1 302 Found\r\n\r\n"):
            with self.assertRaises(GatewayError):
                decode(bad)
        for host in ("127.0.0.1", "8.8.8.8", "invalid"):
            with self.assertRaises(ValueError):
                validate_host(host)

    async def asyncSetUp(self):
        self.rows = [
            dict(oa=1, ia=i + 1, idx=i, on=0, mode=4, tempSet="26", tempIn="23", fan=0)
            for i in range(2)
        ]
        self.writes = []
        self.active = 0
        self.peak = 0
        self.ignore = False
        self.timeout = False

    async def request(self, **p):
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(0.001)
        self.active -= 1
        if p["f"] == 17:
            return {"err": 0, "unit": self.rows[p["p"] : p["p"] + 1]}
        self.assertEqual(p.pop("f"), 18)
        self.writes.append(p)
        if not self.ignore:
            self.rows[p["idx"]].update(p)
        if self.timeout:
            raise GatewayError("timeout")
        return {"err": 0}

    async def test_setup_and_services(self):
        with (
            tempfile.TemporaryDirectory() as path,
            patch.object(Gateway, "_request", self.request),
        ):
            shutil.copytree(Path("custom_components"), Path(path) / "custom_components")
            h = core.HomeAssistant(path)
            loader.async_setup(h)
            h.config.skip_pip = True
            h.config_entries = config_entries.ConfigEntries(h, {})
            await bootstrap.async_load_base_functionality(h)
            flow = h.config_entries.flow

            async def add():
                r = await flow.async_init("zhonghong_http", context={"source": "user"})
                return await flow.async_configure(
                    r["flow_id"],
                    {"host": "192.168.22.22", "username": "admin", "port": 80},
                )

            entry = (await add())["result"]
            await h.async_block_till_done()
            self.assertEqual((await add())["reason"], "already_configured")
            units = sorted(h.states.async_entity_ids("climate"))
            self.assertEqual(len(units), 2)
            self.assertEqual(self.writes, [])
            self.assertEqual(len(h.states.async_all("sensor")), 3)
            c = entry.runtime_data
            self.assertEqual(c.update_interval.total_seconds(), 15)
            c.gateway.gap = 0
            self.assertEqual(c.gateway.pages, 2)
            self.assertEqual(c.gateway.requests, 3)
            await c.async_refresh()
            self.assertEqual(c.gateway.requests, 5)

            async def call(index, service, **kw):
                await h.services.async_call(
                    "climate", service, {"entity_id": units[index], **kw}, blocking=True
                )

            await asyncio.gather(
                call(0, "set_hvac_mode", hvac_mode="cool"),
                call(0, "set_temperature", temperature=23),
                call(0, "set_fan_mode", fan_mode="low"),
                call(1, "set_hvac_mode", hvac_mode="heat"),
            )
            self.assertEqual(self.peak, 1)
            self.assertEqual(len(self.writes), 2)
            self.assertIn(dict(idx=0, on=1, mode=1, tempSet=23, fan=4), self.writes)
            self.assertEqual(h.states.get(units[0]).state, "cool")
            self.assertEqual(h.states.get(units[0]).attributes["temperature"], 23)
            self.assertEqual(h.states.get(units[1]).state, "heat")
            self.assertEqual(c.update_interval.total_seconds(), 5)
            self.rows.append(dict(self.rows[0], ia=3, idx=2))
            c.gateway._discovery_at = 0
            await c.async_refresh()
            await h.async_block_till_done()
            self.assertEqual(len(h.states.async_all("climate")), 3)
            with patch.object(
                c.gateway, "_request", side_effect=GatewayError("simulated")
            ):
                for step in [5, 10, 20, 40, 60, 60]:
                    await c.async_refresh()
                    self.assertEqual(c.update_interval.total_seconds(), step)
            self.assertEqual(c.gateway.failures, 6)
            await c.async_refresh()
            self.assertTrue(c.last_update_success)
            self.assertEqual(c.consecutive_failures, 0)
            self.assertEqual(c.update_interval.total_seconds(), 5)
            options = h.config_entries.options
            form = await options.async_init(entry.entry_id)
            result = await options.async_configure(
                form["flow_id"],
                {
                    "gap_ms": 250,
                    "idle_seconds": 20,
                    "active_seconds": 8,
                    "discovery_minutes": 60,
                },
            )
            self.assertEqual(result["type"], "create_entry")
            await h.async_block_till_done()
            self.assertEqual(entry.runtime_data.gateway.gap, 0.25)
            self.assertEqual(entry.runtime_data.update_interval.total_seconds(), 8)
            self.assertTrue(await h.config_entries.async_unload(entry.entry_id))
            await h.async_block_till_done()

    async def test_lost_reply(self):
        gw = Gateway("192.168.22.22", "admin", "")
        gw._request = self.request
        self.timeout = True
        await gw.apply("1_1", {"on": 1}, asyncio.get_running_loop().time() + 20)
        self.assertEqual(len(self.writes), 1)

    async def test_rejected_and_expired(self):
        gw = Gateway("192.168.22.22", "admin", "")
        gw._request = self.request
        self.ignore = True
        for deadline in (0, asyncio.get_running_loop().time() + 20):
            with self.assertRaises(GatewayError):
                await gw.apply("1_1", {"on": 1}, deadline)
        self.assertEqual(len(self.writes), 1)
        self.rows[1]["idx"] = 0
        with self.assertRaises(GatewayError):
            await gw.read()

    async def test_request_gap(self):
        gw = Gateway("192.168.22.22", "admin", "", gap_ms=100)
        times = []

        async def req(**p):
            times.append(asyncio.get_running_loop().time())
            return await self.request(**p)

        gw._request = req
        await gw.read()
        self.assertEqual(len(times), 3)
        self.assertTrue(all(b - a >= 0.099 for a, b in zip(times, times[1:])))
