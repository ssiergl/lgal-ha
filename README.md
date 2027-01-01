<!-- SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<p align="center"><a href="https://github.com/ssiergl/lgal-brand"><img src="https://raw.githubusercontent.com/ssiergl/lgal-brand/main/logo/lgal-plaque.svg" width="200" alt="LG Aquatic Life"></a></p>

# LG Aquatic Life for Home Assistant

**Deutsch:** die vollständige Doku auf Deutsch steht in [README.de.md](README.de.md).

Custom integration for the devices of **LG Aquatic Life**. It talks to each device directly on your local
network over its REST API and a live WebSocket: no cloud, no MQTT broker, no extra containers. Devices
on the network are found by themselves (mDNS); you only paste an API key.

It knows the **LGAL Doser** (1 to 5 pump heads, firmware `lgal_doser`) and the **LGAL Meter** (pH,
conductivity and salinity, or only the temperature, firmware `lgal_meter`), and is built for more device
types: each one is a small module (see [Adding a device type](#adding-a-device-type)).

For the doser it comes with dashboard cards (an overview of all pumps, one card per task of a pump, the
device and a history chart) plus a **dashboard template** that builds an overview and a page per pump by
itself. They are registered as dashboard resources by the integration itself. The readings of a meter
are ordinary sensors, for the cards of Home Assistant.

Requires **Home Assistant 2026.10** or newer (pumps are child devices of the doser). Doser firmware 0.1.1
or newer brings the empty-container features (alarm, pause, amount since empty), emptying the tube, the
boost preview and the lock policy "ask", 0.1.8 or newer the alarm of a dose that failed or was missed;
with older firmware those entities and options are left out.

## Contents

- [Installation](#installation)
- [Setup](#setup)
  - [Web interface in the sidebar](#web-interface-in-the-sidebar)
- [Devices and entities](#devices-and-entities)
- [Actions](#actions)
- [Events](#events)
- [Dashboard cards](#dashboard-cards)
- [REST/WebSocket or MQTT?](#restwebsocket-or-mqtt)
- [Troubleshooting](#troubleshooting)
- [Adding a device type](#adding-a-device-type)
- [Development and tests](#development-and-tests)

## Installation

**Marketplace (Home Assistant 2026.11 and newer):** **Settings → Marketplace → Add from link**, enter
`ssiergl/lgal-ha` (or `https://github.com/ssiergl/lgal-ha`), type *Integrations* if asked. Install
"LG Aquatic Life" and restart Home Assistant. New releases then show up as updates.

**HACS (Home Assistant 2026.10):** HACS → ⋮ → Custom repositories → `https://github.com/ssiergl/lgal-ha`,
type *Integration*; install and restart. From 2026.11 on, HACS moves into the Marketplace by itself.

**By hand:** copy `custom_components/lg_aquatic_life` into the `custom_components` folder of your Home
Assistant configuration and restart.

## Setup

1. In the web interface of the device switch to the **pro** view and open **Settings → Sign-in → API
   keys**. Create a key for Home Assistant and copy it (`lgal_…`). You choose what the key may do (a doser
   from firmware 0.1.8 on): *Control* is enough for everything this integration does, *Read only* when Home
   Assistant only reads the device (see below). A device keeps up to four keys; deleting the key locks Home
   Assistant out again.
2. In Home Assistant the device usually shows up under **Settings → Devices & services → Discovered**.
   Click *Add* and paste the key. Otherwise add the integration **LG Aquatic Life** and enter the
   address (`lgal-doser-xxxx.local`, `lgal-meter-ph-xxxx.local` or the IP address) and the key.
3. The device must have finished its setup wizard; until then the integration says so.

If the key is deleted or replaced on the device, Home Assistant asks for a new one (re-authentication).

**Read only or control.** When adding a device you choose whether Home Assistant may *control* it
(change settings, install firmware, and with a doser dose, stop, fill the tube, calibrate and change
schedules). Off is the default: Home Assistant then only **reads** the device. Every value stays visible,
the settings (mode, speed, daily limit, container size, …) appear as sensors instead of controls, the
actions that change something are refused, and the cards show values only (the dashboard template leaves
out the control cards). Change it any time under **Settings → Devices & services → LG Aquatic Life →
Configure**; the device is then set up again with the other entities. Devices added before this option
keep control.
*Reconfigure* on the integration entry changes address and key. A new address is taken over by itself
(mDNS): when DHCP hands out a different IP address, or when the `.local` name changes because the device
got another name. Only a name that your router gives the device stays as you entered it.

### Web interface in the sidebar

Optional, off by default: **Settings → Devices & services → LG Aquatic Life → Configure → Web
interface in the sidebar** shows the device's own web interface under **LG Aquatic Life** in the
sidebar, at home and on the road through Home Assistant Cloud (Nabu Casa) or any other remote access to
Home Assistant. A doser needs firmware **0.1.3-rc.2** or newer for it (the option says so when the device
runs an older one). With more than one device turned on, the panel has a device picker.

- Only **administrators** of Home Assistant see the panel and can open the pages.
- The device still asks for **its own admin password**; Home Assistant does not sign in for you.
- Home Assistant passes the pages through like the ingress of its apps: a short-lived cookie that
  only the device path gets (HttpOnly, SameSite=Strict, 15 minutes, renewed while the panel is open),
  no sign-in of Home Assistant reaches the device, and only the device's own session cookie goes to it.
- The pages then run under the address of Home Assistant. Turn the option on only for a device you
  trust, as with any app that shows its interface in the sidebar.
- The device limits wrong passwords per IP address. Behind Home Assistant every attempt comes from
  Home Assistant's address, so a lockout after too many wrong passwords applies to everyone who opens
  the device through Home Assistant (the API key of the integration is not affected).

## Devices and entities

Every doser is one device; **every fitted pump head is its own child device**, named like the pump
(e.g. "KH"). Give the doser an area and leave the heads' areas empty: they take over the doser's
area (set one of their own only for a head that stands elsewhere). The entity ids carry the pump
number, not its name, e.g. `sensor.lgal_doser_5_1122_pump_2_container_level` shown as
"KH Container level", and the doser's own entities carry no area, e.g.
`binary_sensor.lgal_doser_5_1122_alarm`. Renaming a pump or moving the doser to another area
changes the shown names and keeps the ids (and your automations) as they are. Old ids that Home
Assistant gives back when you remove and re-add the integration are renamed once to this scheme;
ids you change yourself afterwards stay. Heads that are not fitted get no device. When heads are
fitted or removed (engineering menu of the device), the integration reloads by itself and removes
devices of heads that are gone; it also does so after a firmware update of the device, which can bring
new entities.

Renaming a pump on the device (or with the *Name* entity) renames its device in Home Assistant.

### Per pump

| Entity | Type | Notes |
|---|---|---|
| Container content, Container level, Range | sensors | ml (2 decimals), %, whole days rounded down (0 = empty; `exact_days` as attribute); only when the container is tracked |
| Since empty | sensor | ml dosed (or skipped while paused) since the container was empty, 0 after refilling; doses as attribute (the device counts up to 255) |
| Dosed today, Planned today, Total dosed | sensors | ml |
| Next dose, Next dose amount | sensors | time stamp and ml (incl. boost share) |
| Activity, Dose progress | sensors | idle / dosing / filling (`priming`) / emptying (`draining`) / calibrating, live via WebSocket; `paused` while an empty container pauses the pump |
| Last result | sensor | result of the last run (done, stopped, driver fault, locked, interrupted by a power cut, …); the cause of a driver fault as attribute `fault` (e.g. `motor_open`: no motor connected) |
| Last dose | sensor | time stamp: end of the last dose that delivered something, whatever started it (schedule, boost, by hand, API, MQTT); with doser firmware before 0.1.3 the start of the last scheduled dose or boost, unknown after a restart of the doser |
| Skipped today | sensor | with the reason of the last skip |
| Boost remaining | sensor | ml, with the boost details as attributes |
| Schedule | sensor | none / spread / times; the whole plan and today's doses as attributes |
| Calibration, Calibrated at | sensors | ml per revolution |
| Pump tube hours, Pump tube wear | sensors | the worn tube in the pump head |
| Running, Container empty, Container almost empty, Container running low, Driver fault, Daily limit reached, Calibration due, Pump tube worn, Boost, Calibration waiting for measurement | binary sensors | *Container empty* is a critical alarm (red LED) at 0 ml, together with *almost empty*; both end with a refill |
| Dose alarm | binary sensor | firmware 0.1.8 or newer: a dose failed or was missed, until one runs again, or the pump driver does not answer. The `reason` and the `level` (`critical` = red LED, `warning` = yellow) are attributes |
| Mode | select | automatic / manual only / off |
| Schedule | switch | automatic ↔ manual only |
| Speed, Direction, Retract | selects | direction and retract disabled by default |
| When the container is empty | select | keep dosing (default) or pause until it is refilled |
| Daily limit, Container size, Container content, Container warning (days), Container alarm (days), Calibration reminder, Anti-drip retract | numbers | configuration |
| Dose amount | number | kept in Home Assistant; used by the *Dose* button |
| Name | text | up to 23 bytes |
| Dose, Stop, Container refilled, Pump tube replaced, End boost | buttons | |
| Events | event | everything the device records for this pump (see [Events](#events)) |

### Per doser

| Entity | Type | Notes |
|---|---|---|
| Alarm, Warning | binary sensors | same rules as the device's status LED; the conditions as attribute |
| Clock, 24 V supply, Live connection | binary sensors | |
| Supply voltage | sensor | board v1.1 only |
| Last start, IP address, Network, Time source, Free memory | sensors | diagnostic |
| Manual dose during lock time | select | reject / queue / ask (the caller chooses with the dose's `lock` option; the cards ask) |
| LED night mode, LED night start/end, LED night brightness | switch, times, number | |
| Restart, Check for updates | buttons | |
| Firmware | update | install a released firmware from Home Assistant, with progress |
| Events | event | system events, lock rules, alarms |

### Per meter

Which entities there are depends on the device: LGAL Meter pH, LGAL Meter EC or LGAL Meter Temp. When it
becomes another one (`tools/provision.py --kind` of its firmware), the entities of the old kind go. Its
`.local` name changes too, and Home Assistant takes it over.

| Entity | Type | Notes |
|---|---|---|
| pH | sensor | LGAL Meter pH |
| Salinity, Conductivity | sensors | LGAL Meter EC: PSU, and µS/cm at 25 °C |
| Temperature | sensor | not when the meter calculates with a fixed one |
| Probe, Temperature sensor | sensors | states: ok, starting, calibrating, not calibrated, implausible value, no EZO, … |
| Probe condition | sensor | LGAL Meter pH: good, aging, worn, doubtful, from the last calibration; slope and offset as attributes |
| Calibrated at, Next calibration | sensors | the second only for pH |
| Calibration due | binary sensor | LGAL Meter pH |
| Water, Temperature of the water, Fixed temperature, Calibration reminder | selects, numbers | the settings of the meter |
| Lower and upper limit of pH, salinity (in fresh water conductivity) and temperature | numbers | beyond them there is an alarm; 0 for the lower and the largest number for the upper one mean no limit |
| Alarm, Warning | binary sensors | same rules as the device's status LED; the conditions as attribute |
| Clock, Supply, Live connection | binary sensors | |
| Supply voltage, last start, network, LED, restart, firmware | | the same as for a doser |

Calibrating is done on the device or in its web interface, not from Home Assistant.

### Updates

Live values of a doser (activity, progress, container, dosed today) come as pushes over the WebSocket, at
once and at least every 10 s. So does a new state of a meter, for example a probe without a plausible
value; its readings are asked for, as they move a little all the time and Home Assistant stores every
change. Everything else is polled every 30 s (every 10 s while the live connection is
down); schedules, system info, LED and firmware state every 5 minutes and at midnight.

## Actions

The actions are for the doser. They all take a `device_id`: a **pump device**, or the **doser** together
with `pump: 1…5`.

| Action | What it does |
|---|---|
| `lg_aquatic_life.dose` | dose `amount` ml now (optional `speed`; `lock: queue/override` when the doser is set to ask during a lock time) |
| `lg_aquatic_life.stop` | stop a pump (the doser stops one pump at a time; there is no "stop all") |
| `lg_aquatic_life.prime` | fill the tube at the pump's speed: `action: start` with `duration` (s), or hold with `start` + `beat` (every < 1.5 s) + `stop` |
| `lg_aquatic_life.drain` | empty the tube backwards into the container, the same fields as `prime` (take the tube end out of the aquarium first) |
| `lg_aquatic_life.calibrate` | `start` (optional `amount` target; runs at the pump's speed, the one it doses at), then `apply` with the measured `amount`, or `cancel` |
| `lg_aquatic_life.set_container` | `capacity` alone = a new full container of this size; `remaining` sets the content |
| `lg_aquatic_life.refill` | container refilled to its capacity |
| `lg_aquatic_life.set_tube_hours` | pump tube replaced (`hours: 0`) or set its hours |
| `lg_aquatic_life.set_schedule` | a plan from fields (`kind`, `amount`, `doses`, `start`, `end`, `times`, `days`, `weekdays`, `every`, `anchor`, `power_loss`, `catch_up_min`) or the device's JSON as `schedule` |
| `lg_aquatic_life.start_boost` / `stop_boost` | extra `amount` ml over `days` or `doses` |
| `lg_aquatic_life.preview_boost` | what a boost over `days` or `doses` started now would cover: number of scheduled doses and its end (response) |
| `lg_aquatic_life.set_lock_rules` | lock times between pumps (`rules: [{pumps: [1, 2], gap_min: 5}]`) and `manual: reject/queue/ask` |
| `lg_aquatic_life.get_history` | events of the device, the last `days` (1–90) or `from_date` to `to_date` (response) |
| `lg_aquatic_life.get_daily_history` | dosed ml, doses and skipped doses per day and pump, the same periods (response) |

Errors of the device come back as readable, translated messages (e.g. "The schedule exceeds the daily
limit.", "A lock time to another pump is running; possible from 10:05.").

```yaml
# 24 ml in 12 doses between 08:00 and 20:00, every day
action: lg_aquatic_life.set_schedule
data:
  device_id: <pump device>
  kind: spread
  amount: 24
  doses: 12
  start: "08:00"
  end: "20:00"
  days: daily
```

```yaml
# daily amounts of the last 14 days as response
action: lg_aquatic_life.get_daily_history
data:
  device_id: <doser device>
  days: 14
response_variable: history
```

## Events

Everything a doser records in its history (doses, skipped doses, filling and emptying the tube,
calibration, container, pump tube, alarms, boost, mode and schedule changes, system events) is

- an **event entity** per pump and one per doser (usable as automation triggers in the UI), and
- an event `lg_aquatic_life_event` on the event bus, with `device_id` (doser), `pump_device_id`,
  `host` and the fields of the device's history entry: `kind`, `pump` (0 = device), `code` (result,
  reason or alarm), `source` (schedule, manual, api, boost, …), `utc`, `local` and the amounts of the kind.

```yaml
triggers:
  - trigger: event
    event_type: lg_aquatic_life_event
    event_data:
      kind: skip
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Dose of pump {{ trigger.event.data.pump }} skipped ({{ trigger.event.data.code }})"
```

## Dashboard cards

The cards are served by the integration (`/lg_aquatic_life_static/lgal-cards.js`) and added to the
dashboard resources automatically (storage mode). In YAML mode add the resource yourself:

```yaml
lovelace:
  resources:
    - url: /lg_aquatic_life_static/lgal-cards.js?v=0.7.3
      type: module
```

All cards have a visual editor and find the doser and its pumps on their own. Colours, surfaces,
buttons and fields come from your Home Assistant theme, and so do the font sizes and weights, the
rounding of corners and the dialog's backdrop (`--ha-font-size-*`, `--ha-font-weight-*`,
`--ha-border-radius-*`): the text size set in the user profile applies to the cards too. The texts
follow the user's language (German or English).

The input fields look like Home Assistant's own and take their fill from `card-background-color`,
as Home Assistant's fields do. A theme with see-through cards can give them a fill of their own:

```yaml
    lgal-input-background-color: "rgba(0, 0, 0, 0.2)"
    lgal-input-background-color-hover: "rgba(0, 0, 0, 0.3)"
```

### Dashboard template

**Settings → Dashboards → Add dashboard → LGAL Doser** creates a dashboard that builds itself: per
doser an overview (containers, history, device) and per pump a **sub page** laid out like the device's own
pump page: on the left the pump's overview (container and every value), schedule, boost and consumption; on the
right manual dosing, calibration and pump settings; the history below. A tap on a container opens the pump's page; the
back arrow returns, as everywhere in Home Assistant. New pumps show up by themselves. To change the
layout, use *Take control* in the dashboard's menu (from then on it is an ordinary dashboard). In YAML:

```yaml
strategy:
  type: custom:lgal-doser
```

### Doser overview — `custom:lgal-doser-card`

One graduated container per pump with the level in %, an ml scale, the amount left, the range in whole
days ("< 1 day" while some is left; yellow/red below the pump's warning and alarm thresholds), an
empty container in red with "Empty · x ml dosed since" (or *skipped* when the pump pauses, then also
a *Paused* chip), today's progress, the next dose (highlighted with a boost share), and small icons
for a running pump, alarms, warnings and boost. A tap opens the pump's page (`navigation_path`);
without one the more-info dialog of the pump's activity. Progress and stop of a dose by hand are on
that page, in the manual dosing card.

The pumps sit side by side as the card's width allows: all in one row (a desktop), else two per row
(a tablet: 2, 2 and 1), and one per row on a phone or in a browser window up to about 500 px.
`max_columns: 4` keeps it at four or fewer, even where all five would fit.

```yaml
type: custom:lgal-doser-card
# device: <doser or pump device id>   # optional; without it the first doser, a pump device shows only that pump
# pumps: [1, 2, 3]                    # optional; default: every fitted pump
# title: Dosing                       # optional; no title by default
# navigation_path: pump-{pump}        # a view of this dashboard ({pump} = pump number) or an absolute path
# max_columns: 4                      # at most this many pumps per row
# show_alerts / show_icons / show_mode / show_scale / show_amount /
# show_days_left / show_today / show_next: true
```

### What a card shows

Every card has a **Display** section in its editor with a switch for each part that can be left out,
all on by default (`show_…: false` in YAML). The parts a card needs to work (amounts, the start and save
buttons, the calibration steps) always stay.

| Card | Switches |
|---|---|
| Overview | max. pumps per row, alarms and warnings, icons, operating mode and *Paused*, ml scale, amount left, range, today, next dose |
| Pump overview | title, alarms and warnings, container, *Refilled* and *Edit*, values: dosing / container / pump |
| Manual dosing | title, speed, dosed today and daily limit, ask before dosing (`confirm`) |
| Consumption | title, daily limit, last run, dosed in total, pump tube (with *Pump tube replaced*), fill, empty |
| Schedule | title, 24 h bar, wizards, weekdays, after a power cut |
| Boost | title, explanation, preview from the device |
| Calibration | title, calibration status |
| Pump settings | title, name, mode, speed, daily limit, container (at an empty container), warning thresholds, calibration reminder, advanced |
| Device | title, restart, LED night mode, lock times, firmware |
| History | title, choice of days, legend |

### Cards for one pump

Each takes `device: <pump device id>` (or the doser plus `pump: 2`); without either they use the
first pump of the first doser. The dashboard template puts them on a page per pump; you can also
arrange them yourself, e.g. in a sub view (`subview: true`) per pump.

| Card | What it does |
|---|---|
| `custom:lgal-doser-pump-card` | **Pump overview**: the container as on the overview card with *Refilled* and *Edit* (container size and content now) below it, as on the device; the pump's alarms and warnings, and every value of the pump in groups (dosing, container, pump); a tap on a line opens the entity. After a refill with an amount since empty it offers to **make it up as a boost** (as the device's web interface does; *Adjust…* fills the boost card). The first card of the pump pages. |
| `custom:lgal-doser-manual-card` | **Manual dosing**: amount, speed, a confirmation before the pump starts, progress and stop. During a lock time with the policy *ask* it asks whether to dose afterwards or anyway; while an empty container pauses the pump, dosing is locked. |
| `custom:lgal-doser-usage-card` | **Consumption**, like the device's *Usage* card: daily limit, last run (what, how much, result), dosed in total, pump tube hours with a wear bar; **fill** and **empty** the tube by holding a button; *Pump tube replaced* (resets the counter, then fill and calibrate). |
| `custom:lgal-doser-schedule-card` | **Dosing schedule**: today's doses on a 24 h bar, the wizards *New schedule…*, *Adjust total amount…* and *Change number of doses…*, a summary, the active weekdays (tap to switch a day on or off) and *Edit…* for the full plan (daily amount spread over N doses or up to 24 single times; daily, weekdays or every N days; behaviour after a power cut). Changes stay a draft until *Save schedule*; the device checks the plan against the daily limit, the lock times and the run time of each dose, and a refusal is shown in the card. |
| `custom:lgal-doser-boost-card` | **Boost**: extra amount over 1–30 days or the next 1–100 doses (days for a plan that runs every day, doses otherwise), with the device's preview of the doses it covers, the share per dose and its end; warns when a single dose would get it all or the daily limit is exceeded; a running boost shows the rest, end and doses left and can be ended. |
| `custom:lgal-doser-calibration-card` | **Calibration wizard**: fill the tube, hold the outlet into a measuring cup, run the target amount, enter what is in the cup, apply or discard. |
| `custom:lgal-doser-pump-settings-card` | **Pump settings**: name, mode (automatic / manual only / off), speed, daily limit, what happens at an empty container (keep dosing / pause), warning and alarm thresholds in days, calibration reminder, and (when their entities are enabled) direction and anti-drip retract. Every change is applied at once. Container size, content and *Refilled* are in the pump overview, the pump tube in the consumption card. |

```yaml
type: custom:lgal-doser-schedule-card
device: <pump device id>              # or the doser plus "pump: 2"
# title: KH schedule
```

Holding *fill* or *empty* starts the run and sends a keep-alive while held; the integration keeps the device's
fast heartbeat. If the browser goes away, the pump stops after 1.5 s at the latest (and the device
itself stops after 500 ms without a heartbeat from Home Assistant).

### Device — `custom:lgal-doser-device-card`

Restart the doser, the status LED's night mode (on/off, from/to, brightness), the
**lock times** (minimum gap between the doses of two pumps, and whether a manual dose during a lock
time is rejected, waits or asks) and the firmware version with a link to the update.

```yaml
type: custom:lgal-doser-device-card
# device: <doser device id>           # optional; without it the first doser
```

### History — `custom:lgal-doser-history-card`

Dosed ml per day and pump as bars or lines (7/14/30/60/90 days to choose). As in Home Assistant's
charts, hovering over or tapping a day shows every pump's amount and doses that day, and a tap on a
name in the legend hides or shows that pump (the scale follows).
The chart is drawn at the card's width: text and height stay the same on a phone and a wide screen.

```yaml
type: custom:lgal-doser-history-card
# device: <doser or pump device id>   # a pump device shows only that pump
# days: 14
# chart: bars                         # or lines
```

## REST/WebSocket or MQTT?

The devices can also publish to an MQTT broker, with *Home Assistant discovery*. That path is for setups
without this integration (or for other systems that read MQTT): the device then appears via the MQTT
integration with its sensors (those of a doser per pump) and, if allowed, a few controls.

This integration does **not** use MQTT. It talks to the device directly, which gives you everything the
device can do (schedules, calibration, boost, lock times, history, firmware updates, cards), works
without a broker and gets errors back as readable messages.

**Use one of the two for Home Assistant.** If you use this integration, switch off *Home Assistant
discovery* in the MQTT settings of the device (or MQTT altogether), otherwise everything shows up twice. MQTT
for other consumers (Node-RED, a logger, …) can stay on.

## Troubleshooting

| Message | Cause |
|---|---|
| *Invalid API key* | key mistyped, deleted on the device, or the device was reset |
| *The API key of Home Assistant may only read this device* | the key has the access *Read only*, but Home Assistant may control the device: enter a key with *Control* under *Reconfigure*, or switch control off under *Configure* |
| *The device has not finished its setup* | run the setup wizard in the device's web interface first |
| *Cannot connect* | wrong address, device offline, or `.local` names are not resolved in your network (use the IP address) |
| *Not an LG Aquatic Life device* / *not supported yet* | the address belongs to another device, or a device type this version does not know |
| *Live connection* off | the device allows four live connections (web UI tabs count); values then come by polling every 10 s |

Diagnostics (⋮ → *Download diagnostics* on the device) contain the device's raw data with key and MAC
removed. Debug logging:

```yaml
logger:
  logs:
    custom_components.lg_aquatic_life: debug
```

## Adding a device type

A device type is chosen by `firmware.project` from `/api/v1/system/info`. A new one needs

1. a coordinator subclass of `LgalCoordinator` (`coordinator.py`) that fills its data from the
   device's endpoints (`meter.py` is the short example); it reads by itself what every device has from its
   core firmware: system info, status LED and firmware update,
2. its entity descriptions in a `ModelEntities` (`meter_entities.py`), next to the ones every device has
   (`core_entities.py`),
3. an entry in `DEVICE_TYPES` (`models.py`), and the texts in `tools/gen_translations.py`.

Config flow, discovery, API key handling, the live connection, translations of device errors,
diagnostics and the platforms are shared.

## Development and tests

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements_test.txt
.venv/bin/python -m pytest tests
```

`requirements_test.txt` pins Home Assistant (through pytest-homeassistant-custom-component), its
frontend for the test bench and pytest-playwright for the browser tests.

The tests start the device mocks of the firmware from sibling checkouts of
[lgal-doser](https://github.com/ssiergl/lgal-doser) (`../lgal-doser` or `../lgal_doser`, or
`LGAL_DOSER_REPO`) and [lgal-meter](https://github.com/ssiergl/lgal-meter) (the same with `meter`) and run
the integration in a real Home Assistant core: setup, child devices, dosing via the live connection,
filling the tube, calibration, schedules, boost, history events, the three kinds of meters, their states,
settings and alarms, translated errors, the config flow and re-authentication, the web interface in the
sidebar; plus consistency checks of translations, icons, actions and the card file.

Translations are generated: edit `tools/gen_translations.py` and run

```bash
python3 tools/gen_translations.py custom_components/lg_aquatic_life/translations
```

`tools/dev_ha.py` starts a complete local test bench: the device mock of the doser and Home Assistant (with
`home-assistant-frontend` installed) in `./config`, onboarded with a test user, the mock doser added
and a dashboard from the dashboard template, at `http://127.0.0.1:8123/lgal-dev` (user `dev`, password
`dev-password`).

### Browser tests

`tests/e2e/` drives the cards in Chromium (Playwright) against that test bench: pumps per row of the
overview at 1400, 1000, 768 and 500 px and with `max_columns`, the display switches of every card
editor, read only (the option `control` off), manual dosing with `confirm: false`, and the way from the
overview to a pump page and back, and the device's web interface in the sidebar.

```bash
.venv/bin/playwright install chromium
.venv/bin/python tools/dev_ha.py   # in a second terminal, until it prints "ready"
.venv/bin/python -m pytest tests/e2e
```

Without pytest-playwright or a running bench they are skipped; `-m "not e2e"` leaves them out.

GitHub Actions run the unit and browser tests on every push, pull request and release, and hassfest
and the HACS check also weekly (`.github/workflows/`). The tests run in a Debian 13 container
(`python:3.14-slim-trixie`) with the device mocks from checkouts of the firmware; *Actions* › *Tests*
› *Run workflow* starts them by hand. There `LGAL_CI=1` turns a missing mock or test bench into an
error instead of skipped tests.
They build their cards on a dashboard of their own (`lgal-e2e`, removed at the end), switch the doser
to read only for a moment and dose 0.1 ml on the mock. `--headed` shows the browser;
`LGAL_E2E_URL`, `LGAL_E2E_USER` and `LGAL_E2E_PASSWORD` point them at another instance.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The LG Aquatic Life name and logo (`custom_components/lg_aquatic_life/brand/`)
identify the brand and are not covered by the license.
