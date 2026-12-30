# SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
# SPDX-License-Identifier: GPL-3.0-or-later
"""Constants of the LG Aquatic Life integration."""

from __future__ import annotations

import socket

DOMAIN = "lg_aquatic_life"
VERSION = "0.7.2"  # keep in sync with manifest.json (cache buster of the cards)

MANUFACTURER = "LG Aquatic Life"
VENDOR = "LG Aquatic Life"  # "vendor" in /api/v1/system/info and in the mDNS TXT record

CONF_API_KEY = "api_key"
# Option: Home Assistant may control the device and change its settings. Off = read only. New
# devices start read only; entries from before the option (without it) keep control.
CONF_CONTROL = "control"
# Option: the device's own web UI in the Home Assistant sidebar, for admins (ui_proxy.py). Off by default.
CONF_WEB_UI = "web_ui"

# The cards are served by the integration itself.
FRONTEND_URL = "/lg_aquatic_life_static"
# One file with all cards of the integration (lgal-doser-card, -schedule-card, -history-card).
CARD_FILES = ("lgal-cards.js",)

# Event fired on the bus for every history entry of a device.
EVENT_DEVICE = f"{DOMAIN}_event"

# The devices have IPv4 only. A router may still list an IPv6 address of an earlier firmware for the
# name of the device, and Home Assistant would try nothing else while it knows no other address.
ADDRESS_FAMILY = socket.AF_INET

MAX_PUMPS = 5  # doser::kMaxPumps: records, API and UI are sized for five pumps on every board

# Polling. The WebSocket pushes the live values; REST fills in the rest.
SCAN_INTERVAL_S = 30  # pumps, schedule status, history
SCAN_INTERVAL_NO_WS_S = 10  # while the live connection is down
SLOW_INTERVAL_S = 300  # schedules, system info, update state, LED
