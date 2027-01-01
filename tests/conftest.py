# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures: Home Assistant (pytest-homeassistant-custom-component) and the device mocks of the firmware
repositories: ``tools/mock/doser.py`` of lgal-doser and ``tools/mock/meter.py`` of lgal-meter, each a
sibling checkout or in LGAL_DOSER_REPO, LGAL_METER_REPO."""

from __future__ import annotations

import functools
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
from ipaddress import ip_address

import pytest

from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _repo(device: str) -> pathlib.Path:
    folders = [ROOT.parent / f"lgal_{device}", ROOT.parent / f"lgal-{device}"]
    named = os.environ.get(f"LGAL_{device.upper()}_REPO")
    return pathlib.Path(named or next((p for p in folders if p.exists()), folders[0]))


DOSER_REPO = _repo("doser")
MAC = "aabbccdde4f5"  # of every device mock (lgal_core/tools/mock/sys_mock.py), as the integration writes it


def announced(
    name: str = f"lgal-doser-{MAC[-4:]}.local",
    addresses: tuple[str, ...] = ("192.0.2.10",),
    vendor: str = "LG Aquatic Life",
    short_id: str = MAC[-4:],
) -> ZeroconfServiceInfo:
    """What Home Assistant hands to the integration when a device announces itself over mDNS."""
    return ZeroconfServiceInfo(
        ip_address=ip_address(addresses[0]), ip_addresses=[ip_address(a) for a in addresses], port=80,
        hostname=f"{name}.", type="_http._tcp.local.", name=f"LGAL Doser {short_id}._http._tcp.local.",
        properties={"vendor": vendor, "type": "doser", "id": short_id},
    )


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_mock(device: str, settings: dict[str, str]):
    mock = _repo(device) / "tools" / "mock" / f"{device}.py"
    if not mock.exists():
        # in CI (LGAL_CI) a missing mock is an error, not a reason to skip
        (pytest.fail if os.environ.get("LGAL_CI") else pytest.skip)(
            f"device mock not found at {mock} (set LGAL_{device.upper()}_REPO)")
    port = _free_port()
    env = {**os.environ, **{f"MOCK_{name}": value for name, value in settings.items()}}
    proc = subprocess.Popen([sys.executable, str(mock), str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.05)
    else:
        proc.kill()
        pytest.fail("device mock did not start")
    return proc, f"127.0.0.1:{port}"


@pytest.fixture
def mocks(socket_enabled):
    """Starts the mock of a device, with its settings (tools/mock/server.py of lgal-core) without MOCK_ -> its host:port."""
    started = []

    def start(device: str, **settings: str) -> str:
        proc, host = _start_mock(device, settings)
        started.append(proc)
        return host

    yield start
    for proc in started:
        proc.kill()
        proc.wait()


@pytest.fixture
def start_mock(mocks):
    """Starts a doser."""
    return functools.partial(mocks, "doser")


@pytest.fixture
def start_meter(mocks):
    """Starts a meter, an LGAL Meter pH unless KIND says something else."""
    return functools.partial(mocks, "meter")


@pytest.fixture
def mock_device(start_mock) -> str:
    """The mock as it starts by itself: signed in, five pumps."""
    return start_mock()


@pytest.fixture
def mock_password() -> str:
    """The mock's admin password, read from its source: it lives in one place only."""
    source = (DOSER_REPO / "components" / "lgal_core" / "tools" / "mock" / "sys_mock.py").read_text("utf-8")
    return re.search(r'^ADMIN_PW = "([^"]+)"', source, re.M)[1]


@pytest.fixture
def mock_device_strict(start_mock) -> str:
    """The mock that checks API keys like the firmware (no valid key known)."""
    return start_mock(STRICT_AUTH="1")
