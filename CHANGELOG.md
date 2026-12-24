<!-- SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# Changelog

All notable changes to the Home Assistant integration. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/). The current version is in
`custom_components/lg_aquatic_life/manifest.json`. The versions up to 0.7.0 are described in their
[releases](https://github.com/ssiergl/lgal-ha/releases).

## Unreleased – 0.7.1

### Changed

- Filling the tube is called the same everywhere, as in the device's web interface: the activity is
  "Filling" instead of "Priming", the event "Tube filled", the action "Fill the tube". The state
  `priming`, the event type `prime` and the action `lg_aquatic_life.prime` keep their names, so
  automations stay as they are.

### Fixed

- Cards, read only: the overview, a pump's card and the pages of the dashboard template called the
  pumps "Pump 1" to "Pump 5" instead of by their names. They show the names now, as with control,
  and keep them while the doser cannot be reached.
- Pump settings card: with a warning or alarm threshold of its own, the hint below it called the
  pump's own number the default ("0 = default (20)"). The number is given only while the pump uses
  the default.
- Catch-up window after a power cut: the schedule card and the action `set_schedule` offered 0
  minutes, which the device refuses. Both take 1 to 1440 minutes now.
- Device card: the display switch for the restart button was called "Stop buttons"; it is called
  "Restart" now.
