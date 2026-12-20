"""Run against Home Assistant Core with no real network traffic."""

import asyncio
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from homeassistant import bootstrap, config_entries, core, loader

from custom_components.zhonghong_http.gateway import (
    AuthError,
    Gateway,
    GatewayError,
    decode,
    validate_host,
)
from custom_components.zhonghong_http.interlock import ModeConflict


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
            c = entry.runtime_data
            self.assertEqual(c.update_interval.total_seconds(), 15)
            c.gateway.gap = 0
            self.assertEqual(c.gateway.pages, 2)
            self.assertEqual(c.gateway.requests, 3)
            await c.async_refresh()
            self.assertEqual(c.gateway.requests, 5)

            from homeassistant.helpers import entity_registry as er

            registry = er.async_get(h)
            sensors = {
                x.translation_key: x
                for x in er.async_entries_for_config_entry(registry, entry.entry_id)
                if x.domain == "sensor"
            }
            self.assertEqual(set(sensors), {"failures", "last_success", "latency_ms"})
            self.assertEqual(
                set(h.states.async_entity_ids("sensor")),
                {sensors["failures"].entity_id},
            )
            for key in ("last_success", "latency_ms"):
                self.assertEqual(
                    sensors[key].disabled_by, er.RegistryEntryDisabler.INTEGRATION
                )
            device = registry.async_get(units[0]).device_id
            self.assertIsNotNone(device)
            controls = {
                registry.async_get(x.entity_id).translation_key: x.entity_id
                for domain in ("select", "number")
                for x in h.states.async_all(domain)
                if registry.async_get(x.entity_id).device_id == device
            }
            self.assertEqual(set(controls), {"mode", "fan", "target_temperature"})

            def icon(entity_id):
                return h.states.get(entity_id).attributes["icon"]

            self.assertEqual(icon(units[0]), "mdi:hvac-off")
            self.assertEqual(icon(controls["mode"]), "mdi:air-conditioner")
            self.assertEqual(icon(controls["fan"]), "mdi:fan")
            self.assertEqual(icon(controls["target_temperature"]), "mdi:thermometer")
            registry.async_update_entity(units[1], icon="mdi:snowflake")
            await h.async_block_till_done()
            self.assertEqual(icon(units[1]), "mdi:snowflake")

            async def choose(key, option):
                await h.services.async_call(
                    "select",
                    "select_option",
                    {"entity_id": controls[key], "option": option},
                    blocking=True,
                )

            await asyncio.gather(
                choose("fan", "high"),
                h.services.async_call(
                    "number",
                    "set_value",
                    {"entity_id": controls["target_temperature"], "value": 27},
                    blocking=True,
                ),
            )
            self.assertEqual(len(self.writes), 1)
            self.assertEqual(self.writes.pop()["on"], 0)
            self.assertEqual(h.states.get(units[0]).attributes["temperature"], 27)
            self.assertEqual(h.states.get(units[0]).attributes["fan_mode"], "high")
            self.assertEqual(h.states.get(controls["mode"]).state, "off")

            self.assertEqual(c.update_interval.total_seconds(), 1)
            first_deadline = c._fast_until
            self.assertAlmostEqual(first_deadline - h.loop.time(), 15, delta=1)
            # Simulate a wall control and wait for the scheduled poll itself.
            observed = asyncio.Event()
            self.rows[0]["tempSet"] = 26
            remove = c.async_add_listener(observed.set)
            try:
                await asyncio.wait_for(observed.wait(), timeout=3)
            finally:
                remove()
            self.assertEqual(h.states.get(units[0]).attributes["temperature"], 26)
            self.assertEqual(self.writes, [])
            self.assertEqual(c._fast_until, first_deadline)
            self.assertEqual(c.update_interval.total_seconds(), 1)
            c._fast_until = h.loop.time() - 1
            await c.async_refresh()
            self.assertEqual(c.update_interval.total_seconds(), 15)

            async def call(index, service, **kw):
                await h.services.async_call(
                    "climate", service, {"entity_id": units[index], **kw}, blocking=True
                )

            await asyncio.gather(
                choose("mode", "cool"),
                call(0, "set_temperature", temperature=23),
                call(0, "set_fan_mode", fan_mode="low"),
                call(1, "set_hvac_mode", hvac_mode="heat"),
            )
            self.assertEqual(self.peak, 1)
            self.assertEqual(len(self.writes), 3)
            self.assertIn(dict(idx=0, on=1, mode=1, tempSet=23, fan=4), self.writes)
            self.assertEqual(h.states.get(controls["mode"]).state, "heat")
            self.assertEqual(h.states.get(controls["fan"]).state, "low")
            self.assertEqual(
                float(h.states.get(controls["target_temperature"]).state), 23
            )
            self.assertEqual(h.states.get(units[0]).state, "heat")
            self.assertEqual(h.states.get(units[0]).attributes["temperature"], 23)
            self.assertEqual(h.states.get(units[1]).state, "heat")
            self.assertEqual(icon(units[0]), "mdi:hvac")
            self.assertEqual(icon(units[1]), "mdi:snowflake")
            registry.async_update_entity(units[1], icon=None)
            await h.async_block_till_done()
            self.assertEqual(icon(units[1]), "mdi:hvac")
            self.assertGreater(c._fast_until, first_deadline)
            self.assertEqual(c.update_interval.total_seconds(), 1)
            c._fast_until = h.loop.time() - 1
            await c.async_refresh()
            self.assertEqual(c.update_interval.total_seconds(), 5)
            await call(0, "set_temperature", temperature=24)
            self.assertEqual(c.update_interval.total_seconds(), 1)
            self.rows.append(dict(self.rows[0], ia=3, idx=2))
            c.gateway._discovery_at = 0
            await c.async_refresh()
            await h.async_block_till_done()
            self.assertEqual(len(h.states.async_all("climate")), 3)
            self.assertEqual(len(h.states.async_all("select")), 6)
            self.assertEqual(len(h.states.async_all("number")), 3)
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
                    "sync_modes": False,
                    "gap_ms": 250,
                    "idle_seconds": 20,
                    "active_seconds": 8,
                    "fast_seconds": 0,
                    "discovery_minutes": 60,
                },
            )
            self.assertEqual(result["type"], "create_entry")
            await h.async_block_till_done()
            self.assertFalse(entry.runtime_data.gateway.sync_modes)
            self.assertEqual(entry.runtime_data.gateway.gap, 0.25)
            self.assertEqual(entry.runtime_data.update_interval.total_seconds(), 8)
            entry.runtime_data.gateway.gap = 0
            await call(0, "set_temperature", temperature=25)
            self.assertEqual(entry.runtime_data.update_interval.total_seconds(), 8)
            for key in ("last_success", "latency_ms"):
                registry.async_update_entity(sensors[key].entity_id, disabled_by=None)
            await h.config_entries.async_reload(entry.entry_id)
            await h.async_block_till_done()
            for sensor in sensors.values():
                self.assertIsNotNone(h.states.get(sensor.entity_id))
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

    def gateway(self):
        g = Gateway("192.168.22.22", "admin", "", gap_ms=0)
        g._request = self.request
        return g

    async def change(self, g, patch, key="1_1"):
        return await g.apply(key, patch, asyncio.get_running_loop().time() + 18)

    async def test_heat_from_cool_and_dry(self):
        self.rows[0].update(on=1, mode=1, tempSet=24)
        self.rows[1].update(on=1, mode=2, tempSet=21, fan=2)
        for i, (oa, on, mode) in enumerate(
            [(1, 1, 4), (1, 0, 2), (2, 1, 1), (1, 1, 5)], 2
        ):
            self.rows.append(
                dict(self.rows[0], oa=oa, ia=i + 1, idx=i, on=on, mode=mode)
            )
        g = self.gateway()

        async def check(**p):
            result = await self.request(**p)
            if p["f"] == 18:
                active = {r["mode"] for r in self.rows if r["oa"] == 1 and r["on"]}
                self.assertFalse(8 in active and active.intersection({1, 2, 5}))
            return result

        g._request = check
        result = await self.change(g, {"on": 1, "mode": 8, "tempSet": 25})
        self.assertEqual({w["idx"] for w in self.writes}, {0, 1, 5})
        self.assertEqual([u.mode for u in result.values()], [8, 8, 4, 2, 1, 8])
        self.assertEqual((result["1_2"].tempSet, result["1_2"].fan), (21, 2))
        self.assertEqual(result["1_1"].tempSet, 25)

    async def test_compatible_modes_and_plain_power(self):
        g = self.gateway()
        self.rows[1].update(on=1, mode=2)
        await self.change(g, {"on": 1, "mode": 1})
        self.assertEqual([w["idx"] for w in self.writes], [0])
        self.rows[0].update(on=0, mode=8)
        await self.change(g, {"on": 1})
        self.assertEqual(self.rows[0]["mode"], 1)
        self.assertEqual(self.rows[1]["mode"], 2)
        await self.change(g, {"on": 1, "mode": 4})
        await self.change(g, {"on": 0})
        self.assertTrue(all(w["idx"] == 0 for w in self.writes))

    async def test_reverse_and_guard(self):
        self.rows[1].update(on=1, mode=8, tempSet=22, fan=4)
        g = self.gateway()
        g.sync_modes = False
        with self.assertRaises(ModeConflict):
            await self.change(g, {"on": 1, "mode": 2})
        self.assertFalse(self.writes)
        g.sync_modes = True
        await self.change(g, {"on": 1, "mode": 2})
        self.assertEqual([w["idx"] for w in self.writes], [1, 0])
        self.assertEqual(
            (self.rows[1]["tempSet"], self.rows[1]["fan"], self.rows[1]["mode"]),
            (22, 4, 2),
        )

    async def test_external_change_stops_sequence(self):
        for r in self.rows:
            r.update(on=1, mode=1)
        g = self.gateway()

        async def intervene(**p):
            result = await self.request(**p)
            if p["f"] == 18:
                self.rows[0]["tempSet"] = 19
            return result

        g._request = intervene
        with self.assertRaises(ModeConflict):
            await self.change(g, {"mode": 8, "on": 1})
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.rows[0]["tempSet"], 19)

    async def test_mode_check_discovers_new_page(self):
        g = self.gateway()
        await g.read()
        self.rows.append(dict(self.rows[1], idx=2, ia=3, on=1, mode=0))
        with self.assertRaises(ModeConflict):
            await self.change(g, {"mode": 8, "on": 1})
        self.assertEqual(self.writes, [])
