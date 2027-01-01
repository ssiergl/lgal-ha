<!-- SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# Changelog

All notable changes to the Home Assistant integration. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/). The current version is in
`custom_components/lg_aquatic_life/manifest.json`. The versions up to 0.7.0 are described in their
[releases](https://github.com/ssiergl/lgal-ha/releases).

## 0.8.0 – 2027-01-01

### Added

- The **LGAL Meter**: pH, conductivity and salinity, or only the temperature, the states of probe and
  temperature sensor, the condition of a pH probe, the last and the next calibration, the settings of the
  meter with its limits, its alarms like the status LED shows them, and everything the devices have in common.
  Its web interface can appear in the sidebar too.

### Fixed

- A device that Home Assistant knows by its `.local` name was lost when that name changed, as it does when
  the device gets a name in its own web interface. Home Assistant takes over the new name now, like a new IP
  address, once the device answers there.

## 0.7.3 – 2026-12-30

### Fixed

- The device was unavailable for half a minute again and again when the router still named an old IPv6
  address for it, as after the update of the doser from 0.1.7 to 0.1.8. The devices have IPv4 only, and
  the integration asks for nothing else now. While the live connection is open, all requests go to its
  address, so the name is no longer looked up for every query.
- A device added by IP address was moved to an address it no longer had when the router still named that
  one. A new address is taken over only when the device answers there.

## 0.7.2 – 2026-12-30

### Added

- *Dose alarm* of each pump, with doser firmware 0.1.8 or newer: on when a dose failed or was missed,
  until one runs again, and while the pump driver does not answer, with the reason. *Alarm* and
  *Warning* of the doser follow it like the status LED does, and the cards name the reason.
- *Warning* also tells, like the LED, that the memory of the clock module does not answer, and so does
  the overview card.
- An update right after another one says why it has to wait: the device still checks the last one.
- A run that a power cut ended has the last result "Interrupted", and the cards name a motor that is
  not connected instead of a driver fault.
- Attributes: `fault` of *Last result* (the cause of a driver fault) and `limited` of *Boost
  remaining* (the daily limit takes some of the boost).

### Fixed

- After a firmware update of the device, the entities it brings and the new version on the device's page
  appeared only with the next start of Home Assistant. The integration reloads by itself now.
- An API key with the access "Read only" (doser firmware 0.1.8) was taken for a wrong one: with control
  allowed in Home Assistant, the first command ended in "The API key was refused" and asked for a new
  key, although the values kept coming. Now the message says that the key may only read, and the sign-in
  stays. The access "Control" is enough for everything the integration does.

## 0.7.1 – 2026-12-24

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
