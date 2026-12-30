# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures: Home Assistant (pytest-homeassistant-custom-component) and the device mock of the
firmware repository (``lgal_doser/tools/mock/doser.py``, a sibling checkout or LGAL_DOSER_REPO)."""

from __future__ import annotations

import os
import pathlib
import re
import socket
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOSER_REPO = pathlib.Path(os.environ.get("LGAL_DOSER_REPO") or next(
    (p for p in (ROOT.parent / "lgal_doser", ROOT.parent / "lgal-doser") if p.exists()), ROOT.parent / "lgal_doser"
))
MAC = "aabbccdde4f5"  # of every device mock (lgal_core/tools/mock/sys_mock.py), as the integration writes it


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_mock(settings: dict[str, str]):
    mock = DOSER_REPO / "tools" / "mock" / "doser.py"
    if not mock.exists():
        # in CI (LGAL_CI) a missing mock is an error, not a reason to skip
        (pytest.fail if os.environ.get("LGAL_CI") else pytest.skip)(f"device mock not found at {mock} (set LGAL_DOSER_REPO)")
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
def start_mock(socket_enabled):
    """Starts the firmware's device mock, its settings without MOCK_ (tools/mock/server.py of lgal-core) -> its host:port."""
    started = []

    def start(**settings: str) -> str:
        proc, host = _start_mock(settings)
        started.append(proc)
        return host

    yield start
    for proc in started:
        proc.kill()
        proc.wait()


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
