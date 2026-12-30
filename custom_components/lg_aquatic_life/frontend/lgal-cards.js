/*
 * SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Dashboard cards of the LG Aquatic Life integration (plain web components, no build step).
 * Colours, surfaces and controls come from the Home Assistant theme.
 *
 *   type: custom:lgal-doser-card               Overview: one graduated container per pump (level,
 *   device: <doser or pump device id>          ml scale, range, today, next dose). Tapping a pump
 *   pumps: [1, 2]                              opens its page: navigation_path, a view path of this
 *   navigation_path: pump-{pump}               dashboard ("pump-{pump}") or an absolute one
 *   title: Dosing                              ("/lgal-doser/pump-{pump}"); without it the pump's
 *   max_columns: 4                             activity opens in the more-info dialog. Pumps per
 *   show_scale / show_amount / show_days_left / show_today / show_next: true
 *                                              row: as many as fit, at most max_columns.
 *
 *   One card per task, for one pump (device: the pump device, or the doser plus "pump: 2";
 *   without either the first pump of the first doser):
 *   type: custom:lgal-doser-pump-card          everything about the pump: container (refilled, edit) and every value
 *   type: custom:lgal-doser-manual-card        manual dose (amount, speed)
 *   type: custom:lgal-doser-schedule-card      dosing schedule: 24 h bar, wizards, editor, days
 *   type: custom:lgal-doser-boost-card         boost over days or doses, with the device's preview
 *   type: custom:lgal-doser-calibration-card   calibration wizard
 *   type: custom:lgal-doser-usage-card         consumption: limit, last run, total, pump tube; fill / empty by holding
 *   type: custom:lgal-doser-pump-settings-card name, mode, speed, limit, empty container, thresholds, …
 *   type: custom:lgal-doser-device-card        (doser) LED night mode, lock times, restart, firmware
 *   type: custom:lgal-doser-history-card       dosed ml per day and pump (7 to 90 days)
 *
 *   Dashboard template (Settings > Dashboards > Add dashboard > "LGAL Doser"):
 *   strategy: { type: custom:lgal-doser }      an overview per doser and a sub page per pump
 *
 * Every card: show_<part>: false leaves a part out (the editor's "Display" section; all on by default).
 *
 * The cards find the entities through the entity registry (platform + translation key), so renamed
 * entity ids keep working. Actions go through the integration's actions (lg_aquatic_life.*) and the
 * entities' own actions (number.set_value, select.select_option, …).
 */

(() => {
const DOMAIN = "lg_aquatic_life";
const VERSION = "0.7.2";
const TIERS = ["slow", "medium", "fast"];
const MODES = ["auto", "manual_only", "disabled"];
const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const MIN_DOSE = 0.02;
// runs the device starts by itself: shown in the overview, not in the cards that start runs by hand
const AUTO_TRIGGERS = ["schedule", "boost"];
const MAX_TIMES = 24;
const MAX_SPREAD = 96;
const FIELDS = new Set(["INPUT", "SELECT", "TEXTAREA"]);
const SERIES = ["#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#a463f2"]; // used when the theme has no graph colours
let LOCALE;

// -- texts -------------------------------------------------------------------------------------

const TEXTS = {
  en: {
    pump: "Pump {n}", none: "No LGAL Doser found. Add it with the LG Aquatic Life integration.",
    choosePump: "Choose a pump in the card settings.", unavailable: "unavailable", done: "Done.", saved: "Saved.",
    cancel: "Cancel", close: "Close", apply: "Apply", ml: "ml", min: "min", stop: "Stop",
    // overview
    lastsDays: "lasts {n} days", lastsDay1: "lasts 1 day", lastsLess: "lasts < 1 day", today: "today {done} / {target} ml", next: "next: {when}", noNext: "no dose planned",
    notTracked: "container not tracked", liveDown: "Live connection lost", supply_problem: "24 V supply missing or too low",
    clock_problem: "Clock not set", eeprom_fault: "Memory of the clock module does not answer", boostOn: "Boost running",
    auto: "Automatic", manual_only: "Manual only", disabled: "Off",
    dosing: "Dosing", priming: "Filling", draining: "Emptying", calibrating: "Calibration run", paused: "Paused",
    driver_fault: "Driver fault in the last run", motor_open: "Motor not connected in the last run", daily_limit_reached: "Daily limit reached",
    doseFailed: "Dose failed: {reason}",
    container_empty: "Container empty", emptyPaused: "Container empty – the pump pauses until it is refilled",
    container_low: "Container almost empty", container_warning: "Container running low",
    emptyShort: "Empty", sinceContinue: "Empty · {ml} ml dosed since", sincePause: "Empty · {ml} ml skipped since",
    doses1: "1 dose", dosesN: "{n} doses",
    calibration_due: "Calibrate again", tube_worn: "Pump tube worn", skipped: "{n} dose(s) skipped today",
    openPump: "Open {name}",
    // manual
    manualTitle: "Manual dosing", amount: "Amount", speed: "Speed", slow: "Slow", medium: "Medium", fast: "Fast",
    doseBtn: "Dose…", confirmTitle: "Start manual dosing?", confirmText: "Dose {ml} ml at {speed} speed. The pump starts right away.",
    start: "Start", runningDose: "Dosing: {done} of {target} ml", runningPrime: "Filling the tube …",
    runningCal: "Calibration run: {done} of {target} ml", queued: "A manual dose waits for the end of a lock time.",
    pumpOff: "The pump is off (mode). Set it to automatic or manual only to dose.",
    usedToday: "Dosed today {used} ml", limit: "daily limit {limit} ml",
    primeTitle: "Fill the tube", primeBtn: "Hold to fill", primeHint: "Runs while you hold the button (at most 60 s).",
    drainTitle: "Empty the tube", drainBtn: "Hold to empty", runningDrain: "Emptying the tube …",
    drainHint: "Runs backwards into the container while you hold the button. Take the tube end out of the aquarium first.",
    askTitle: "Lock time running", askUntil: "The lock time to {p} runs until {at}.",
    askRunning: "{p} is still dosing; the lock time starts when it ends.", askWait: "Dose at {at}",
    askAfter: "Dose afterwards", askOver: "Dose anyway",
    invalidAmount: "Amount: at least 0.02 ml",
    // schedule
    scheduleTitle: "Dosing schedule", unsaved: "Unsaved changes", wizardNew: "New schedule…", wizardTotal: "Adjust total amount…",
    wizardCount: "Change number of doses…", edit: "Edit…", activeOn: "Active on", reload: "Reload", saveSchedule: "Save schedule",
    wd: ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"], doseOne: "dose", doseMany: "doses", dailyTotal: "Total per day",
    summaryNone: "No schedule – the pump only doses by hand.", summaryEmpty: "The schedule is not complete yet.",
    varied: "varying amounts ({a}–{b} ml)", each: "{ml} ml each", everyN: "every {n} days from {date}", daily: "daily",
    afterPowerCut: "After a power cut", skip_missed: "skip missed doses", catch_up_window: "catch up within {n} min",
    skipMissedLong: "Skip missed doses", catchUpLong: "Catch up", catchUpWithin: "Catch up within",
    editTitle: "Edit schedule", kind: "Kind", kindSpread: "Spread a daily amount", kindTimes: "Single times", kindNone: "No schedule",
    dailyAmount: "Daily amount", doseCount: "Number of doses", firstDose: "First dose", lastDose: "Last dose",
    addDose: "Add dose", remove: "Remove", days: "Days", daysDaily: "Daily", daysWeekdays: "Weekdays", daysInterval: "Every N days",
    every: "Every", daysUnit: "days", from: "from", doneBtn: "Done",
    newTitle: "New schedule", newHint: "Spreads the total amount evenly. Without an end time the doses are spread over the whole day.",
    totalAmount: "Total amount", startTime: "Start time", useEnd: "Spread up to an end time", endTime: "End time",
    totalTitle: "Adjust total daily amount", totalHint: "Scales every dose so the total matches; times and count stay.",
    currentTotal: "Current total", newTotal: "New total",
    countTitle: "Change number of doses", countHint: "Spreads the doses evenly again; the total amount stays.",
    splitEven: "= {n}× {ml} ml", splitMixed: "= {a}× {ma} ml + {b}× {mb} ml",
    pCount: "Number of doses: 1–{max}", pTime: "Invalid time", pEnd: "The last dose must be after the first",
    pAmount: "At least 0.02 ml per dose", pDup: "Two doses at the same time", pWeekdays: "Choose at least one weekday",
    pEvery: "Every 1–30 days", pAnchor: "Invalid start date", pCatch: "Catch up: 1–1440 min", needsDoses: "Add a dose first.",
    todayBar: "Today on the device: {ml} ml", draftBar: "Draft: {ml} ml per day",
    // boost
    boostTitle: "Boost", boostRunning: "Boost running: {rest} of {total} ml left", boostEnd: "ends {when}",
    boostDosesLeft: "{n} doses left, ≈ {ml} ml extra each", boostToday: "{ml} ml of it today", boostPaused: "Paused – the pump is not on automatic.",
    endBoost: "End boost", boostAmount: "Extra amount", spreadOver: "Spread over", byDays: "Days", byDoses: "Doses",
    perDayPrev: "≈ {ml} ml extra per day", perDosePrev: "≈ {ml} ml extra per dose", startBoost: "Start boost",
    boostNoSchedule: "A boost needs a schedule.", boostNotAuto: "The pump is not on automatic – no boost possible.",
    boostCount: "Days: 1–30, doses: 1–100",
    boostHintDays: "Spread evenly over all scheduled doses from now for the chosen days (days × 24 h); ends by itself.",
    boostHintDoses: "Spread evenly over the next scheduled doses; ends with the last of them.",
    boostPerN: "{n} doses until {end} · ≈ {ml} ml extra per dose", boostOne: "Only one dose until {end} – it gets all {ml} ml extra.",
    boostPerUntil: "≈ {ml} ml extra per dose · until {end}", boostNoSlots: "No scheduled doses in this period.",
    boostLimit: "With the boost up to about {p} ml on one day – more than the daily limit of {l} ml. Doses above the limit are skipped.",
    boostWait: "Starts with the next scheduled dose.",
    // calibration
    calTitle: "Calibration", calOk: "Calibrated on {when}", calNever: "Not calibrated yet", calDue: "Calibration due.",
    calTube: "New tube – please calibrate again.", calStep1: "Fill the tube", calStep2: "Put the outlet into a measuring cup",
    calStep3: "Run the calibration", calTarget: "Target amount", calStart: "Start calibration run",
    calMeasuredQ: "How much is in the measuring cup?", calMeasured: "Measured", calApply: "Apply", calDiscard: "Discard",
    calRate: "{v} ml per revolution",
    // consumption (like the device's own "Usage" card)
    usageTitle: "Consumption", lastRun: "Last run", totalDosed: "Dosed in total", lastNone: "–",
    run_dosing: "Dose", run_priming: "Fill", run_calibrating: "Calibration", run_draining: "Empty", run_motor_open: "Motor not connected",
    holdHint: "Runs while you hold the button (at most 60 s). To empty, take the tube end out of the aquarium first.",
    tubeReset: "Pump tube replaced", tubeResetOk: "Pump tube counter reset – please fill and calibrate again.",
    // container in the overview
    refillBtn: "Refilled", editContainer: "Edit", containerEditTitle: "Container", contentNow: "Content now", save: "Save",
    pContainer: "The content cannot be larger than the container.",
    // settings
    settingsTitle: "Pump settings", name: "Name", mode: "Mode", dailyLimit: "Daily limit", zeroOff: "0 = off",
    container: "Container", capacity: "Size", capacityHint: "0 = do not track", content: "Content", refilled: "Refilled",
    warnDays: "Warning below", lowDays: "Alarm below", daysRange: "days of range", zeroDefault: "0 = default ({n})", zeroDefaultOnly: "0 = default",
    remind: "Calibration reminder", remindOff: "Off", months: "{n} months", tube: "Pump tube", tubeHours: "{h} of {limit} h",
    tubeReplaced: "Pump tube replaced…", tubeConfirm: "Reset the pump tube counter? A new pump tube delivers a little differently: fill the tube afterwards and calibrate the pump again.",
    onEmpty: "When the container is empty", continue: "Keep dosing", pause: "Pause",
    onEmptyHint_continue: "The content is only calculated, there may be some left. What is dosed from then on is counted and can be made up after refilling.",
    onEmptyHint_pause: "No dose runs until the container is refilled, neither scheduled nor manual. The skipped amount is counted and can be made up after refilling.",
    cuTitle: "Make up the missing amount?",
    cuText_continue: "Since the container was empty, the pump has dosed {ml} ml ({doses}). If it really was empty, this amount is missing in the aquarium.",
    cuText_pause: "While the container was empty, the pump skipped {doses} with {ml} ml. This amount is missing in the aquarium.",
    cuPlan: "As a boost: {total} ml over {d} days, ≈ {ml} ml per day on top of the scheduled doses.",
    cuPlan1: "As a boost: {total} ml within the next 24 hours, on top of the scheduled doses.",
    cuDoses: "As a boost: {total} ml over the next {n} scheduled doses, ≈ {ml} ml on top of each.",
    cuDose1: "As a boost: {total} ml on top of the next scheduled dose.",
    cuBoost: "The running boost is replaced, its remaining {ml} ml are included.",
    cuOk: "Make up", cuAdjust: "Adjust…", cuNo: "Do not make up", cuStarted: "Container set to full · the missing amount is made up as a boost",
    cuNoPlan: "Since it was empty: {ml} ml ({doses}). Without a running schedule there is no boost – dose by hand if needed.",
    refilledOk: "Container set to full.",
    advanced: "Advanced", direction: "Direction", cw: "Clockwise", ccw: "Counter-clockwise", retract: "Anti-drip retract",
    off: "Off", global: "Default", own: "Own value", retractRev: "Revolutions", confirm: "Confirm",
    // device
    deviceTitle: "Doser", ledNight: "Status LED night mode", ledNightRow: "Night mode", ledFrom: "From", ledTo: "To", brightness: "Brightness",
    locks: "Lock times", locksHint: "Minimum gap between the doses of two pumps.", manualInLock: "Manual dose during a lock time",
    reject: "Reject", queue: "Wait", ask: "Ask", addRule: "Add rule", gap: "gap", saveLocks: "Save lock times", noRules: "No rules.",
    pSamePump: "Choose two different pumps", pGap: "Gap: 1–1440 min",
    lockHint_reject: "The dose is refused with a note when it may start.",
    lockHint_queue: "The dose waits and starts by itself once the lock time has passed.",
    lockHint_ask: "These cards ask whether to wait or to dose anyway. An automation's dose is refused unless it sets \"During a lock time\".",
    firmware: "Firmware", installed: "Installed {v}", latest: "available {v}", upToDate: "up to date", details: "Details…",
    restart: "Restart…", restartConfirm: "Restart the doser now? Running doses stop.", on: "On",
    // history
    history: "History", noData: "No data yet.", todayShort: "today", soFar: "so far", showHidePump: "Show or hide {name}",
    infoTitle: "Overview", grpDosing: "Dosing", grpContainer: "Container", grpPump: "Pump", lessDay: "< 1 day", day1: "1 day", daysN: "{n} days", limitOff: "off",
    readOnly: "Read only: Home Assistant may not control this doser. Allow it under Settings → Devices & services → LG Aquatic Life → Configure.",
    // card editor
    cfg_device: "Pump (or the doser plus a pump number)", cfg_pump: "Pump number (with the doser)", cfg_title: "Title",
    cfg_doser: "Doser (optional; a pump device shows only that pump)", cfg_doserOnly: "Doser (optional)", cfg_doserOrPump: "Doser or pump (optional)",
    cfg_days: "Days", cfg_chart: "Chart", chartBars: "Bars", chartLines: "Lines", cfg_navigation_path: "Pump page on tap (view path, {pump} = pump number; empty = more info)",
    cfg_display: "Display", cfg_max_columns: "At most this many pumps per row (empty = as many as fit)",
    cfg_show_title: "Title", cfg_show_alerts: "Alarms and warnings", cfg_show_icons: "Alarm, warning and boost icons",
    cfg_show_mode: "Operating mode and \"Paused\"", cfg_show_controls: "Restart", cfg_show_scale: "ml scale",
    cfg_show_amount: "Amount left", cfg_show_days_left: "Range in days", cfg_show_today: "Today's progress", cfg_show_next: "Next dose",
    cfg_show_container: "Container", cfg_show_dosing_values: "Values: dosing", cfg_show_container_values: "Values: container",
    cfg_show_pump_values: "Values: pump", cfg_show_speed: "Speed", cfg_show_usage: "Dosed today and daily limit",
    cfg_show_prime: "Fill the tube", cfg_show_drain: "Empty the tube", cfg_confirm: "Ask before dosing",
    cfg_show_bar: "24 h bar", cfg_show_wizards: "Wizards", cfg_show_days: "Weekdays", cfg_show_power_loss: "After a power cut",
    cfg_show_hint: "Explanation", cfg_show_preview: "Preview from the device", cfg_show_status: "Calibration status",
    cfg_show_name: "Name", cfg_show_limit: "Daily limit", cfg_show_thresholds: "Warning thresholds (days)",
    cfg_show_reminder: "Calibration reminder", cfg_show_tube: "Pump tube", cfg_show_advanced: "Advanced (direction, retract)",
    cfg_show_led: "LED night mode", cfg_show_locks: "Lock times", cfg_show_firmware: "Firmware",
    cfg_show_range: "Choice of days", cfg_show_legend: "Legend",
    cfg_show_last: "Last run", cfg_show_total: "Dosed in total", cfg_show_refill: "Refilled and Edit",
  },
  de: {
    pump: "Pumpe {n}", none: "Kein LGAL Doser gefunden. Füge ihn mit der Integration LG Aquatic Life hinzu.",
    choosePump: "Wähle in den Karteneinstellungen eine Pumpe.", unavailable: "nicht verfügbar", done: "Erledigt.", saved: "Gespeichert.",
    cancel: "Abbrechen", close: "Schließen", apply: "Übernehmen", ml: "ml", min: "min", stop: "Stopp",
    lastsDays: "reicht noch {n} Tage", lastsDay1: "reicht noch 1 Tag", lastsLess: "reicht noch < 1 Tag", today: "heute {done} / {target} ml", next: "nächste: {when}", noNext: "keine Dosis geplant",
    notTracked: "Behälter nicht verfolgt", liveDown: "Live-Verbindung getrennt", supply_problem: "24-V-Versorgung fehlt oder zu niedrig",
    clock_problem: "Uhrzeit nicht gestellt", eeprom_fault: "Speicher des Uhrenmoduls antwortet nicht", boostOn: "Boost läuft",
    auto: "Automatisch", manual_only: "Nur manuell", disabled: "Aus",
    dosing: "Dosiert", priming: "Füllt", draining: "Leert", calibrating: "Kalibrierlauf", paused: "Pausiert",
    driver_fault: "Treiberfehler im letzten Lauf", motor_open: "Motor im letzten Lauf nicht angeschlossen", daily_limit_reached: "Tageslimit erreicht",
    doseFailed: "Dosis ausgefallen: {reason}",
    container_empty: "Behälter leer", emptyPaused: "Behälter leer – die Pumpe pausiert, bis er aufgefüllt ist",
    container_low: "Behälter fast leer", container_warning: "Behälter wird knapp",
    emptyShort: "Leer", sinceContinue: "Leer · seitdem {ml} ml dosiert", sincePause: "Leer · seitdem {ml} ml ausgelassen",
    doses1: "1 Dosis", dosesN: "{n} Dosen",
    calibration_due: "Neu kalibrieren", tube_worn: "Pumpenschlauch verschlissen", skipped: "{n} Dosis/Dosen heute übersprungen",
    openPump: "{name} öffnen",
    manualTitle: "Manuelle Dosierung", amount: "Menge", speed: "Geschwindigkeit", slow: "Langsam", medium: "Mittel", fast: "Schnell",
    doseBtn: "Dosieren…", confirmTitle: "Manuelle Dosierung starten?", confirmText: "{ml} ml mit Geschwindigkeit „{speed}“ dosieren. Die Pumpe startet sofort.",
    start: "Starten", runningDose: "Dosiert: {done} von {target} ml", runningPrime: "Schlauch wird gefüllt …",
    runningCal: "Kalibrierlauf: {done} von {target} ml", queued: "Eine manuelle Dosis wartet auf das Ende einer Sperrzeit.",
    pumpOff: "Die Pumpe ist aus (Betriebsart). Zum Dosieren auf Automatisch oder Nur manuell stellen.",
    usedToday: "Heute dosiert {used} ml", limit: "Tageslimit {limit} ml",
    primeTitle: "Schlauch füllen", primeBtn: "Halten zum Füllen", primeHint: "Läuft, solange du die Taste hältst (höchstens 60 s).",
    drainTitle: "Schlauch leeren", drainBtn: "Halten zum Leeren", runningDrain: "Schlauch wird geleert …",
    drainHint: "Läuft rückwärts in den Behälter, solange du die Taste hältst. Vorher das Schlauchende aus dem Aquarium nehmen.",
    askTitle: "Sperrzeit läuft", askUntil: "Die Sperrzeit zu {p} läuft bis {at}.",
    askRunning: "{p} dosiert gerade; die Sperrzeit beginnt, wenn die Dosis endet.", askWait: "Ab {at} dosieren",
    askAfter: "Danach dosieren", askOver: "Trotzdem dosieren",
    invalidAmount: "Menge: mindestens 0,02 ml",
    scheduleTitle: "Dosierplan", unsaved: "Ungespeicherte Änderungen", wizardNew: "Neuer Zeitplan…", wizardTotal: "Gesamtmenge anpassen…",
    wizardCount: "Anzahl Dosierungen ändern…", edit: "Bearbeiten…", activeOn: "Aktiv an", reload: "Neu laden", saveSchedule: "Plan speichern",
    wd: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], doseOne: "Dosierung", doseMany: "Dosierungen", dailyTotal: "Gesamt pro Tag",
    summaryNone: "Kein Zeitplan – die Pumpe dosiert nur von Hand.", summaryEmpty: "Der Zeitplan ist noch nicht vollständig.",
    varied: "unterschiedliche Mengen ({a}–{b} ml)", each: "je {ml} ml", everyN: "alle {n} Tage ab {date}", daily: "täglich",
    afterPowerCut: "Nach Stromausfall", skip_missed: "verpasste Dosen auslassen", catch_up_window: "innerhalb von {n} min nachholen",
    skipMissedLong: "Verpasste auslassen", catchUpLong: "Nachholen", catchUpWithin: "Nachholen innerhalb",
    editTitle: "Zeitplan bearbeiten", kind: "Art", kindSpread: "Tagesmenge verteilen", kindTimes: "Einzelzeiten", kindNone: "Kein Plan",
    dailyAmount: "Tagesmenge", doseCount: "Anzahl Dosierungen", firstDose: "Erste Dosis", lastDose: "Letzte Dosis",
    addDose: "Dosierung hinzufügen", remove: "Entfernen", days: "Tage", daysDaily: "Täglich", daysWeekdays: "Wochentage", daysInterval: "Alle N Tage",
    every: "Alle", daysUnit: "Tage", from: "ab", doneBtn: "Fertig",
    newTitle: "Neuen Zeitplan erstellen", newHint: "Verteilt die Gesamtmenge gleichmäßig. Ohne Endzeit werden die Dosierungen über den ganzen Tag verteilt.",
    totalAmount: "Gesamtmenge", startTime: "Startzeit", useEnd: "Bis zu einer Endzeit verteilen", endTime: "Endzeit",
    totalTitle: "Gesamte Tagesmenge anpassen", totalHint: "Skaliert jede Dosis, sodass die Summe passt – Uhrzeiten und Anzahl bleiben.",
    currentTotal: "Aktuelle Gesamtmenge", newTotal: "Neue Gesamtmenge",
    countTitle: "Anzahl der Dosierungen ändern", countHint: "Verteilt die Dosierungen gleichmäßig neu, die Gesamtmenge bleibt gleich.",
    splitEven: "= {n}× {ml} ml", splitMixed: "= {a}× {ma} ml + {b}× {mb} ml",
    pCount: "Anzahl Dosierungen: 1–{max}", pTime: "Ungültige Uhrzeit", pEnd: "Die letzte Dosis muss nach der ersten liegen",
    pAmount: "Mindestens 0,02 ml pro Dosis", pDup: "Zwei Dosierungen zur selben Uhrzeit", pWeekdays: "Mindestens einen Wochentag wählen",
    pEvery: "Alle 1–30 Tage", pAnchor: "Ungültiges Startdatum", pCatch: "Nachholen: 1–1440 min", needsDoses: "Zuerst eine Dosierung anlegen.",
    todayBar: "Heute am Gerät: {ml} ml", draftBar: "Entwurf: {ml} ml pro Tag",
    boostTitle: "Boost", boostRunning: "Boost läuft: noch {rest} von {total} ml", boostEnd: "endet {when}",
    boostDosesLeft: "noch {n} Dosen, je ≈ {ml} ml extra", boostToday: "davon heute {ml} ml", boostPaused: "Pausiert – die Pumpe steht nicht auf Automatisch.",
    endBoost: "Boost beenden", boostAmount: "Zusatzmenge", spreadOver: "Verteilen über", byDays: "Tage", byDoses: "Dosierungen",
    perDayPrev: "≈ {ml} ml extra pro Tag", perDosePrev: "≈ {ml} ml extra pro Dosis", startBoost: "Boost starten",
    boostNoSchedule: "Ein Boost braucht einen Zeitplan.", boostNotAuto: "Die Pumpe steht nicht auf Automatisch – kein Boost möglich.",
    boostCount: "Tage: 1–30, Dosierungen: 1–100",
    boostHintDays: "Wird gleichmäßig auf alle geplanten Dosen ab jetzt für die gewählten Tage (Tage × 24 h) verteilt und endet von selbst.",
    boostHintDoses: "Wird gleichmäßig auf die nächsten geplanten Dosen verteilt und endet mit der letzten davon.",
    boostPerN: "{n} Dosen bis {end} · ≈ {ml} ml zusätzlich je Dosis", boostOne: "Nur eine Dosis bis {end} – sie bekommt die ganzen {ml} ml zusätzlich.",
    boostPerUntil: "≈ {ml} ml zusätzlich je Dosis · bis {end}", boostNoSlots: "In diesem Zeitraum ist keine Dosis geplant.",
    boostLimit: "Mit Boost bis zu etwa {p} ml an einem Tag – mehr als das Tageslimit von {l} ml. Dosen über dem Limit werden ausgelassen.",
    boostWait: "Beginnt mit der nächsten geplanten Dosis.",
    calTitle: "Kalibrierung", calOk: "Kalibriert am {when}", calNever: "Noch nicht kalibriert", calDue: "Kalibrierung fällig.",
    calTube: "Neuer Schlauch – bitte neu kalibrieren.", calStep1: "Schlauch füllen", calStep2: "Auslass in einen Messbecher halten",
    calStep3: "Kalibrierlauf starten", calTarget: "Zielmenge", calStart: "Kalibrierlauf starten",
    calMeasuredQ: "Wie viel ist im Messbecher?", calMeasured: "Gemessen", calApply: "Übernehmen", calDiscard: "Verwerfen",
    calRate: "{v} ml pro Umdrehung",
    usageTitle: "Verbrauch", lastRun: "Letzter Lauf", totalDosed: "Insgesamt dosiert", lastNone: "–",
    run_dosing: "Dosis", run_priming: "Füllen", run_calibrating: "Kalibrierung", run_draining: "Leeren", run_motor_open: "Motor nicht angeschlossen",
    holdHint: "Läuft, solange du die Taste hältst (höchstens 60 s). Zum Leeren vorher das Schlauchende aus dem Aquarium nehmen.",
    tubeReset: "Pumpenschlauch getauscht", tubeResetOk: "Pumpenschlauch-Zähler zurückgesetzt – bitte füllen und neu kalibrieren.",
    refillBtn: "Nachgefüllt", editContainer: "Ändern", containerEditTitle: "Behälter", contentNow: "Inhalt jetzt", save: "Speichern",
    pContainer: "Der Inhalt kann nicht größer sein als der Behälter.",
    settingsTitle: "Pumpeneinstellungen", name: "Name", mode: "Betriebsart", dailyLimit: "Tageslimit", zeroOff: "0 = aus",
    container: "Behälter", capacity: "Größe", capacityHint: "0 = nicht verfolgen", content: "Inhalt", refilled: "Aufgefüllt",
    warnDays: "Warnung unter", lowDays: "Alarm unter", daysRange: "Tage Reichweite", zeroDefault: "0 = Standard ({n})", zeroDefaultOnly: "0 = Standard",
    remind: "Kalibrier-Erinnerung", remindOff: "Aus", months: "{n} Monate", tube: "Pumpenschlauch", tubeHours: "{h} von {limit} h",
    tubeReplaced: "Pumpenschlauch getauscht…", tubeConfirm: "Den Pumpenschlauch-Zähler zurücksetzen? Ein neuer Pumpenschlauch fördert etwas anders: den Schlauch danach füllen und die Pumpe neu kalibrieren.",
    onEmpty: "Bei leerem Behälter", continue: "Weiter dosieren", pause: "Pausieren",
    onEmptyHint_continue: "Der Inhalt ist nur berechnet, es kann noch etwas drin sein. Was ab dann dosiert wird, wird gezählt und kann nach dem Auffüllen nachgeholt werden.",
    onEmptyHint_pause: "Bis der Behälter aufgefüllt ist, läuft keine Dosis, weder geplant noch von Hand. Die ausgelassene Menge wird gezählt und kann nach dem Auffüllen nachgeholt werden.",
    cuTitle: "Fehlende Menge nachholen?",
    cuText_continue: "Seit der Behälter leer war, hat die Pumpe {ml} ml dosiert ({doses}). War er wirklich leer, fehlt diese Menge im Aquarium.",
    cuText_pause: "Während der Behälter leer war, hat die Pumpe {doses} mit {ml} ml ausgelassen. Diese Menge fehlt im Aquarium.",
    cuPlan: "Als Boost: {total} ml über {d} Tage, ≈ {ml} ml pro Tag zusätzlich zu den geplanten Dosen.",
    cuPlan1: "Als Boost: {total} ml innerhalb der nächsten 24 Stunden, zusätzlich zu den geplanten Dosen.",
    cuDoses: "Als Boost: {total} ml über die nächsten {n} geplanten Dosen, ≈ {ml} ml zusätzlich zu jeder.",
    cuDose1: "Als Boost: {total} ml zusätzlich zur nächsten geplanten Dosis.",
    cuBoost: "Der laufende Boost wird ersetzt, seine restlichen {ml} ml sind eingerechnet.",
    cuOk: "Nachholen", cuAdjust: "Anpassen…", cuNo: "Nicht nachholen", cuStarted: "Behälter auf voll gesetzt · die fehlende Menge wird als Boost nachgeholt",
    cuNoPlan: "Seit er leer war: {ml} ml ({doses}). Ohne laufenden Zeitplan gibt es keinen Boost – bei Bedarf von Hand dosieren.",
    refilledOk: "Behälter auf voll gesetzt.",
    advanced: "Erweitert", direction: "Drehrichtung", cw: "Im Uhrzeigersinn", ccw: "Gegen den Uhrzeigersinn", retract: "Rückzug gegen Nachtropfen",
    off: "Aus", global: "Standard", own: "Eigener Wert", retractRev: "Umdrehungen", confirm: "Bestätigen",
    deviceTitle: "Doser", ledNight: "Nachtmodus der Status-LED", ledNightRow: "Nachtmodus", ledFrom: "Von", ledTo: "Bis", brightness: "Helligkeit",
    locks: "Sperrzeiten", locksHint: "Mindestabstand zwischen den Dosierungen zweier Pumpen.", manualInLock: "Manuelle Dosis in einer Sperrzeit",
    reject: "Ablehnen", queue: "Warten", ask: "Nachfragen", addRule: "Regel hinzufügen", gap: "Abstand", saveLocks: "Sperrzeiten speichern", noRules: "Keine Regeln.",
    pSamePump: "Zwei verschiedene Pumpen wählen", pGap: "Abstand: 1–1440 min",
    lockHint_reject: "Die Dosis wird abgelehnt, mit Hinweis, ab wann sie möglich ist.",
    lockHint_queue: "Die Dosis wartet und startet von selbst, sobald die Sperrzeit vorbei ist.",
    lockHint_ask: "Diese Karten fragen, ob gewartet oder trotzdem dosiert wird. Die Dosis einer Automation wird abgelehnt, wenn sie „Während einer Sperrzeit“ nicht setzt.",
    firmware: "Firmware", installed: "Installiert {v}", latest: "verfügbar {v}", upToDate: "aktuell", details: "Details…",
    restart: "Neu starten…", restartConfirm: "Den Doser jetzt neu starten? Laufende Dosierungen stoppen.", on: "An",
    history: "Historie", noData: "Noch keine Daten.", todayShort: "heute", soFar: "bisher", showHidePump: "{name} ein- oder ausblenden",
    infoTitle: "Übersicht", grpDosing: "Dosierung", grpContainer: "Behälter", grpPump: "Pumpe", lessDay: "< 1 Tag", day1: "1 Tag", daysN: "{n} Tage", limitOff: "aus",
    readOnly: "Nur lesen: Home Assistant darf diesen Doser nicht steuern. Erlauben unter Einstellungen → Geräte & Dienste → LG Aquatic Life → Konfigurieren.",
    cfg_device: "Pumpe (oder der Doser plus Pumpennummer)", cfg_pump: "Pumpennummer (beim Doser)", cfg_title: "Titel",
    cfg_doser: "Doser (optional; ein Pumpengerät zeigt nur diese Pumpe)", cfg_doserOnly: "Doser (optional)", cfg_doserOrPump: "Doser oder Pumpe (optional)",
    cfg_days: "Tage", cfg_chart: "Diagramm", chartBars: "Balken", chartLines: "Linien", cfg_navigation_path: "Pumpenseite beim Tippen (Ansichtspfad, {pump} = Pumpennummer; leer = Mehr-Info)",
    cfg_display: "Anzeige", cfg_max_columns: "Höchstens so viele Pumpen je Reihe (leer = so viele wie passen)",
    cfg_show_title: "Titel", cfg_show_alerts: "Alarme und Warnungen", cfg_show_icons: "Symbole für Alarm, Warnung und Boost",
    cfg_show_mode: "Betriebsart und „Pausiert“", cfg_show_controls: "Neustart", cfg_show_scale: "ml-Skala",
    cfg_show_amount: "Restmenge", cfg_show_days_left: "Reichweite in Tagen", cfg_show_today: "Fortschritt heute", cfg_show_next: "Nächste Dosis",
    cfg_show_container: "Behälter", cfg_show_dosing_values: "Werte: Dosierung", cfg_show_container_values: "Werte: Behälter",
    cfg_show_pump_values: "Werte: Pumpe", cfg_show_speed: "Geschwindigkeit", cfg_show_usage: "Heute dosiert und Tageslimit",
    cfg_show_prime: "Schlauch füllen", cfg_show_drain: "Schlauch leeren", cfg_confirm: "Vor dem Dosieren nachfragen",
    cfg_show_bar: "24-h-Balken", cfg_show_wizards: "Assistenten", cfg_show_days: "Wochentage", cfg_show_power_loss: "Nach Stromausfall",
    cfg_show_hint: "Erklärung", cfg_show_preview: "Vorschau vom Gerät", cfg_show_status: "Kalibrierstatus",
    cfg_show_name: "Name", cfg_show_limit: "Tageslimit", cfg_show_thresholds: "Warnschwellen (Tage)",
    cfg_show_reminder: "Kalibrier-Erinnerung", cfg_show_tube: "Pumpenschlauch", cfg_show_advanced: "Erweitert (Drehrichtung, Rückzug)",
    cfg_show_led: "LED-Nachtmodus", cfg_show_locks: "Sperrzeiten", cfg_show_firmware: "Firmware",
    cfg_show_range: "Auswahl der Tage", cfg_show_legend: "Legende",
    cfg_show_last: "Letzter Lauf", cfg_show_total: "Insgesamt dosiert", cfg_show_refill: "Nachgefüllt und Ändern",
  },
};

const langOf = (hass) => ((hass && ((hass.locale && hass.locale.language) || hass.language)) || "en").startsWith("de") ? "de" : "en";
function t(hass, key, vars) {
  const table = TEXTS[langOf(hass)];
  let s = key in table ? table[key] : key in TEXTS.en ? TEXTS.en[key] : key;
  if (vars && typeof s === "string") for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, v);
  return s;
}

// -- card editor -------------------------------------------------------------------------------

/**
 * The visual editor of a card: its fields, then "Display" with a switch for each part of the card
 * that can be hidden (all on by default). Labels in the user's language.
 */
function cardForm(fields, display, labels = {}) {
  const tr = (k) => t(LOCALE ? { locale: { language: LOCALE } } : null, k);
  const schema = [...fields];
  if (display.length) {
    schema.push({ name: "display", type: "expandable", flatten: true, title: tr("cfg_display"),
      schema: display.map((k) => (typeof k === "string" ? { name: k, default: true, selector: { boolean: {} } } : k)) });
  }
  return { schema, computeLabel: (s) => tr(`cfg_${labels[s.name] || s.name}`) };
}

// -- small helpers -----------------------------------------------------------------------------

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => { const n = parseFloat(v); return Number.isFinite(n) ? n : null; };
const parse = (v) => num(String(v ?? "").trim().replace(",", "."));
const fmt = (v, max = 2, min = 0) => (v === null || v === undefined || !Number.isFinite(Number(v)) ? "–"
  : Number(v).toLocaleString(LOCALE, { maximumFractionDigits: max, minimumFractionDigits: min }));
const round2 = (v) => Math.round(v * 100) / 100;
const localDate = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const validTime = (s) => /^([01]\d|2[0-3]):[0-5]\d$/.test(s || "");
const hm = (s) => { const [h, m] = String(s || "0:0").split(":").map(Number); return h * 60 + m; };
const hmText = (min) => { const w = ((Math.round(min) % 1440) + 1440) % 1440; return `${String(Math.floor(w / 60)).padStart(2, "0")}:${String(w % 60).padStart(2, "0")}`; };
const seriesColor = (n) => `var(--graph-color-${n}, ${SERIES[(n - 1) % SERIES.length]})`;
const isTouch = () => !!(window.matchMedia && window.matchMedia("(pointer: coarse)").matches);

function fmtTime(iso) {
  if (!iso) return "–";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "–";
  const time = d.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" });
  if (d.toDateString() === new Date().toDateString()) return time;
  return `${d.toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "numeric" })} ${time}`;
}
function fmtDate(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "–" : d.toLocaleDateString(LOCALE, { day: "numeric", month: "numeric", year: "numeric" });
}

// -- finding the doser and its pumps -----------------------------------------------------------

let registryCache = { src: null, states: null, value: null };
const known = new Map(); // device_id -> {doser, pump} (kept while an entity is unavailable)

function registry(hass) {
  if (!hass || !hass.entities) return { dosers: new Map() };
  if (registryCache.src === hass.entities && registryCache.states === hass.states) return registryCache.value;
  const byDevice = new Map();
  for (const [eid, e] of Object.entries(hass.entities)) {
    if (e.platform !== DOMAIN || !e.device_id || !e.translation_key) continue;
    if (!byDevice.has(e.device_id)) byDevice.set(e.device_id, {});
    byDevice.get(e.device_id)[e.translation_key] = eid;
  }
  const dosers = new Map();
  const doser = (mac) => {
    if (!dosers.has(mac)) dosers.set(mac, { mac, controller: null, ents: {}, pumps: new Map(), control: true });
    return dosers.get(mac);
  };
  for (const [deviceId, ents] of byDevice) {
    if (ents.activity) {
      const attrs = hass.states[ents.activity]?.attributes || {};
      if (attrs.doser && attrs.pump) known.set(deviceId, { doser: attrs.doser, pump: attrs.pump });
      const k = known.get(deviceId);
      if (k) doser(k.doser).pumps.set(k.pump, { n: k.pump, device_id: deviceId, ents });
    } else if (ents.alarm) {
      const attrs = hass.states[ents.alarm]?.attributes || {};
      if (attrs.doser) known.set(deviceId, { doser: attrs.doser, pump: 0 });
      const k = known.get(deviceId);
      // control: false = the integration only reads this doser (its option)
      if (k) Object.assign(doser(k.doser), { controller: deviceId, ents, control: attrs.control !== false });
    }
  }
  const value = { dosers };
  registryCache = { src: hass.entities, states: hass.states, value };
  return value;
}

/** The doser of a config: by device id (doser or pump), else the first one. */
function pickDoser(hass, deviceId) {
  const { dosers } = registry(hass);
  if (deviceId) {
    for (const d of dosers.values()) {
      if (d.controller === deviceId) return d;
      for (const p of d.pumps.values()) if (p.device_id === deviceId) return d;
    }
  }
  return [...dosers.values()].sort((a, b) => a.mac.localeCompare(b.mac))[0] || null;
}

/** The pump of a config: a pump device, the doser plus "pump", or (nothing set) the first pump. */
function pickPump(hass, config) {
  const d = pickDoser(hass, config.device);
  if (!d) return null;
  for (const p of d.pumps.values()) if (p.device_id === config.device) return p;
  if (config.pump) return d.pumps.get(Number(config.pump)) || null;
  if (!config.device) return [...d.pumps.values()].sort((a, b) => a.n - b.n)[0] || null;
  return null;
}

const st = (hass, eid) => (eid ? hass.states[eid] : undefined);
const val = (hass, eid) => { const s = st(hass, eid); return s && !["unknown", "unavailable"].includes(s.state) ? s.state : null; };
const attr = (hass, eid, key) => st(hass, eid)?.attributes?.[key];
const isOn = (hass, eid) => val(hass, eid) === "on";
/** An attribute in the user's language (the integration's translation), else its raw value. */
const attrText = (hass, s, key) => (hass.formatEntityAttributeValue ? hass.formatEntityAttributeValue(s, key) : s.attributes[key]);
const usable = (hass, eid) => { const s = st(hass, eid); return !!s && s.state !== "unavailable"; };

/**
 * The pump's own name. Without a usable name entity (there is none when the doser is read only) the
 * pump's device carries the name, as everywhere in Home Assistant.
 */
function pumpName(hass, p) {
  const name = val(hass, p.ents.name) ?? hass.devices?.[p.device_id]?.name;
  return (name || "").trim() || t(hass, "pump", { n: p.n });
}

function call(hass, service, data) {
  return hass.callService(DOMAIN, service, data);
}
async function callResponse(hass, service, data) {
  const r = await hass.callWS({ type: "call_service", domain: DOMAIN, service, service_data: data, return_response: true });
  return r && r.response;
}
function setEntity(hass, eid, value) {
  const domain = eid.split(".")[0];
  if (domain === "number") return hass.callService("number", "set_value", { entity_id: eid, value });
  if (domain === "select") return hass.callService("select", "select_option", { entity_id: eid, option: value });
  if (domain === "text") return hass.callService("text", "set_value", { entity_id: eid, value });
  if (domain === "switch") return hass.callService("switch", value ? "turn_on" : "turn_off", { entity_id: eid });
  if (domain === "time") return hass.callService("time", "set_value", { entity_id: eid, time: value.length === 5 ? `${value}:00` : value });
  if (domain === "button") return hass.callService("button", "press", { entity_id: eid });
  return Promise.reject(new Error(`cannot set ${eid}`));
}
function errText(err) {
  return (err && (err.message || err.error || (err.body && err.body.message))) || String(err);
}
/** Home Assistant passes the translation key of an action's error along (e.g. "err_collision_lock_ask"). */
const errKey = (err) => (err && err.translation_key) || "";

/**
 * Navigate through Home Assistant's own action handling (like a tap_action: navigate), so the
 * history entry carries what the frontend needs for the back arrow of a subview to return here.
 */
function navigate(node, path) {
  node.dispatchEvent(new CustomEvent("hass-action", {
    bubbles: true, composed: true,
    detail: { config: { tap_action: { action: "navigate", navigation_path: path } }, action: "tap" },
  }));
}
/** A view path of the current dashboard, or an absolute path as it is. */
function dashboardPath(path) {
  if (path.startsWith("/")) return path;
  const base = window.location.pathname.split("/").filter(Boolean)[0] || "lovelace";
  return `/${base}/${path}`;
}

/** The device counts doses since empty up to 255 ("255+"). */
function dosesText(hass, n) {
  const v = Number(n) || 0;
  return v === 1 ? t(hass, "doses1") : t(hass, "dosesN", { n: v >= 255 ? "255+" : v });
}

/** Container state of a pump, firmware 0.1.1: empty, amount since empty and what the pump does then. */
function containerOf(hass, p) {
  const e = p.ents;
  const a = st(hass, e.container_remaining)?.attributes || {};
  const tracked = !!a.tracked;
  const rem = num(val(hass, e.container_remaining));
  const since = num(val(hass, e.since_empty)) ?? num(a.since_empty_ml) ?? 0;
  const sinceDoses = num(attr(hass, e.since_empty, "doses")) ?? num(a.since_empty_doses) ?? 0;
  const empty = tracked && (isOn(hass, e.container_empty) || (rem !== null && rem <= 0));
  const onEmpty = val(hass, e.on_empty) || a.on_empty || "continue";
  const paused = !!(attr(hass, e.container_empty, "paused") || attr(hass, e.activity, "paused"));
  return { tracked, rem, cap: num(a.capacity_ml), since, sinceDoses, empty, onEmpty, paused, warnDays: num(a.warn_days), lowDays: num(a.low_days) };
}
function sinceText(hass, c) {
  const s = t(hass, c.onEmpty === "pause" ? "sincePause" : "sinceContinue", { ml: fmt(c.since, 2) });
  return c.sinceDoses ? `${s} (${dosesText(hass, c.sinceDoses)})` : s;
}

/** Like the firmware: daily amount in N doses evenly on the grid, the remainder on the first doses. */
function spreadSlots(s, grid) {
  const n = Number(s.count);
  if (!Number.isInteger(n) || n < 1 || n > MAX_SPREAD || !(Number(s.ml) > 0) || !validTime(s.start)) return [];
  if (n > 1 && (!validTime(s.end) || hm(s.end) <= hm(s.start))) return [];
  const ul = Math.round(Number(s.ml) * 1000);
  const start = hm(s.start);
  const end = n > 1 ? hm(s.end) : start;
  const base = Math.floor(ul / n);
  const rest = ul % n;
  const out = [];
  for (let i = 0; i < n; i++) {
    const m = n > 1 ? start + Math.floor((2 * i * (end - start) + (n - 1) * grid) / (2 * (n - 1) * grid)) * grid : start;
    out.push({ time: hmText(m), ml: (base + (i < rest ? 1 : 0)) / 1000 });
  }
  return out;
}

/** Splits a total into "count" amounts with two decimals that add up exactly. */
function splitTotal(total, count) {
  const cents = Math.round(total * 100);
  const base = Math.floor(cents / count);
  const extra = cents - base * count;
  const amounts = [];
  for (let i = 0; i < count; i++) amounts.push((base + (i < extra ? 1 : 0)) / 100);
  return { amounts, base, extra };
}

// -- shared styles -----------------------------------------------------------------------------

const BASE_CSS = `
  :host { display: block; }
  ha-card { padding: var(--ha-space-4, 16px); height: 100%; box-sizing: border-box; }
  .hdr { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
  .hdr .title { font-size: 1.15em; font-weight: var(--ha-font-weight-medium, 500); color: var(--primary-text-color); }
  .card { display: flex; flex-direction: column; gap: 10px; color: var(--primary-text-color); }
  .none { color: var(--secondary-text-color); text-align: center; padding: 8px; }
  .muted { color: var(--secondary-text-color); }
  .small { font-size: .85em; }
  .spacer { flex: 1; }
  .row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 36px; flex-wrap: wrap; }
  .row > .lbl { display: flex; flex-direction: column; gap: 1px; }
  .row > .lbl small { color: var(--secondary-text-color); font-size: .8em; }
  .ctl { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; margin-left: auto; }
  .section { font-weight: var(--ha-font-weight-medium, 500); margin-top: 8px; padding-top: 12px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.3)); }
  .section:first-child { border-top: none; padding-top: 0; margin-top: 0; }
  /* fields like Home Assistant's own compact outlined field (ha-input appearance="outlined" without a
     label): the same theme variables, so a theme changes them exactly as it changes Home Assistant's.
     A theme with see-through cards can give the fields their own fill: lgal-input-background-color(-hover) */
  input:not([type=checkbox]), select {
    font: inherit; font-size: var(--ha-font-size-m, 14px); color: var(--primary-text-color); min-width: 0; box-sizing: border-box;
    height: 32px; padding: 0 var(--ha-space-2, 8px);
    background-color: var(--lgal-input-background-color, var(--card-background-color, transparent));
    border: 1px solid var(--ha-color-border-neutral-quiet, var(--divider-color, rgba(127,127,127,.4)));
    border-radius: var(--ha-border-radius-md, 8px); transition: border-color .15s ease-in-out, background-color .15s ease-in-out;
  }
  input:not([type=checkbox]):hover, select:hover {
    background-color: var(--lgal-input-background-color-hover, var(--ha-color-form-background-hover, var(--card-background-color, transparent)));
    border-color: var(--ha-color-border-neutral-normal, var(--secondary-text-color));
  }
  input:focus, select:focus, input:focus:hover, select:focus:hover { outline: none; border-color: var(--primary-color); }
  input:disabled, select:disabled { background-color: var(--ha-color-form-background-disabled, transparent); opacity: .6; }
  input::placeholder { color: var(--ha-color-neutral-60, var(--secondary-text-color)); }
  input.bad, input.bad:hover { border-color: var(--ha-color-border-danger-normal, var(--error-color)); }
  /* the arrow of Home Assistant's select (menu-down) at its distance from the edge, not the browser's */
  select {
    -webkit-appearance: none; appearance: none; cursor: pointer; padding-right: 30px;
    background-image: linear-gradient(45deg, transparent 50%, var(--ha-color-text-secondary, var(--secondary-text-color)) 50%),
      linear-gradient(135deg, var(--ha-color-text-secondary, var(--secondary-text-color)) 50%, transparent 50%);
    background-position: right 15px center, right 10px center; background-size: 5px 5px; background-repeat: no-repeat;
  }
  select:disabled { cursor: default; }
  select option { background: var(--card-background-color, #fff); color: var(--primary-text-color); }
  input.num { width: 6.5em; text-align: right; }
  input.short { width: 4.5em; text-align: right; }
  input[type=time] { width: 7.2em; }
  input[type=checkbox] { width: 18px; height: 18px; accent-color: var(--primary-color); }
  .unit { color: var(--secondary-text-color); font-size: .9em; min-width: 1.6em; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; }
  .chip {
    font: inherit; font-size: .9em; border: 1px solid var(--ha-color-border-neutral-quiet, var(--divider-color, rgba(127,127,127,.5))); border-radius: var(--ha-border-radius-pill, 16px);
    padding: 4px 12px; background: none; color: var(--primary-text-color); cursor: pointer; line-height: 1.4;
  }
  .chip.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .chip.ro { cursor: default; }
  .chip:disabled { opacity: .45; cursor: default; }
  .link {
    font: inherit; font-size: .9em; background: none; border: 1px solid var(--divider-color, rgba(127,127,127,.5));
    border-radius: var(--ha-border-radius-pill, 16px); color: var(--primary-color); cursor: pointer; padding: 4px 12px;
  }
  .link:disabled { opacity: .45; cursor: default; }
  .btn {
    font: inherit; border-radius: var(--ha-border-radius-md, 8px); padding: 7px 16px; cursor: pointer; background: none;
    border: 1px solid var(--divider-color, rgba(127,127,127,.5)); color: var(--primary-text-color);
  }
  .btn.primary { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .btn.danger { color: var(--error-color); border-color: var(--error-color); }
  .btn:disabled { opacity: .5; cursor: default; }
  .btn.hold { user-select: none; -webkit-user-select: none; touch-action: none; }
  .btn.hold.active { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .actions { display: flex; justify-content: flex-end; align-items: center; gap: 8px; flex-wrap: wrap; }
  .bar { height: 6px; border-radius: var(--ha-border-radius-sm, 3px); background: color-mix(in srgb, var(--secondary-text-color) 30%, transparent); overflow: hidden; }
  .bar > i { display: block; height: 100%; background: var(--accent-color, var(--primary-color)); transition: width .4s; }
  .status { display: flex; flex-direction: column; gap: 6px; }
  [hidden] { display: none !important; }
  .msg { font-size: .9em; }
  .msg.err, .error { color: var(--error-color); font-size: .9em; }
  .msg.ok { color: var(--success-color, #4caf50); }
  .hint { color: var(--secondary-text-color); font-size: .9em; }
  .alert { border-radius: var(--ha-border-radius-md, 8px); padding: 6px 10px; font-size: .9em; }
  .alert.err { background: color-mix(in srgb, var(--error-color) 14%, transparent); color: var(--error-color); }
  .alert.warn { background: color-mix(in srgb, var(--warning-color) 16%, transparent); color: var(--primary-text-color); }
  .badge { font-size: .8em; border-radius: var(--ha-border-radius-pill, 10px); padding: 2px 8px; }
  .badge.dirty { color: var(--warning-color); background: color-mix(in srgb, var(--warning-color) 15%, transparent); }
  .badge.saved { color: var(--success-color, #4caf50); background: color-mix(in srgb, var(--success-color, #4caf50) 15%, transparent); }
  dialog {
    border: none; border-radius: var(--ha-dialog-border-radius, var(--ha-border-radius-3xl, 24px)); padding: 20px; width: min(440px, calc(100vw - 24px)); max-height: calc(100vh - 24px);
    overflow: auto; box-sizing: border-box; color: var(--primary-text-color);
    background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--card-background-color, #fff)));
    box-shadow: 0 8px 32px rgba(0,0,0,.35);
  }
  dialog::backdrop { background: var(--ha-dialog-scrim-color, var(--mdc-dialog-scrim-color, rgba(0,0,0,.5))); }
  .dtitle { font-size: 1.15em; font-weight: var(--ha-font-weight-medium, 500); margin-bottom: 4px; }
  .dhead { display: flex; align-items: center; gap: 8px; margin: -8px 0 8px -8px; }
  .dhead .dtitle { margin-bottom: 0; }
  .dclose-x { --mdc-icon-size: 24px; padding: 8px; }
  .dhint { font-size: .88em; color: var(--secondary-text-color); margin-bottom: 12px; }
  .dbody { display: flex; flex-direction: column; gap: 8px; }
  .dactions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; flex-wrap: wrap; }
  /* like Home Assistant's dialogs: the other choices are plain text buttons, the main one is filled;
     a step with consequences (restart, reset) is red */
  .dactions .btn:not(.primary):not(.danger) { border-color: transparent; color: var(--primary-color); }
  .dactions .btn:not(.primary):not(.danger):hover { background: color-mix(in srgb, var(--primary-color) 10%, transparent); }
  .btn.primary.destructive { background: var(--error-color); border-color: var(--error-color); color: var(--text-primary-color, #fff); }
  button.icon { background: none; border: none; color: inherit; cursor: pointer; padding: 4px; border-radius: 50%; display: inline-flex; }
  button.icon:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  button.icon.stop { color: var(--error-color); padding: 6px; margin: -6px 0; --mdc-icon-size: 24px; }
  button.icon.stop:hover { background: color-mix(in srgb, var(--error-color) 12%, transparent); }
`;

// -- base class --------------------------------------------------------------------------------

/**
 * Persistent skeleton (#root for the card, #dlg for its dialog), delegated events and a render that
 * only runs when what the card shows has changed and never while someone types in the card.
 */
class LgalBase extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._sig = "";
    this._msg = null;
    this._busy = false;
    this._dialog = null;
    this._form = {};
    this.shadowRoot.innerHTML = `<style>${BASE_CSS}${this.constructor.css || ""}</style><div id="root"></div><dialog id="dlg"></dialog>`;
    this._root = this.shadowRoot.getElementById("root");
    this._dlg = this.shadowRoot.getElementById("dlg");
    this._root.addEventListener("focusout", () => setTimeout(() => { if (this._deferred) this._render(); }, 0));
    this._dlg.addEventListener("click", (ev) => { // backdrop (the dialog's own padding belongs to the dialog)
      if (ev.target !== this._dlg || this._isConfirm(this._dialog)) return; // like Home Assistant: a question stays until answered
      const r = this._dlg.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) this._dismissDialog();
    });
    this._dlg.addEventListener("cancel", (ev) => { ev.preventDefault(); this._dismissDialog(); }); // Escape = cancel
    for (const host of [this._root, this._dlg]) {
      host.addEventListener("click", (ev) => {
        const el = ev.target.closest && ev.target.closest("[data-act]");
        if (!el || !host.contains(el) || el.disabled) return;
        ev.stopPropagation();
        if (el.dataset.act === "dlg-x") { this._dismissDialog(); return; }
        this._act(el.dataset.act, el, ev);
      });
      host.addEventListener("keydown", (ev) => {
        const hold = ev.target.closest && ev.target.closest("[data-hold]");
        if (hold && (ev.key === " " || ev.key === "Enter")) { if (!ev.repeat) this._holdStart(hold, ev); else ev.preventDefault(); return; }
        const el = ev.target.closest && ev.target.closest('[data-act][role="button"]');
        if (el && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); this._act(el.dataset.act, el, ev); }
      });
      host.addEventListener("keyup", (ev) => { if (ev.target.closest && ev.target.closest("[data-hold]")) this._holdStop(); });
      host.addEventListener("input", (ev) => { const el = ev.target.closest && ev.target.closest("[data-f]"); if (el) this._input(el, false); });
      host.addEventListener("change", (ev) => { const el = ev.target.closest && ev.target.closest("[data-f]"); if (el) this._input(el, true); });
      host.addEventListener("pointerdown", (ev) => { const el = ev.target.closest && ev.target.closest("[data-hold]"); if (el && !el.disabled) this._holdStart(el, ev); });
      host.addEventListener("contextmenu", (ev) => { if (ev.target.closest && ev.target.closest("[data-hold]")) ev.preventDefault(); });
    }
  }

  setConfig(config) {
    this._config = { ...(this.constructor.defaults || {}), ...(config || {}) };
    this._sig = "";
    this._configChanged();
    if (this._hass) this._render(true);
  }

  set hass(hass) {
    this._hass = hass;
    LOCALE = (hass && hass.locale && hass.locale.language) || undefined;
    this._render();
    this._hassChanged();
  }

  get hass() { return this._hass; }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }
  static getStubConfig() { return {}; }
  /** What can be hidden, in the editor's order (show_*: false hides it). */
  static display = ["show_title"];
  /** A card that controls the doser: read only, it shows a note instead. */
  static controls = true;
  static getConfigForm() {
    return cardForm([
      { name: "device", selector: { device: { integration: DOMAIN } } },
      { name: "pump", selector: { number: { min: 1, max: 5, mode: "box" } } },
      { name: "title", selector: { text: {} } },
    ], this.display);
  }

  t(key, vars) { return t(this._hass, key, vars); }
  /** A display option: on unless set to false. */
  _on(key) { return !this._config || this._config[key] !== false; }
  get embedded() { return !!(this._config && this._config.embedded); }
  _pump() { return pickPump(this._hass, this._config); }
  _configChanged() {}
  _hassChanged() { if (this._dialog) this._dialogLive(); }
  _dialogLive() {} // keeps an open dialog's live parts current
  _title() { return null; }
  _signature() { return ""; }
  _body() { return ""; }
  _act() {}
  _input() {}
  _afterRender() {}

  _typing() {
    const a = this.shadowRoot.activeElement;
    return !!a && this._root.contains(a) && FIELDS.has(a.tagName);
  }

  _render(force = false) {
    if (!this._config || !this._hass) return;
    const d = this.constructor.controls ? pickDoser(this._hass, this._config.device) : null;
    const readOnly = !!d && d.control === false;
    const sig = JSON.stringify([langOf(this._hass), this._title(), this._signature(), this._msg, this._busy, this._priming && this._priming.kind, readOnly]);
    if (!force && sig === this._sig) return;
    if (!force && this._typing()) { this._deferred = true; return; }
    this._deferred = false;
    this._sig = sig;
    const body = readOnly ? `<div class="hint">${esc(this.t("readOnly"))}</div>` : this._body();
    const msg = this._msg ? `<div class="msg ${this._msg.err ? "err" : "ok"}">${esc(this._msg.text)}</div>` : "";
    if (this.embedded) {
      this._root.innerHTML = `<div class="card embedded">${body}${msg}</div>`;
    } else {
      const title = this._on("show_title") ? this._title() : null;
      this._root.innerHTML = `<ha-card>${title ? `<div class="hdr"><span class="title">${esc(title)}</span></div>` : ""}<div class="card">${body}${msg}</div></ha-card>`;
    }
    this._afterRender();
  }

  _note(text, err = false) {
    this._msg = { text, err };
    this._render(true);
    if (!err) setTimeout(() => { if (this._msg && this._msg.text === text) { this._msg = null; this._render(true); } }, 3500);
  }

  async _do(fn, ok) {
    this._busy = true;
    this._msg = null;
    this._render(true);
    try {
      await fn();
      this._busy = false;
      if (ok === false) this._render(true); else this._note(ok || this.t("done"));
      return true;
    } catch (err) {
      this._busy = false;
      this._note(errText(err), true);
      return false;
    }
  }

  // dialogs: _dialogHtml() renders the content of this._dialog
  _openDialog(kind, form = {}) {
    this._dialog = kind;
    this._form = form;
    this._renderDialog();
    if (!this._dlg.open) {
      if (isTouch()) { this._dlg.setAttribute("autofocus", ""); this._dlg.tabIndex = -1; } // no keyboard popping up by itself
      this._dlg.showModal();
      if (isTouch()) this._dlg.focus({ preventScroll: true });
    }
  }
  _renderDialog() {
    if (!this._dialog) return;
    this._dlg.innerHTML = this._dialogHtml();
    // like Home Assistant's dialogs: a close button at the top left, before the title; a question
    // (confirmation) has none, only its buttons
    const title = this._dlg.querySelector(".dtitle");
    if (title && !this._isConfirm(this._dialog)) {
      const head = document.createElement("div");
      head.className = "dhead";
      head.innerHTML = `<button class="icon dclose-x" data-act="dlg-x" aria-label="${esc(this.t("close"))}" title="${esc(this.t("close"))}"><ha-icon icon="mdi:close"></ha-icon></button>`;
      title.before(head);
      head.append(title);
    }
  }
  _dialogHtml() { return ""; }
  /** Dialogs that only ask (confirm or not): no close button, a tap next to them does not close them. */
  static confirmDialogs = [];
  _isConfirm(kind) { return this.constructor.confirmDialogs.includes(kind); }
  /** The close button, Escape and (plain dialogs) a tap next to it: the same as "Cancel". */
  _dismissDialog() { this._closeDialog(); }
  _closeDialog() {
    this._dialog = null;
    this._form = {};
    if (this._dlg.open) this._dlg.close();
    this._dlg.innerHTML = "";
  }

  // prime (fill) or drain (empty) by holding: the integration keeps the device's 150 ms heartbeat,
  // this only says "still held"
  _holdStart(el, ev) {
    ev.preventDefault();
    if (this._priming) return;
    const p = this._pump();
    if (!p) return;
    const kind = el.dataset.hold === "drain" ? "drain" : "prime";
    const release = () => this._holdStop();
    const timer = setInterval(() => call(this._hass, kind, { device_id: p.device_id, action: "beat" }).catch(() => {}), 400);
    this._priming = { device_id: p.device_id, timer, release, kind };
    window.addEventListener("pointerup", release);
    window.addEventListener("pointercancel", release);
    window.addEventListener("blur", release);
    el.classList.add("active");
    call(this._hass, kind, { device_id: p.device_id, action: "start" }).catch((err) => { this._holdStop(); this._note(errText(err), true); });
  }
  _holdStop() {
    const run = this._priming;
    if (!run) return;
    this._priming = null;
    clearInterval(run.timer);
    window.removeEventListener("pointerup", run.release);
    window.removeEventListener("pointercancel", run.release);
    window.removeEventListener("blur", run.release);
    this.shadowRoot.querySelectorAll("[data-hold]").forEach((b) => b.classList.remove("active"));
    call(this._hass, run.kind, { device_id: run.device_id, action: "stop" }).catch(() => {});
  }
  disconnectedCallback() { this._holdStop(); }

  _holdButton(disabled, kind = "prime") {
    const on = this._priming && this._priming.kind === kind;
    return `<button class="btn hold ${on ? "active" : ""}" data-hold="${kind}" ${disabled ? "disabled" : ""}>${esc(this.t(kind === "drain" ? "drainBtn" : "primeBtn"))}</button>`;
  }
  _speedChips(selected, act = "tier") {
    return `<div class="chips">${TIERS.map((k) => `<button class="chip ${k === selected ? "on" : ""}" data-act="${act}" data-v="${k}">${esc(this.t(k))}</button>`).join("")}</div>`;
  }
  _missing() {
    return `<div class="none">${esc(this.t(pickDoser(this._hass, this._config.device) ? "choosePump" : "none"))}</div>`;
  }
  /** Stop as an icon button, like Home Assistant's controls (media player, timer); the name as tooltip. */
  _stopButton() {
    const label = esc(this.t("stop"));
    return `<button class="icon stop" data-act="stop" aria-label="${label}" title="${label}"><ha-icon icon="mdi:stop-circle-outline"></ha-icon></button>`;
  }
  /** Filling or emptying held in this card right now (they run only while held, so only the card holding shows them). */
  _ownHold(activity) {
    const run = this._priming;
    return !!run && activity === (run.kind === "drain" ? "draining" : "priming");
  }
  /** A run in progress with its progress. A stop button only for runs that go on by themselves (a dose,
   *  the calibration run); filling and emptying run while held and stop when let go. */
  _running(p) {
    const hass = this._hass;
    const e = p.ents;
    const activity = val(hass, e.activity) || "idle";
    if (activity === "idle") return "";
    const target = num(attr(hass, e.activity, "target_ml"));
    const done = num(attr(hass, e.activity, "done_ml")) ?? 0;
    const progress = num(attr(hass, e.activity, "progress"));
    const stop = activity === "dosing" || activity === "calibrating";
    const text = activity === "priming" ? this.t("runningPrime") : activity === "draining" ? this.t("runningDrain")
      : this.t(activity === "calibrating" ? "runningCal" : "runningDose", { done: fmt(done), target: fmt(target) });
    return `<div class="status">
        <div class="row"><span>${esc(text)}</span>${stop ? this._stopButton() : ""}</div>
        ${progress !== null ? `<div class="bar"><i style="width:${progress}%"></i></div>` : ""}
      </div>`;
  }
}

// -- overview card -----------------------------------------------------------------------------

/** The last run ended because no motor is connected (one of the driver faults). */
const motorOpen = (hass, p) => attr(hass, p.ents.last_result, "fault") === "motor_open";

function pumpProblems(hass, p, tr) {
  const e = p.ents;
  const c = containerOf(hass, p);
  const errors = [];
  const warns = [];
  if (c.empty) errors.push(tr(c.paused || c.onEmpty === "pause" ? "emptyPaused" : "container_empty"));
  const fault = isOn(hass, e.driver_fault);
  if (fault) errors.push(tr(motorOpen(hass, p) ? "motor_open" : "driver_fault"));
  // the dose alarm, unless the driver fault of the last run says the same already
  const alarm = isOn(hass, e.dose_alarm) ? st(hass, e.dose_alarm) : null;
  const { level, reason } = alarm ? alarm.attributes : {};
  if (alarm && !(fault && reason === "fault")) {
    const why = attrText(hass, alarm, "reason");
    (level === "critical" ? errors : warns).push(reason === "driver_unavailable" ? why : tr("doseFailed", { reason: why }));
  }
  if (isOn(hass, e.daily_limit_reached)) errors.push(tr("daily_limit_reached"));
  // one container message: empty before low before running low
  const low = ["container_low", "container_warning"].find((k) => !c.empty && isOn(hass, e[k]));
  for (const k of [low, "calibration_due", "tube_worn"]) if (k && isOn(hass, e[k])) warns.push(tr(k));
  const skipped = num(val(hass, e.skipped_today)) || 0;
  const told = alarm && skipped === 1 && attr(hass, e.skipped_today, "last_reason") === reason; // the only one of today
  if (skipped && !told) warns.push(tr("skipped", { n: skipped }));
  return { errors, warns };
}

class LgalDoserCard extends LgalBase {
  static controls = false;
  static display = [{ name: "max_columns", selector: { number: { min: 1, max: 5, mode: "box" } } }, "show_alerts", "show_icons",
    "show_mode", "show_scale", "show_amount", "show_days_left", "show_today", "show_next"];

  getCardSize() { return 5; }
  static getConfigForm() {
    return cardForm([
      { name: "device", selector: { device: { integration: DOMAIN } } },
      { name: "title", selector: { text: {} } },
      { name: "navigation_path", selector: { text: {} } },
    ], this.display, { device: "doser" });
  }

  _title() { return this._config.title || null; }

  _doser() { return pickDoser(this._hass, this._config.device); }

  // Pumps per row by the card's own width: all of them, else 4, else 2, else one per row (phones);
  // never 3 + 2. A pump needs about 150 px (container and ml scale); two per row need 470 px (one per row up to a 500 px window).
  // max_columns caps it (e.g. 4: never all five in a row, also where a wider card would fit them).
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) this._ro = new ResizeObserver(() => this._fitColumns());
    if (this._ro) { this._ro.observe(this); this._afterRender(); }
  }
  disconnectedCallback() { super.disconnectedCallback(); if (this._ro) this._ro.disconnect(); this._watched = null; }
  // the grid itself is watched: right after a render it has no width yet, its first layout sets the columns
  _afterRender() {
    const grid = this._root.querySelector(".grid");
    if (this._ro && grid && grid !== this._watched) { if (this._watched) this._ro.unobserve(this._watched); this._ro.observe(grid); this._watched = grid; }
    this._fitColumns();
  }
  _fitColumns() {
    const grid = this._root.querySelector(".grid");
    if (!grid) return;
    const count = grid.children.length;
    const w = grid.clientWidth;
    if (!count || !w) return;
    const fits = (n) => n === 1 || (n === 2 ? w >= 470 : w >= n * 150 + (n - 1) * 10);
    const max = Math.min(count, Math.max(1, Math.floor(Number(this._config.max_columns)) || count));
    const n = [max, 2, 1].find((k) => k <= max && fits(k)); // e.g. 5, else 2 + 2 + 1, else one per row
    grid.style.gridTemplateColumns = `repeat(${n}, minmax(0, 1fr))`;
  }

  _control() { const d = this._doser(); return !d || d.control !== false; }

  _pumps(d) {
    let pumps = [...d.pumps.values()].sort((a, b) => a.n - b.n);
    const only = pumps.find((p) => p.device_id === this._config.device);
    if (only) return [only];
    if (Array.isArray(this._config.pumps) && this._config.pumps.length) {
      const want = this._config.pumps.map(Number);
      pumps = pumps.filter((p) => want.includes(p.n));
    }
    return pumps;
  }

  _signature() {
    const d = this._doser();
    if (!d) return "none";
    const parts = [];
    for (const p of d.pumps.values()) {
      parts.push(pumpName(this._hass, p)); // read only it comes from the device, not from an entity
      for (const eid of Object.values(p.ents)) { const s = this._hass.states[eid]; parts.push(s && s.state, s && s.last_updated); }
    }
    for (const eid of Object.values(d.ents)) { const s = this._hass.states[eid]; parts.push(s && s.state); }
    parts.push(Math.floor(Date.now() / 60000)); // "next" turns from a weekday into a time at midnight
    return parts.join("|");
  }

  _body() {
    const hass = this._hass;
    const d = this._doser();
    if (!d) return `<div class="none">${esc(this.t("none"))}</div>`;
    const pumps = this._pumps(d);
    const alerts = [];
    if (!this._on("show_alerts")) { /* hidden */ } else if (d.ents.live_connection && val(hass, d.ents.live_connection) === "off") alerts.push(this.t("liveDown"));
    if (this._on("show_alerts")) for (const k of ["supply_problem", "clock_problem"]) if (isOn(hass, d.ents[k])) alerts.push(this.t(k));
    if (this._on("show_alerts") && (attr(hass, d.ents.warning, "conditions") || []).includes("eeprom_fault")) alerts.push(this.t("eeprom_fault"));
    // no "stop all": the device stops one pump at a time, as its web UI does (firmware 0.1.2)
    const top = alerts.length ? `<div class="top">
        ${alerts.map((a) => `<span class="warn-text"><ha-icon icon="mdi:alert"></ha-icon>${esc(a)}</span>`).join("")}
      </div>` : "";
    return `${top}<div class="grid ${pumps.length === 1 ? "single" : ""}">${pumps.map((p) => this._column(p)).join("")}</div>`;
  }

  _column(p) {
    const hass = this._hass;
    const on = (k) => this._on(k);
    const e = p.ents;
    const name = esc(pumpName(hass, p));
    if (!st(hass, e.activity) || val(hass, e.activity) === null) {
      return `<div class="pump static"><div class="name-row"><span class="name">${name}</span></div><div class="sub">${esc(this.t("unavailable"))}</div></div>`;
    }
    const mode = val(hass, e.mode);
    const activity = val(hass, e.activity) || "idle";
    const ct = containerOf(hass, p);
    const tracked = ct.tracked;
    const pct = tracked ? (ct.empty ? 0 : num(val(hass, e.container_level))) : null;
    const rem = ct.rem;
    const cap = ct.cap;
    // whole days, rounded down; "< 1 day" while some is left, "0 days" only for an empty container (firmware 0.1.2)
    const days = num(attr(hass, e.remaining_days, "exact_days")) ?? num(val(hass, e.remaining_days));
    const warnDays = ct.warnDays ?? 7;
    const lowDays = ct.lowDays ?? 4;
    const level = !tracked ? "ok" : ct.empty || isOn(hass, e.container_low) ? "low"
      : isOn(hass, e.container_warning) ? "warn"
      : days === null ? "ok" : lowDays > 0 && days < lowDays ? "low" : warnDays > 0 && days < warnDays ? "warn" : "ok";
    const fill = level === "low" ? "var(--error-color)" : level === "warn" ? "var(--warning-color)" : "var(--accent-color, var(--primary-color))";
    const dosed = num(val(hass, e.dosed_today)) ?? 0;
    const planned = num(val(hass, e.planned_today)) ?? 0;
    const boost = isOn(hass, e.boost_active);
    const nextIso = val(hass, e.next_dose);
    const nextMl = num(attr(hass, e.next_dose, "ml"));
    const nextBoost = num(attr(hass, e.next_dose, "boost_ml"));
    const probs = pumpProblems(hass, p, (k, v) => this.t(k, v));

    let ticks = "";
    let scale = "";
    for (const f of [1, 0.75, 0.5, 0.25, 0]) {
      if (f > 0 && f < 1) ticks += `<div class="tick" style="bottom:${f * 100}%"></div>`;
      const label = cap ? fmt(cap * f, cap * f < 10 ? 2 : 0) : `${f * 100} %`;
      scale += `<div class="mark" style="top:calc(${(1 - f) * 100}% - 6px)">${label}${f === 1 && cap ? " ml" : ""}</div>`;
    }
    const shown = pct === null ? null : Math.round(pct);
    const todayPct = planned > 0 ? Math.min(100, (100 * dosed) / planned) : dosed > 0 ? 100 : 0;
    const target = num(attr(hass, e.activity, "target_ml"));
    const done = num(attr(hass, e.activity, "done_ml"));
    // a run shows only as a small icon by the name: the card stays calm, the container and today's
    // bar follow the dose; stopping is on the pump's page (manual dosing, consumption, calibration)
    const runTip = activity === "idle" ? "" : `${this.t(activity)}${target ? ` ${fmt(done ?? 0)} / ${fmt(target)} ml` : ""}`;
    const icons = !on("show_icons") ? "" : [
      activity !== "idle" ? `<ha-icon class="running" icon="mdi:pump" title="${esc(runTip)}"></ha-icon>` : "",
      boost ? `<ha-icon class="boost" icon="mdi:rocket-launch" title="${esc(this.t("boostOn"))}"></ha-icon>` : "",
      probs.errors.length ? `<ha-icon class="err" icon="mdi:alert-circle" title="${esc(probs.errors.join("\n"))}"></ha-icon>` : "",
      probs.warns.length ? `<ha-icon class="warn" icon="mdi:alert" title="${esc(probs.warns.join("\n"))}"></ha-icon>` : "",
    ].join("");
    const chips = !on("show_mode") ? "" : [
      mode && mode !== "auto" ? `<span class="mode-chip">${esc(this.t(mode))}</span>` : "",
      ct.paused ? `<span class="mode-chip bad">${esc(this.t("paused"))}</span>` : "",
    ].join("");
    let daysLine = "";
    if (on("show_days_left") && tracked) {
      if (ct.empty) daysLine = `<div class="days low">${esc(ct.since > 0 ? sinceText(hass, ct) : this.t("container_empty"))}</div>`;
      else if (days !== null) {
        const whole = Math.floor(days);
        const text = days < 1 ? this.t("lastsLess") : whole === 1 ? this.t("lastsDay1") : this.t("lastsDays", { n: fmt(whole, 0) });
        daysLine = `<div class="days ${level}">${esc(text)}</div>`;
      }
    }
    return `
      <div class="pump ${mode === "disabled" ? "dim" : ""}" data-act="open" data-p="${p.n}" tabindex="0" role="button" aria-label="${esc(this.t("openPump", { name: pumpName(hass, p) }))}">
        <div class="name-row"><span class="name">${name}</span>${icons ? `<span class="icons">${icons}</span>` : ""}</div>
        ${chips ? `<div class="chip-row">${chips}</div>` : ""}
        <div class="bottlewrap">
          <div class="bottle ${tracked ? "" : "untracked"} ${ct.empty ? "empty" : ""}">
            <div class="fill" style="height:${shown === null ? 0 : Math.max(0, Math.min(100, pct))}%;background:${fill}"></div>
            ${tracked ? ticks : ""}
            <div class="pct">${ct.empty ? esc(this.t("emptyShort")) : shown === null ? "–" : `${fmt(shown, 0)} %`}</div>
            <div class="outline"></div>
          </div>
          ${on("show_scale") && tracked ? `<div class="scale">${scale}</div>` : ""}
        </div>
        ${on("show_amount") ? `<div class="amount">${tracked ? `${fmt(Math.max(0, rem ?? 0), 2)} / ${fmt(cap, 2)} ml` : `<span class="muted">${esc(this.t("notTracked"))}</span>`}</div>` : ""}
        ${daysLine}
        ${on("show_today") ? `<div class="today"><div class="bar"><i style="width:${todayPct}%"></i></div>
          <div class="sub">${esc(this.t("today", { done: fmt(dosed), target: fmt(planned) }))}</div></div>` : ""}
        ${on("show_next") ? `<div class="sub ${nextBoost ? "boosted" : ""}">${nextIso
          ? esc(this.t("next", { when: `${fmtTime(nextIso)}${nextMl !== null ? ` · ${fmt(nextMl)} ml` : ""}` }))
          : esc(this.t("noNext"))}</div>` : ""}
      </div>`;
  }

  _act(act, el) {
    const hass = this._hass;
    const d = this._doser();
    if (!d) return;
    if (act === "open") {
      const p = d.pumps.get(Number(el.dataset.p));
      if (!p) return;
      const path = String(this._config.navigation_path || "").trim();
      if (path) {
        navigate(this, dashboardPath(path.replaceAll("{pump}", String(p.n)).replaceAll("{doser}", d.mac.replace(/[^0-9a-z]/gi, "").toLowerCase())));
      } else {
        this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: p.ents.activity } }));
      }
    }
  }
}

LgalDoserCard.css = `
  .top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .warn-text { color: var(--warning-color); display: inline-flex; align-items: center; gap: 4px; font-size: .9em; --mdc-icon-size: 18px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 16px 10px; }
  .pump { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 0; padding: 8px 4px;
    border-radius: var(--ha-border-radius-lg, 12px); cursor: pointer; outline: none; transition: background .15s; }
  .pump:hover, .pump:focus-visible { background: color-mix(in srgb, var(--primary-text-color) 6%, transparent); }
  .pump.static { cursor: default; }
  .pump.dim .bottlewrap, .pump.dim .today { opacity: .45; }
  .name-row { display: flex; align-items: center; justify-content: center; gap: 4px; max-width: 100%; }
  .name { font-weight: var(--ha-font-weight-bold, 600); font-size: calc(15px * var(--ha-font-size-scale, 1)); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; }
  .icons { display: inline-flex; gap: 2px; --mdc-icon-size: 16px; flex: none; }
  .icons .err { color: var(--error-color); } .icons .warn { color: var(--warning-color); } .icons .boost, .icons .running { color: var(--primary-color); }
  .chip-row { display: flex; gap: 4px; flex-wrap: wrap; justify-content: center; }
  .mode-chip { font-size: calc(11px * var(--ha-font-size-scale, 1)); border: 1px solid var(--divider-color, rgba(127,127,127,.5)); border-radius: var(--ha-border-radius-pill, 10px); padding: 0 7px; color: var(--secondary-text-color); }
  .mode-chip.bad { border-color: var(--error-color); color: var(--error-color); }
  .bottlewrap { position: relative; width: 56px; height: 140px; margin: 8px 0 6px;
    /* a bottle: the theme's medium rounding at the top, the next larger one at the bottom */
    --bottle-radius: var(--ha-border-radius-md, 8px) var(--ha-border-radius-md, 8px) var(--ha-border-radius-lg, 12px) var(--ha-border-radius-lg, 12px); }
  .bottle { position: relative; width: 100%; height: 100%; border-radius: var(--bottle-radius); overflow: hidden; background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); }
  .bottle.empty { background: color-mix(in srgb, var(--error-color) 12%, transparent); }
  .fill { position: absolute; left: 0; right: 0; bottom: 0; opacity: .85; transition: height .4s; }
  .tick { position: absolute; left: 0; right: 0; height: 1px; background: rgba(255,255,255,.4); }
  .pct { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-weight: var(--ha-font-weight-bold, 700); font-size: var(--ha-font-size-m, 14px);
    color: #fff; text-shadow: 0 0 4px rgba(0,0,0,.7); } /* on the fill or the empty part, not on the primary colour: white with a shadow reads on both */
  .empty .pct { color: var(--error-color); text-shadow: none; }
  .outline { position: absolute; inset: 0; border-radius: var(--bottle-radius); box-shadow: inset 0 0 0 2px var(--secondary-text-color); }
  .empty .outline { box-shadow: inset 0 0 0 2px var(--error-color); }
  .untracked .outline { box-shadow: none; border: 2px dashed var(--secondary-text-color); box-sizing: border-box; }
  .scale { position: absolute; left: calc(100% + 6px); top: 0; bottom: 0; font-size: var(--ha-font-size-xs, 10px); color: var(--secondary-text-color); }
  .mark { position: absolute; left: 0; line-height: 12px; white-space: nowrap; }
  .amount { font-size: calc(13px * var(--ha-font-size-scale, 1)); text-align: center; }
  .days { font-size: var(--ha-font-size-s, 12px); color: var(--secondary-text-color); text-align: center; }
  .days.warn { color: var(--warning-color); } .days.low { color: var(--error-color); }
  .today { width: 100%; max-width: 150px; margin-top: 4px; }
  .sub { font-size: calc(11px * var(--ha-font-size-scale, 1)); color: var(--secondary-text-color); text-align: center; margin-top: 2px; }
  .sub.boosted { color: var(--primary-color); }
`;

// -- pump overview card ------------------------------------------------------------------------

/** What the pump card lists, per group: [translation key of the entity, how to show it]. */
const PUMP_INFO = [
  ["grpDosing", ["activity", "mode", "schedule", ["next_dose", "time"], ["last_dose", "time"], "last_result", "dosed_today",
    "planned_today", "skipped_today", ["daily_limit", "limit"], ["boost_remaining", "boost"]]],
  ["grpContainer", ["container_remaining", "container_capacity", "container_level", ["remaining_days", "days"],
    ["since_empty", "since"], "on_empty"]],
  ["grpPump", ["speed", "calibration", ["calibrated_at", "date"], "tube_wear", "tube_hours", "total_dosed"]],
];

class LgalDoserPumpCard extends LgalDoserCard {
  static confirmDialogs = ["catchup"];
  getCardSize() { return 8; }
  static display = ["show_title", "show_alerts", "show_container", "show_refill", "show_dosing_values", "show_container_values", "show_pump_values"];
  static getConfigForm() { return LgalBase.getConfigForm.call(this); }
  _title() { const p = this._pump(); return this._config.title ?? (p ? `${this.t("infoTitle")} · ${pumpName(this._hass, p)}` : this.t("infoTitle")); }
  _doser() { return pickDoser(this._hass, this._config.device); }
  _on(key) { return LgalDoserPumpCard.display.includes(key) ? super._on(key) : true; }

  _body() {
    const hass = this._hass;
    const p = this._pump();
    if (!p) return this._missing();
    const probs = pumpProblems(hass, p, (k, v) => this.t(k, v));
    const alerts = !this._on("show_alerts") ? "" : [...probs.errors.map((x) => `<div class="alert err">${esc(x)}</div>`), ...probs.warns.map((x) => `<div class="alert warn">${esc(x)}</div>`)].join("");
    const shown = { grpDosing: "show_dosing_values", grpContainer: "show_container_values", grpPump: "show_pump_values" };
    const groups = PUMP_INFO.filter(([grp]) => this._on(shown[grp])).map(([grp, keys]) => {
      const rows = keys.map((k) => this._row(p, ...(Array.isArray(k) ? k : [k]))).join("");
      return rows ? `<div class="grp">${esc(this.t(grp))}</div>${rows}` : "";
    }).join("");
    const buttons = this._on("show_refill") && this._control() ? this._containerButtons(p) : "";
    const left = this._on("show_container") ? `<div class="left">${this._column(p)}${buttons}</div>` : "";
    return `${alerts}<div class="info ${left ? "" : "solo"}">${left}${groups ? `<div class="list">${groups}</div>` : ""}</div>${left ? "" : buttons}`;
  }

  /** Like the device's container card: "Refilled" (a tracked container) and "Edit" (size and content). */
  _containerButtons(p) {
    const e = p.ents;
    if (!e.container_capacity || !st(this._hass, e.container_capacity)) return "";
    const ct = containerOf(this._hass, p);
    const dis = this._busy || !usable(this._hass, e.container_capacity) ? "disabled" : "";
    return `<div class="ct-actions">
        ${ct.tracked && e.refill ? `<button class="btn" data-act="refill" ${dis}>${esc(this.t("refillBtn"))}</button>` : ""}
        <button class="btn" data-act="ct-edit" ${dis}>${esc(this.t("editContainer"))}</button>
      </div>`;
  }

  _input(el) { if (this._dialog === "container") { this._form[el.dataset.f] = el.value; this._form.err = null; } }

  _saveContainer(p) {
    const f = this._form;
    const capText = String(f.cap ?? "").trim();
    const remText = String(f.rem ?? "").trim();
    const cap = capText === "" ? 0 : parse(capText);
    const rem = remText === "" ? cap : parse(remText);
    if (cap === null || rem === null || cap < 0 || rem < 0) { f.err = this.t("invalidAmount"); this._renderDialog(); return; }
    if (cap > 0 && rem > cap) { f.err = this.t("pContainer"); this._renderDialog(); return; }
    this._closeDialog();
    const data = { device_id: p.device_id, capacity: cap, ...(cap > 0 ? { remaining: rem } : {}) };
    this._refill(p, () => call(this._hass, "set_container", data), cap > 0 && rem > 0, this.t("saved"));
  }

  // A new amount ends the count since empty: offer to make up what the aquarium missed
  async _refill(p, fn, filled, ok) {
    const ct = containerOf(this._hass, p);
    const since = ct.since;
    const done = await this._do(fn, ok);
    if (done && filled && since > 0) this._offerCatchUp(p, since, ct.sinceDoses, ct.paused || ct.onEmpty === "pause");
  }

  // as a boost over the scheduled doses (a running boost is replaced and its rest included), in the
  // unit of the boost card. Days: as many as it takes that each gets at most the plan's daily amount
  // on top, at least up to the next dose. Doses: each gets at most a normal dose on top.
  _offerCatchUp(p, since, doses, paused) {
    const hass = this._hass;
    const e = p.ents;
    const plan = planOf(hass, p);
    const nextIso = val(hass, e.next_dose);
    const dosesTxt = dosesText(hass, doses);
    if (val(hass, e.mode) !== "auto" || !plan || !nextIso) {
      this._note(this.t("cuNoPlan", { ml: fmt(since, 2), doses: dosesTxt }));
      return;
    }
    const boostRest = isOn(hass, e.boost_active) || (num(val(hass, e.boost_remaining)) || 0) > 0 ? num(val(hass, e.boost_remaining)) || 0 : 0;
    const total = round2(since + boostRest);
    const by = boostUnit(plan);
    let n;
    let point;
    let top;
    if (by === "days") {
      const toNext = Math.ceil((new Date(nextIso).getTime() - Date.now()) / 86400000) || 1;
      n = Math.min(30, Math.max(1, toNext, Math.ceil(total / (plan.day_ml > 0 ? plan.day_ml : total) - 1e-9)));
      point = n === 1 ? this.t("cuPlan1", { total: fmt(total, 2) }) : this.t("cuPlan", { total: fmt(total, 2), d: n, ml: fmt(total / n, 2) });
      top = plan.day_ml + total / n;
    } else {
      const dose = plan.day_doses > 0 && plan.day_ml > 0 ? plan.day_ml / plan.day_doses : total;
      n = Math.min(MAX_BOOST_DOSES, Math.max(1, Math.ceil(total / dose - 1e-9)));
      point = n === 1 ? this.t("cuDose1", { total: fmt(total, 2) }) : this.t("cuDoses", { total: fmt(total, 2), n, ml: fmt(total / n, 2) });
      top = boostDay(plan, total, n);
    }
    const points = [point];
    if (boostRest > 0) points.push(this.t("cuBoost", { ml: fmt(boostRest, 2) }));
    const limit = num(val(hass, e.daily_limit));
    if (limit > 0 && top > limit) points.push(this.t("boostLimit", { p: fmt(top, 2), l: fmt(limit, 2) }));
    this._openDialog("catchup", {
      total, by, n, points, adjust: boostRest === 0,
      text: this.t(paused ? "cuText_pause" : "cuText_continue", { ml: fmt(since, 2), doses: dosesTxt }),
    });
  }

  _dialogHtml() {
    if (this._dialog === "catchup") {
      const f = this._form;
      return `<div class="dtitle">${esc(this.t("cuTitle"))}</div><div class="dhint">${esc(f.text)}</div>
        <ul class="points">${f.points.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cuNo"))}</button>
          ${f.adjust ? `<button class="btn" data-act="cu-adjust">${esc(this.t("cuAdjust"))}</button>` : ""}
          <button class="btn primary" data-act="cu-go">${esc(this.t("cuOk"))}</button></div>`;
    }
    if (this._dialog === "container") {
      const f = this._form;
      return `<div class="dtitle">${esc(this.t("containerEditTitle"))}</div><div class="dhint">${esc(this.t("capacityHint"))}</div>
        <div class="dbody">
          <div class="row"><span>${esc(this.t("capacity"))}</span><span class="ctl"><input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="cap" value="${esc(f.cap ?? "")}"><span class="unit">ml</span></span></div>
          <div class="row"><span>${esc(this.t("contentNow"))}</span><span class="ctl"><input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="rem" value="${esc(f.rem ?? "")}"><span class="unit">ml</span></span></div>
          ${f.err ? `<div class="error">${esc(f.err)}</div>` : ""}
        </div>
        <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cancel"))}</button>
          <button class="btn primary" data-act="ct-save">${esc(this.t("save"))}</button></div>`;
    }
    return "";
  }

  _row(p, key, how) {
    const hass = this._hass;
    const eid = p.ents[key];
    const s = st(hass, eid);
    if (!s) return "";
    const v = val(hass, eid);
    const ct = containerOf(hass, p);
    let text;
    if (v === null) text = "–";
    else if (how === "time") text = fmtTime(v);
    else if (how === "date") text = fmtDate(v);
    else if (how === "limit" && num(v) === 0) text = this.t("limitOff");
    else if (how === "boost" && !isOn(hass, p.ents.boost_active)) return "";
    else if (how === "since" && !ct.empty && !(num(v) > 0)) return "";
    else if (how === "days" && ct.tracked) { // whole days like the overview: "< 1 day" while some is left
      const days = ct.empty ? 0 : num(attr(hass, eid, "exact_days")) ?? num(v) ?? 0;
      const whole = Math.floor(days);
      text = !ct.empty && days < 1 ? this.t("lessDay") : whole === 1 ? this.t("day1") : this.t("daysN", { n: fmt(whole, 0) });
    }
    // millilitres up to two decimals without trailing zeros, like the card's other amounts (Home Assistant's
    // display precision is a fixed count, and a number shows the device's raw value, "1500.0")
    else if (s.attributes.unit_of_measurement === "mL") text = `${fmt(num(v))} mL`;
    else text = hass.formatEntityState ? hass.formatEntityState(s) : `${v}${s.attributes.unit_of_measurement ? ` ${s.attributes.unit_of_measurement}` : ""}`;
    if (how === "time" && key === "next_dose") {
      const ml = num(attr(hass, eid, "ml"));
      if (v !== null && ml !== null) text += ` · ${fmt(ml)} ml`;
    }
    if (how === "since" && ct.sinceDoses) text += ` (${dosesText(hass, ct.sinceDoses)})`;
    return `<div class="kv" data-act="more" data-e="${esc(eid)}" role="button" tabindex="0"><span class="k">${esc(this._label(p, s))}</span><span class="v">${esc(text)}</span></div>`;
  }

  /**
   * The entity's name in the user's language (the integration's translation; Home Assistant's own
   * names follow the server language), else the registry name, else the friendly name without the pump.
   */
  _label(p, s) {
    const hass = this._hass;
    const reg = hass.entities && hass.entities[s.entity_id];
    const key = reg && reg.translation_key;
    const tr = key && hass.localize && hass.localize(`component.${DOMAIN}.entity.${s.entity_id.split(".")[0]}.${key}.name`);
    if (tr) return tr;
    if (reg && reg.name) return reg.name;
    const name = String(s.attributes.friendly_name || s.entity_id);
    const dev = this._hass.devices && this._hass.devices[p.device_id];
    const devName = dev && (dev.name_by_user || dev.name);
    return devName && name.startsWith(`${devName} `) ? name.slice(devName.length + 1) : name;
  }

  _act(act, el) {
    const p = this._pump();
    if (act === "more" || act === "open") {
      const entityId = act === "more" ? el.dataset.e : p && p.ents.activity;
      if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } }));
      return;
    }
    if (!p) return;
    if (act === "refill") {
      if (p.ents.refill) this._refill(p, () => setEntity(this._hass, p.ents.refill), true, this.t("refilledOk"));
    } else if (act === "ct-edit") {
      const ct = containerOf(this._hass, p);
      this._openDialog("container", { cap: ct.tracked ? fmtPlain(ct.cap) : "", rem: ct.tracked ? fmtPlain(Math.max(0, ct.rem ?? 0)) : "" });
    } else if (act === "ct-save") this._saveContainer(p);
    else if (act === "cancel") this._closeDialog();
    else if (act === "cu-go") {
      const f = this._form;
      this._closeDialog();
      this._do(() => call(this._hass, "start_boost", { device_id: p.device_id, amount: f.total, [f.by]: f.n }), this.t("cuStarted"));
    } else if (act === "cu-adjust") {
      const f = this._form;
      this._closeDialog();
      // after the dialog has closed and given the focus back
      setTimeout(() => window.dispatchEvent(new CustomEvent("lgal-boost-prefill", { detail: { device_id: p.device_id, ml: f.total, by: f.by, n: f.n } })), 0);
    } else super._act(act, el);
  }
}

LgalDoserPumpCard.css = LgalDoserCard.css + `
  .card { container-type: inline-size; }
  .info { display: grid; grid-template-columns: minmax(150px, 190px) 1fr; gap: 8px 16px; align-items: start; }
  @container (max-width: 420px) { .info { grid-template-columns: 1fr; } }
  .info.solo { grid-template-columns: 1fr; }
  .left .pump { cursor: pointer; }
  .list { display: flex; flex-direction: column; min-width: 0; }
  .grp { font-size: .8em; font-weight: var(--ha-font-weight-medium, 500); color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: .04em;
    margin: 10px 4px 2px; }
  .grp:first-child { margin-top: 0; }
  .kv { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 5px 4px; border-radius: var(--ha-border-radius-md, 8px);
    cursor: pointer; font-size: var(--ha-font-size-m, 14px); outline: none; }
  .kv:hover, .kv:focus-visible { background: color-mix(in srgb, var(--primary-text-color) 6%, transparent); }
  .kv .k { color: var(--secondary-text-color); min-width: 0; }
  .kv .v { text-align: right; font-weight: var(--ha-font-weight-medium, 500); overflow-wrap: anywhere; }
  .ct-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; margin-top: 4px; }
  .ct-actions .btn { padding: 5px 12px; font-size: .92em; }
  .info.solo + .ct-actions { justify-content: flex-end; margin-top: 8px; }
  ul.points { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 6px; font-size: .92em; }
`;

// -- manual dosing card ------------------------------------------------------------------------

class LgalDoserManualCard extends LgalBase {
  // like the device: amount, speed and "Dose"; filling and emptying the tube are in the consumption card
  static display = ["show_title", "show_speed", "show_usage", "confirm"];
  static confirmDialogs = ["confirm", "ask"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("manualTitle")} · ${pumpName(this._hass, p)}` : this.t("manualTitle")); }
  _configChanged() { this._amount = null; this._tier = null; }
  _signature() {
    const p = this._pump();
    if (!p) return "none";
    const e = p.ents;
    return [e.activity, e.mode, e.speed, e.dose_amount, e.next_dose, e.dosed_today, e.daily_limit, e.container_empty, e.since_empty, e.on_empty]
      .map((x) => { const s = st(this._hass, x); return s && [s.state, s.last_updated]; })
      .concat([this._amount, this._tier]);
  }

  _amountValue(p) { return this._amount ?? val(this._hass, p.ents.dose_amount) ?? "1"; }

  // the device refuses every dose while its container is empty and the pump set to pause
  _blocked(p) {
    const hass = this._hass;
    const ct = containerOf(hass, p);
    return val(hass, p.ents.mode) === "disabled" || (val(hass, p.ents.activity) || "idle") !== "idle" || (ct.empty && (ct.paused || ct.onEmpty === "pause"));
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const hass = this._hass;
    const e = p.ents;
    const activity = val(hass, e.activity) || "idle";
    const mode = val(hass, e.mode);
    const tier = this._tier || val(hass, e.speed) || "medium";
    const amount = parse(this._amountValue(p));
    const ok = amount !== null && amount >= MIN_DOSE;
    const queued = attr(hass, e.next_dose, "queued");
    const used = num(val(hass, e.dosed_today));
    const limit = num(val(hass, e.daily_limit));
    const ct = containerOf(hass, p);
    let empty = "";
    if (ct.empty) {
      const pause = ct.paused || ct.onEmpty === "pause";
      empty = `<div class="alert ${pause ? "err" : "warn"}">${esc(pause ? this.t("emptyPaused") : this.t("container_empty"))}${ct.since > 0 ? `<br>${esc(sinceText(hass, ct))}` : ""}</div>`;
    }
    // a dose by hand (this or another card, the device's web UI, an automation) with progress and stop;
    // a dose by schedule or boost shows in the overview, "Dose" just waits for it
    const byHand = activity === "dosing" && !AUTO_TRIGGERS.includes(attr(hass, e.activity, "trigger"));
    return `
      ${byHand ? this._running(p) : ""}
      ${queued ? `<div class="row"><span class="hint">${esc(this.t("queued"))}</span>${activity === "idle" ? this._stopButton() : ""}</div>` : ""}
      ${mode === "disabled" ? `<div class="alert warn">${esc(this.t("pumpOff"))}</div>` : ""}
      ${empty}
      <div class="row"><span>${esc(this.t("amount"))}</span>
        <span class="ctl"><input class="num ${ok || this._amount === null ? "" : "bad"}" type="number" inputmode="decimal" min="${MIN_DOSE}" step="any" data-f="amount" value="${esc(this._amountValue(p))}"><span class="unit">ml</span></span></div>
      ${e.speed && this._on("show_speed") ? `<div class="row"><span>${esc(this.t("speed"))}</span>${this._speedChips(tier)}</div>` : ""}
      <div class="actions">
        ${used !== null && this._on("show_usage") ? `<span class="hint spacer">${esc(this.t("usedToday", { used: fmt(used) }))}${limit ? ` · ${esc(this.t("limit", { limit: fmt(limit) }))}` : ""}</span>` : ""}
        <button class="btn primary" data-act="confirm" ${this._busy || !ok || this._blocked(p) ? "disabled" : ""}>${esc(this.t("doseBtn"))}</button>
      </div>`;
  }

  _input(el) {
    if (el.dataset.f !== "amount") return;
    this._amount = el.value;
    const amount = parse(el.value);
    const ok = amount !== null && amount >= MIN_DOSE;
    el.classList.toggle("bad", !ok);
    const btn = this._root.querySelector('[data-act="confirm"]');
    const p = this._pump();
    if (btn && p) btn.disabled = this._busy || !ok || this._blocked(p);
  }

  async _dose(p, data) {
    this._busy = true;
    this._msg = null;
    this._render(true);
    try {
      // no toast from Home Assistant: the card shows the error or asks about the lock time itself
      await this._hass.callService(DOMAIN, "dose", data, undefined, false);
      this._busy = false;
      this._note(this.t("done"));
    } catch (err) {
      this._busy = false;
      if (!data.lock && errKey(err) === "err_collision_lock_ask") {
        // the doser's lock policy "ask": wait for the lock time or dose anyway
        const ph = err.translation_placeholders || {};
        this._render(true);
        this._openDialog("ask", { data, pump: ph.pump, retry: ph.retry });
        return;
      }
      this._note(errText(err), true);
    }
  }

  _act(act, el) {
    const p = this._pump();
    if (!p) return;
    const hass = this._hass;
    if (act === "tier") { this._tier = el.dataset.v; this._render(true); }
    else if (act === "stop") this._do(() => call(hass, "stop", { device_id: p.device_id }));
    else if (act === "confirm" && this._on("confirm")) this._openDialog("confirm");
    else if (act === "cancel") this._closeDialog();
    else if (act === "go" || act === "confirm") {
      this._closeDialog();
      const amount = parse(this._amountValue(p));
      const speed = this._tier || val(hass, p.ents.speed);
      if (p.ents.dose_amount) setEntity(hass, p.ents.dose_amount, amount).catch(() => {});
      this._dose(p, { device_id: p.device_id, amount, ...(speed && TIERS.includes(speed) ? { speed } : {}) });
    } else if (act === "lock") {
      const data = this._form.data;
      this._closeDialog();
      if (data) this._dose(p, { ...data, lock: el.dataset.v });
    }
  }

  _askAt(retry) {
    if (!retry || retry === "-") return "";
    const day = retry.slice(0, 10);
    const time = retry.slice(11, 16);
    if (!time) return retry;
    return day === localDate() ? time : fmtTime(`${day}T${time}:00`);
  }

  _dialogHtml() {
    const p = this._pump();
    if (!p) return "";
    if (this._dialog === "ask") {
      const d = pickDoser(this._hass, p.device_id);
      const other = d && d.pumps.get(Number(this._form.pump));
      const name = other ? pumpName(this._hass, other) : this.t("pump", { n: this._form.pump || "?" });
      const at = this._askAt(this._form.retry);
      const text = at ? this.t("askUntil", { p: name, at }) : this.t("askRunning", { p: name });
      return `<div class="dtitle">${esc(this.t("askTitle"))}</div>
        <div class="dhint">${esc(text)}</div>
        <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cancel"))}</button>
          <button class="btn danger" data-act="lock" data-v="override">${esc(this.t("askOver"))}</button>
          <button class="btn primary" data-act="lock" data-v="queue">${esc(at ? this.t("askWait", { at }) : this.t("askAfter"))}</button></div>`;
    }
    const tier = this._tier || val(this._hass, p.ents.speed) || "medium";
    return `<div class="dtitle">${esc(this.t("confirmTitle"))}</div>
      <div class="dhint">${esc(this.t("confirmText", { ml: fmt(parse(this._amountValue(p))), speed: this.t(tier) }))}</div>
      <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cancel"))}</button>
        <button class="btn primary" data-act="go">${esc(this.t("start"))}</button></div>`;
  }
}

// -- consumption card --------------------------------------------------------------------------

/**
 * Like the device's own "Usage" card: daily limit, last run, dosed in total and the pump tube, then
 * fill and empty the tube by holding a button and "Pump tube replaced".
 */
class LgalDoserUsageCard extends LgalBase {
  static display = ["show_title", "show_limit", "show_last", "show_total", "show_tube", "show_prime", "show_drain"];
  static confirmDialogs = ["tube"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("usageTitle")} · ${pumpName(this._hass, p)}` : this.t("usageTitle")); }
  _signature() {
    const p = this._pump();
    if (!p) return "none";
    const e = p.ents;
    return [e.activity, e.mode, e.daily_limit, e.last_result, e.total_dosed, e.tube_hours, e.tube_wear, e.tube_replaced]
      .map((x) => { const s = st(this._hass, x); return s && [s.state, s.last_updated]; });
  }

  _kv(label, value, extra = "") {
    return `<div class="kv"><span class="k">${esc(label)}</span><span class="v">${esc(value)}</span></div>${extra}`;
  }

  _lastRun(p) {
    const hass = this._hass;
    const eid = p.ents.last_result;
    const s = st(hass, eid);
    const result = val(hass, eid);
    if (!s || result === null) return this.t("lastNone");
    const act = s.attributes.activity;
    const done = num(s.attributes.done_ml);
    const resultText = motorOpen(hass, p) ? this.t("run_motor_open") : hass.formatEntityState ? hass.formatEntityState(s) : result;
    return [act ? this.t(`run_${act}`) : "", done !== null ? `${fmt(done, 2)} ml` : "", resultText].filter(Boolean).join(" · ");
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const hass = this._hass;
    const e = p.ents;
    const on = (k) => this._on(k);
    const mode = val(hass, e.mode);
    const activity = val(hass, e.activity) || "idle";
    const limit = num(val(hass, e.daily_limit));
    const total = num(val(hass, e.total_dosed));
    const tubeH = num(val(hass, e.tube_hours));
    const tubeLimit = num(attr(hass, e.tube_hours, "limit_h"));
    const wear = num(val(hass, e.tube_wear)) ?? (tubeH !== null && tubeLimit ? (100 * tubeH) / tubeLimit : null);
    const rows = [
      on("show_limit") && e.daily_limit ? this._kv(this.t("dailyLimit"), limit ? `${fmt(limit, 2)} ml` : this.t("limitOff")) : "",
      on("show_last") && e.last_result ? this._kv(this.t("lastRun"), this._lastRun(p)) : "",
      on("show_total") && e.total_dosed ? this._kv(this.t("totalDosed"), total === null ? "–" : `${fmt(total, 2)} ml`) : "",
      on("show_tube") && e.tube_hours ? this._kv(this.t("tube"), tubeH === null ? "–" : this.t("tubeHours", { h: fmt(tubeH, 1), limit: fmt(tubeLimit, 0) }),
        wear !== null ? `<div class="bar tube"><i style="width:${Math.min(100, Math.max(0, wear))}%;${wear >= 100 ? "background:var(--error-color)" : wear >= 80 ? "background:var(--warning-color)" : ""}"></i></div>` : "") : "",
    ].join("");
    // fill / empty: not while the pump is off or busy with something else
    const holdOff = (kind) => mode === "disabled" || (activity !== "idle" && !(this._ownHold(activity) && activity === kind));
    const holds = [on("show_prime") ? this._holdButton(holdOff("priming"), "prime") : "", on("show_drain") ? this._holdButton(holdOff("draining"), "drain") : ""].filter(Boolean);
    const running = this._ownHold(activity) ? this._running(p) : "";
    const reset = on("show_tube") && e.tube_replaced ? `<button class="btn wide" data-act="tube" ${this._busy ? "disabled" : ""}>${esc(this.t("tubeReset"))}</button>` : "";
    return `
      ${rows ? `<div class="list">${rows}</div>` : ""}
      ${holds.length ? `<div class="holds ${holds.length === 1 ? "one" : ""}">${holds.join("")}</div><div class="hint">${esc(this.t(on("show_drain") ? "holdHint" : "primeHint"))}</div>` : ""}
      ${running}
      ${reset}`;
  }

  _act(act) {
    const p = this._pump();
    if (!p) return;
    if (act === "stop") this._do(() => call(this._hass, "stop", { device_id: p.device_id }), false);
    else if (act === "tube") this._openDialog("tube");
    else if (act === "cancel") this._closeDialog();
    else if (act === "tube-go") { this._closeDialog(); this._do(() => setEntity(this._hass, p.ents.tube_replaced), this.t("tubeResetOk")); }
  }

  _dialogHtml() {
    return `<div class="dtitle">${esc(this.t("tubeReset"))}</div><div class="dhint">${esc(this.t("tubeConfirm"))}</div>
      <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cancel"))}</button><button class="btn primary destructive" data-act="tube-go">${esc(this.t("confirm"))}</button></div>`;
  }
}

LgalDoserUsageCard.css = `
  .list { display: flex; flex-direction: column; }
  .kv { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 5px 0; font-size: var(--ha-font-size-m, 14px); }
  .kv .k { color: var(--secondary-text-color); min-width: 0; }
  .kv .v { text-align: right; font-weight: var(--ha-font-weight-medium, 500); overflow-wrap: anywhere; }
  .bar.tube { margin: 0 0 6px; }
  .holds { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 4px; }
  .holds.one { grid-template-columns: 1fr; }
  .holds .btn { padding: 10px 12px; }
  .btn.wide { width: 100%; }
`;

// -- schedule card -----------------------------------------------------------------------------

class LgalDoserScheduleCard extends LgalBase {
  static display = ["show_title", "show_bar", "show_wizards", "show_days", "show_power_loss"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("scheduleTitle")} · ${pumpName(this._hass, p)}` : this.t("scheduleTitle")); }
  _configChanged() { this._draft = null; this._dirty = false; this._saved = false; }
  getCardSize() { return 5; }

  _signature() {
    const p = this._pump();
    if (!p) return "none";
    const s = st(this._hass, p.ents.schedule);
    return [s && s.last_updated, val(this._hass, p.ents.name), this._dirty && this._draft, this._dirty, this._saved, Math.floor(Date.now() / 60000)];
  }

  _grid(p) { return attr(this._hass, p.ents.schedule, "grid_min") || 5; }

  _fromState(p) {
    const hass = this._hass;
    const a = st(hass, p.ents.schedule)?.attributes || {};
    return {
      kind: val(hass, p.ents.schedule) || "none",
      ml: a.ml ?? 10, count: a.count ?? 4, start: a.start || "08:00", end: a.end || "20:00",
      times: (a.times && a.times.length ? a.times : [{ time: "09:00", ml: 1 }]).map((x) => ({ time: x.time, ml: x.ml })),
      days: { mode: "daily", weekdays: [...WEEKDAYS], every: 2, anchor: localDate(), ...(a.days || {}) },
      power_loss: a.power_loss || "skip_missed", catch_up_min: a.catch_up_min || 60,
    };
  }

  _ensureDraft(p) {
    if (!this._draft || !this._dirty) this._draft = this._fromState(p);
    if (!Array.isArray(this._draft.days.weekdays) || !this._draft.days.weekdays.length) this._draft.days.weekdays = [...WEEKDAYS];
    return this._draft;
  }

  _doses(d, grid) {
    if (d.kind === "spread") return spreadSlots(d, grid);
    if (d.kind === "times") return d.times.filter((x) => validTime(x.time) && num(x.ml) !== null).map((x) => ({ time: x.time, ml: num(x.ml) })).sort((a, b) => hm(a.time) - hm(b.time));
    return [];
  }

  _problems(d) {
    const out = [];
    if (d.kind === "spread") {
      const n = Number(d.count);
      if (!Number.isInteger(n) || n < 1 || n > MAX_SPREAD) out.push(this.t("pCount", { max: MAX_SPREAD }));
      if (!validTime(d.start) || (n > 1 && !validTime(d.end))) out.push(this.t("pTime"));
      else if (n > 1 && hm(d.end) <= hm(d.start)) out.push(this.t("pEnd"));
      if (!(num(d.ml) > 0) || (n >= 1 && num(d.ml) / n < MIN_DOSE - 1e-9)) out.push(this.t("pAmount"));
    } else if (d.kind === "times") {
      if (!d.times.length || d.times.length > MAX_TIMES) out.push(this.t("pCount", { max: MAX_TIMES }));
      if (d.times.some((x) => !validTime(x.time))) out.push(this.t("pTime"));
      if (d.times.some((x) => !(num(x.ml) >= MIN_DOSE))) out.push(this.t("pAmount"));
      const seen = new Set();
      if (d.times.some((x) => seen.size === seen.add(x.time).size)) out.push(this.t("pDup"));
    }
    if (d.kind !== "none") {
      if (d.days.mode === "weekdays" && !d.days.weekdays.length) out.push(this.t("pWeekdays"));
      if (d.days.mode === "interval") {
        const every = Number(d.days.every);
        if (!Number.isInteger(every) || every < 1 || every > 30) out.push(this.t("pEvery"));
        if (!/^\d{4}-\d{2}-\d{2}$/.test(d.days.anchor || "")) out.push(this.t("pAnchor"));
      }
      const cu = Number(d.catch_up_min);
      if (d.power_loss === "catch_up_window" && (!Number.isInteger(cu) || cu < 1 || cu > 1440)) out.push(this.t("pCatch"));
    }
    return out;
  }

  _document() {
    const d = this._draft;
    if (d.kind === "none") return { kind: "none" };
    const days = { mode: d.days.mode };
    if (d.days.mode === "weekdays") days.weekdays = WEEKDAYS.filter((w) => d.days.weekdays.includes(w));
    if (d.days.mode === "interval") { days.every = Number(d.days.every); days.anchor = d.days.anchor; }
    const doc = { kind: d.kind, days, power_loss: d.power_loss, catch_up_min: Number(d.catch_up_min) || 0 };
    if (d.kind === "spread") Object.assign(doc, { ml: num(d.ml), count: Number(d.count), start: d.start, ...(Number(d.count) > 1 ? { end: d.end } : {}) });
    else doc.times = d.times.map((x) => ({ time: x.time, ml: num(x.ml) })).sort((a, b) => hm(a.time) - hm(b.time));
    return doc;
  }

  _summary(d, doses) {
    if (d.kind === "none") return esc(this.t("summaryNone"));
    if (!doses.length) return esc(this.t("summaryEmpty"));
    const times = doses.map((x) => x.time);
    const parts = [`${doses.length} ${esc(this.t(doses.length === 1 ? "doseOne" : "doseMany"))}`];
    parts.push(times.length === 1 ? esc(times[0]) : `${esc(times[0])}–${esc(times[times.length - 1])}`);
    if (doses.length > 1) {
      const groups = new Map();
      for (const x of doses) { const k = round2(x.ml); groups.set(k, (groups.get(k) || 0) + 1); }
      const sorted = [...groups].sort((a, b) => b[0] - a[0]);
      if (sorted.length === 1) parts.push(esc(this.t("each", { ml: fmt(sorted[0][0]) })));
      else if (sorted.length === 2) parts.push(sorted.map(([ml, n]) => `${n}× ${fmt(ml)} ml`).join(" + "));
      else parts.push(esc(this.t("varied", { a: fmt(sorted[sorted.length - 1][0]), b: fmt(sorted[0][0]) })));
    }
    const total = doses.reduce((a, x) => a + x.ml, 0);
    parts.push(`<strong>${esc(this.t("dailyTotal"))}: ${fmt(total)} ml</strong>`);
    return parts.join(" · ");
  }

  _bar(p, d, doses) {
    const hass = this._hass;
    const today = attr(hass, p.ents.schedule, "today") || {};
    const deviceSlots = today.slots || [];
    const now = new Date();
    const nowMin = now.getHours() * 60 + now.getMinutes();
    const marks = (list, cls) => list.map((x) => `<i class="${cls} ${hm(x.time) < nowMin ? "past" : ""}" style="left:${(hm(x.time) / 1440) * 100}%" title="${esc(x.time)} · ${fmt(x.ml)} ml"></i>`).join("");
    const draftTotal = doses.reduce((a, x) => a + x.ml, 0);
    return `<div class="day">
        <div class="track"><div class="lane">${this._dirty ? marks(deviceSlots, "dev") + marks(doses, "draft") : marks(deviceSlots, "draft")}
          <span class="cursor" style="left:${(nowMin / 1440) * 100}%"></span></div></div>
        <div class="ticks">${[0, 6, 12, 18, 24].map((h) => `<span style="left:${(h / 24) * 100}%">${h}</span>`).join("")}</div>
        <div class="hint small">${esc(this.t("todayBar", { ml: fmt(today.ml ?? 0) }))}${this._dirty ? ` · ${esc(this.t("draftBar", { ml: fmt(draftTotal) }))}` : ""}</div>
      </div>`;
  }

  _dayChips(d, act = "day") {
    const on = d.days.mode === "daily" ? WEEKDAYS : d.days.weekdays;
    const wd = this.t("wd");
    return `<div class="chips days">${WEEKDAYS.map((w, i) => `<button class="chip ${on.includes(w) ? "on" : ""}" data-act="${act}" data-v="${w}">${esc(wd[i])}</button>`).join("")}</div>`;
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const d = this._ensureDraft(p);
    const grid = this._grid(p);
    const doses = this._doses(d, grid);
    const problems = this._problems(d);
    const plText = d.power_loss === "catch_up_window" ? this.t("catch_up_window", { n: d.catch_up_min }) : this.t("skip_missed");
    const has = d.kind !== "none" && doses.length > 0;
    return `
      ${this._dirty || this._saved ? `<div class="toprow"><span class="badge ${this._dirty ? "dirty" : "saved"}">${esc(this.t(this._dirty ? "unsaved" : "saved"))}</span></div>` : ""}
      ${this._on("show_bar") ? this._bar(p, d, doses) : ""}
      ${this._on("show_wizards") ? `<div class="wizards">
        <button class="link" data-act="w-new">${esc(this.t("wizardNew"))}</button>
        <button class="link" data-act="w-total" ${has ? "" : "disabled"} title="${has ? "" : esc(this.t("needsDoses"))}">${esc(this.t("wizardTotal"))}</button>
        <button class="link" data-act="w-count" ${has ? "" : "disabled"} title="${has ? "" : esc(this.t("needsDoses"))}">${esc(this.t("wizardCount"))}</button>
      </div>` : ""}
      <div class="row summary"><div>${this._summary(d, doses)}
          ${d.kind !== "none" && this._on("show_power_loss") ? `<div class="hint small">${esc(this.t("afterPowerCut"))}: ${esc(plText)}</div>` : ""}</div>
        <button class="link" data-act="edit">${esc(this.t("edit"))}</button></div>
      ${d.kind !== "none" && this._on("show_days") ? `<div class="row"><span class="muted">${esc(this.t("activeOn"))}</span>
        ${d.days.mode === "interval"
          ? `<span class="ctl">${esc(this.t("everyN", { n: d.days.every, date: fmtDate(`${d.days.anchor}T12:00:00`) }))}</span>`
          : this._dayChips(d)}</div>` : ""}
      ${problems.length && this._dirty ? `<div class="error">${problems.map(esc).join(" · ")}</div>` : ""}
      <div class="actions">
        <button class="btn" data-act="reload" ${this._busy ? "disabled" : ""}>${esc(this.t("reload"))}</button>
        <button class="btn primary" data-act="save" ${this._busy || !this._dirty || problems.length ? "disabled" : ""}>${esc(this.t("saveSchedule"))}</button>
      </div>`;
  }

  _changed(dialogToo = false) {
    this._dirty = true;
    this._saved = false;
    this._msg = null;
    this._render(true);
    if (dialogToo) this._renderDialog(); else this._dialogLive();
  }

  _toggleDay(w) {
    const d = this._draft;
    const set = new Set(d.days.mode === "daily" ? WEEKDAYS : d.days.weekdays);
    if (set.has(w)) { if (set.size === 1) return; set.delete(w); } else set.add(w);
    d.days.weekdays = WEEKDAYS.filter((x) => set.has(x));
    d.days.mode = set.size === 7 ? "daily" : "weekdays";
  }

  // "New schedule": evenly over the whole day (from the start time) or up to an end time
  _build(total, count, startMin, endMin, grid) {
    if (!(total > 0) || !Number.isInteger(count) || count < 1 || count > MAX_SPREAD || startMin === null) return null;
    if (total / count < MIN_DOSE - 1e-9) return null;
    if (count === 1) return { kind: "spread", ml: round2(total), count: 1, start: hmText(startMin), end: hmText(startMin) };
    let start = startMin;
    let end;
    if (endMin === null) {
      const interval = 1440 / count;
      start = Math.round((startMin % interval) / grid) * grid;
      end = Math.floor((start + interval * (count - 1)) / grid) * grid;
      if (end > 1439) end = Math.floor(1439 / grid) * grid;
    } else {
      end = endMin;
      if (end <= start) return null;
    }
    return { kind: "spread", ml: round2(total), count, start: hmText(start), end: hmText(end) };
  }

  _wizardResult(p) {
    const f = this._form;
    const d = this._draft;
    const grid = this._grid(p);
    if (this._dialog === "w-new") {
      const start = validTime(f.start) ? hm(f.start) : null;
      const end = f.useEnd ? (validTime(f.end) ? hm(f.end) : -1) : null;
      if (end === -1) return null;
      return this._build(parse(f.total), Number(f.count), start, end, grid);
    }
    const doses = this._doses(d, grid);
    const total = doses.reduce((a, x) => a + x.ml, 0);
    if (this._dialog === "w-total") {
      const target = parse(f.total);
      if (!(target > 0)) return null;
      if (d.kind === "spread") return Number(d.count) && target / Number(d.count) >= MIN_DOSE - 1e-9 ? { ml: round2(target) } : null;
      const cents = Math.round(target * 100);
      const raw = d.times.map((x) => (total > 0 ? (num(x.ml) * cents) / total : cents / d.times.length));
      const out = raw.map(Math.floor);
      let left = cents - out.reduce((a, b) => a + b, 0);
      raw.map((v, i) => [v - Math.floor(v), i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left > 0) { out[i] += 1; left -= 1; } });
      if (out.some((c) => c / 100 < MIN_DOSE)) return null;
      return { times: d.times.map((x, i) => ({ time: x.time, ml: out[i] / 100 })) };
    }
    if (this._dialog === "w-count") {
      const count = Number(f.count);
      if (d.kind === "spread") {
        if (!Number.isInteger(count) || count < 1 || count > MAX_SPREAD || num(d.ml) / count < MIN_DOSE - 1e-9) return null;
        return { count, ...(count > 1 && !(validTime(d.end) && hm(d.end) > hm(d.start)) ? { end: hmText(Math.min(1435, hm(d.start) + 12 * 60)) } : {}) };
      }
      const first = doses.length ? hm(doses[0].time) : 480;
      const last = doses.length ? hm(doses[doses.length - 1].time) : first;
      return this._build(total, count, first, count > 1 && last > first ? last : null, grid);
    }
    return null;
  }

  _splitLine(total, count) {
    if (!(total > 0) || !Number.isInteger(count) || count < 1) return "";
    const { base, extra } = splitTotal(total, count);
    return extra === 0 ? this.t("splitEven", { n: count, ml: fmt(base / 100) })
      : this.t("splitMixed", { a: extra, ma: fmt((base + 1) / 100), b: count - extra, mb: fmt(base / 100) });
  }

  _preview(p) {
    const grid = this._grid(p);
    if (this._dialog === "edit") {
      const d = this._draft;
      const doses = this._doses(d, grid);
      const total = doses.reduce((a, x) => a + x.ml, 0);
      const problems = this._problems(d);
      const list = d.kind === "spread" && doses.length ? `${esc(this._splitLine(num(d.ml), Number(d.count)))} · ${doses.map((x) => x.time).join(", ")}` : "";
      return `${list ? `<div class="hint small">${list}</div>` : ""}
        ${d.kind !== "none" ? `<div class="small">${esc(this.t("dailyTotal"))}: <strong>${fmt(total)} ml</strong></div>` : ""}
        ${problems.length ? `<div class="error">${problems.map(esc).join(" · ")}</div>` : ""}`;
    }
    const r = this._wizardResult(p);
    if (!r) return "";
    if (this._dialog === "w-new" || (this._dialog === "w-count" && r.kind)) {
      const doses = spreadSlots(r, grid);
      return `<div class="hint small">${esc(this._splitLine(r.ml, r.count))}<br>${doses.map((x) => x.time).join(", ")}</div>`;
    }
    if (this._dialog === "w-count") {
      const doses = spreadSlots({ ...this._draft, ...r }, grid);
      return `<div class="hint small">${esc(this._splitLine(num(this._draft.ml), r.count))}<br>${doses.map((x) => x.time).join(", ")}</div>`;
    }
    return "";
  }

  _dialogLive() {
    const p = this._pump();
    if (!p || !this._dialog) return;
    const prev = this._dlg.querySelector("#dprev");
    if (prev) prev.innerHTML = this._preview(p);
    const apply = this._dlg.querySelector('[data-act="apply"]');
    if (apply) apply.disabled = !this._wizardResult(p);
  }

  _dialogHtml() {
    const p = this._pump();
    if (!p) return "";
    const d = this._draft;
    const f = this._form;
    const grid = this._grid(p);
    const step = `step="${grid * 60}"`;
    const foot = (applyable) => `<div id="dprev"></div><div class="dactions">
        ${applyable ? `<button class="btn" data-act="dclose">${esc(this.t("cancel"))}</button><button class="btn primary" data-act="apply">${esc(this.t("apply"))}</button>`
          : `<button class="btn" data-act="dcancel">${esc(this.t("cancel"))}</button><button class="btn primary" data-act="dclose">${esc(this.t("apply"))}</button>`}</div>`;
    const row = (label, ctl) => `<div class="row"><span>${esc(label)}</span><span class="ctl">${ctl}</span></div>`;
    const chips = (act, cur, items) => `<div class="chips">${items.map(([v, label]) => `<button class="chip ${v === cur ? "on" : ""}" data-act="${act}" data-v="${v}">${esc(label)}</button>`).join("")}</div>`;
    if (this._dialog === "edit") {
      let body = `<div class="row"><span>${esc(this.t("kind"))}</span>${chips("kind", d.kind, [["spread", this.t("kindSpread")], ["times", this.t("kindTimes")], ["none", this.t("kindNone")]])}</div>`;
      if (d.kind === "spread") {
        body += row(this.t("dailyAmount"), `<input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="ml" value="${esc(d.ml)}"><span class="unit">ml</span>`);
        body += row(this.t("doseCount"), `<input class="short" type="number" min="1" max="${MAX_SPREAD}" step="1" data-f="count" value="${esc(d.count)}">`);
        body += row(this.t("firstDose"), `<input type="time" ${step} data-f="start" value="${esc(d.start)}">`);
        if (Number(d.count) > 1) body += row(this.t("lastDose"), `<input type="time" ${step} data-f="end" value="${esc(d.end)}">`);
      } else if (d.kind === "times") {
        body += `<div class="times">${d.times.map((x, i) => `<div class="trow">
            <input type="time" ${step} data-f="t-time" data-i="${i}" value="${esc(x.time)}" aria-label="${esc(this.t("startTime"))}">
            <input class="num" type="number" inputmode="decimal" min="${MIN_DOSE}" step="any" data-f="t-ml" data-i="${i}" value="${esc(x.ml)}" aria-label="ml"><span class="unit">ml</span>
            <button class="icon" data-act="deltime" data-i="${i}" title="${esc(this.t("remove"))}" ${d.times.length <= 1 ? "disabled" : ""}><ha-icon icon="mdi:close"></ha-icon></button>
          </div>`).join("")}</div>
          <div><button class="link" data-act="addtime" ${d.times.length >= MAX_TIMES ? "disabled" : ""}>+ ${esc(this.t("addDose"))}</button></div>`;
      }
      if (d.kind !== "none") {
        body += `<div class="section">${esc(this.t("days"))}</div>`;
        body += chips("daysmode", d.days.mode, [["daily", this.t("daysDaily")], ["weekdays", this.t("daysWeekdays")], ["interval", this.t("daysInterval")]]).replace('class="chips"', 'class="chips left"');
        if (d.days.mode === "weekdays") body += this._dayChips(d, "eday").replace('class="chips days"', 'class="chips days left"');
        if (d.days.mode === "interval") {
          body += row(this.t("every"), `<input class="short" type="number" min="1" max="30" step="1" data-f="every" value="${esc(d.days.every)}"><span class="unit">${esc(this.t("daysUnit"))}</span>`);
          body += row(this.t("from"), `<input type="date" data-f="anchor" value="${esc(d.days.anchor)}">`);
        }
        body += `<div class="section">${esc(this.t("afterPowerCut"))}</div>`;
        body += chips("pl", d.power_loss, [["skip_missed", this.t("skipMissedLong")], ["catch_up_window", this.t("catchUpLong")]]).replace('class="chips"', 'class="chips left"');
        if (d.power_loss === "catch_up_window") body += row(this.t("catchUpWithin"), `<input class="short" type="number" min="1" max="1440" step="1" data-f="catch" value="${esc(d.catch_up_min)}"><span class="unit">min</span>`);
      }
      return `<div class="dtitle">${esc(this.t("editTitle"))}</div><div class="dbody">${body}</div>${foot(false)}`;
    }
    if (this._dialog === "w-new") {
      return `<div class="dtitle">${esc(this.t("newTitle"))}</div><div class="dhint">${esc(this.t("newHint"))}</div><div class="dbody">
        ${row(this.t("totalAmount"), `<input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="w-total" value="${esc(f.total)}"><span class="unit">ml</span>`)}
        ${row(this.t("doseCount"), `<input class="short" type="number" min="1" max="${MAX_SPREAD}" step="1" data-f="w-count" value="${esc(f.count)}">`)}
        ${row(this.t("startTime"), `<input type="time" ${step} data-f="w-start" value="${esc(f.start)}">`)}
        ${row(this.t("useEnd"), `<input type="checkbox" data-f="w-useend" ${f.useEnd ? "checked" : ""}>`)}
        ${f.useEnd ? row(this.t("endTime"), `<input type="time" ${step} data-f="w-end" value="${esc(f.end)}">`) : ""}
      </div>${foot(true)}`;
    }
    if (this._dialog === "w-total") {
      const total = this._doses(d, grid).reduce((a, x) => a + x.ml, 0);
      return `<div class="dtitle">${esc(this.t("totalTitle"))}</div><div class="dhint">${esc(this.t("totalHint"))}</div><div class="dbody">
        ${row(this.t("currentTotal"), `<span>${fmt(total)} ml</span>`)}
        ${row(this.t("newTotal"), `<input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="w-total" value="${esc(f.total)}"><span class="unit">ml</span>`)}
      </div>${foot(true)}`;
    }
    return `<div class="dtitle">${esc(this.t("countTitle"))}</div><div class="dhint">${esc(this.t("countHint"))}</div><div class="dbody">
        ${row(this.t("doseCount"), `<input class="short" type="number" min="1" max="${d.kind === "spread" ? MAX_SPREAD : MAX_SPREAD}" step="1" data-f="w-count" value="${esc(f.count)}">`)}
      </div>${foot(true)}`;
  }

  _openDialog(kind, form) {
    // the editor changes the draft as you type: keep the draft as it was, for "Cancel"
    this._backup = kind === "edit" && !this._dialog ? { draft: JSON.parse(JSON.stringify(this._draft)), dirty: this._dirty, saved: this._saved } : null;
    super._openDialog(kind, form);
    this._dialogLive();
  }
  _dismissDialog() {
    const b = this._dialog === "edit" ? this._backup : null;
    this._backup = null;
    this._closeDialog();
    if (b) { this._draft = b.draft; this._dirty = b.dirty; this._saved = b.saved; this._render(true); }
  }
  _renderDialog() {
    super._renderDialog();
    this._dialogLive();
  }

  _input(el, commit) {
    const p = this._pump();
    if (!p || !this._draft) return;
    const d = this._draft;
    const f = el.dataset.f;
    const v = el.value;
    if (f.startsWith("w-")) {
      if (f === "w-useend") { this._form.useEnd = el.checked; this._renderDialog(); return; }
      this._form[f.slice(2)] = v;
      this._dialogLive();
      return;
    }
    let structural = false;
    if (f === "ml") d.ml = v;
    else if (f === "count") { structural = commit && (Number(v) > 1) !== !!this._dlg.querySelector('[data-f="end"]'); d.count = v === "" ? "" : Number(v); }
    else if (f === "start") d.start = v;
    else if (f === "end") d.end = v;
    else if (f === "every") d.days.every = v === "" ? "" : Number(v);
    else if (f === "anchor") d.days.anchor = v;
    else if (f === "catch") d.catch_up_min = v === "" ? "" : Number(v);
    else if (f === "t-time") d.times[Number(el.dataset.i)].time = v;
    else if (f === "t-ml") d.times[Number(el.dataset.i)].ml = v;
    else return;
    this._changed(structural);
  }

  _act(act, el) {
    const p = this._pump();
    if (!p) return;
    const d = this._ensureDraft(p);
    const grid = this._grid(p);
    const v = el.dataset.v;
    switch (act) {
      case "day": this._toggleDay(v); this._changed(); return;
      case "eday": this._toggleDay(v); this._changed(true); return;
      case "edit": this._openDialog("edit"); return;
      case "dclose": this._backup = null; this._closeDialog(); return;
      case "dcancel": this._dismissDialog(); return;
      case "kind": {
        // spread → single times keeps the doses (as the device's own web UI does)
        const spread = d.kind === "spread" ? spreadSlots(d, grid) : [];
        if (v === "times" && spread.length && spread.length <= MAX_TIMES) d.times = spread.map((x) => ({ time: x.time, ml: x.ml }));
        d.kind = v;
        if (v === "times" && !d.times.length) d.times = [{ time: "09:00", ml: 1 }];
        this._changed(true);
        return;
      }
      case "daysmode":
        d.days.mode = v;
        if (v === "weekdays" && d.days.weekdays.length === 7) d.days.weekdays = WEEKDAYS.slice(0, 5);
        this._changed(true);
        return;
      case "pl": d.power_loss = v; this._changed(true); return;
      case "addtime": {
        const last = d.times[d.times.length - 1];
        d.times.push({ time: last && validTime(last.time) ? hmText(Math.min(1435, hm(last.time) + 60)) : "12:00", ml: last ? last.ml : 1 });
        this._changed(true);
        return;
      }
      case "deltime": d.times.splice(Number(el.dataset.i), 1); this._changed(true); return;
      case "w-new": {
        const doses = this._doses(d, grid);
        const total = doses.reduce((a, x) => a + x.ml, 0);
        this._openDialog("w-new", { total: String(round2(total) || 10), count: String(doses.length || 4), start: doses.length ? doses[0].time : "08:00", useEnd: false, end: "20:00" });
        return;
      }
      case "w-total": this._openDialog("w-total", { total: String(round2(this._doses(d, grid).reduce((a, x) => a + x.ml, 0))) }); return;
      case "w-count": this._openDialog("w-count", { count: String(this._doses(d, grid).length || 4) }); return;
      case "apply": {
        const r = this._wizardResult(p);
        if (!r) return;
        Object.assign(d, r);
        this._closeDialog();
        this._changed();
        return;
      }
      case "reload": this._draft = null; this._dirty = false; this._saved = false; this._msg = null; this._render(true); return;
      case "save":
        this._do(async () => {
          await call(this._hass, "set_schedule", { device_id: p.device_id, schedule: this._document() });
          this._dirty = false;
          this._draft = null;
          this._saved = true;
        }, false); // the "Saved." badge says it
        return;
      default:
    }
  }
}

LgalDoserScheduleCard.css = `
  .toprow { display: flex; justify-content: flex-end; margin-top: -4px; }
  .track { position: relative; height: 26px; border-radius: var(--ha-border-radius-md, 8px); background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); }
  /* 0:00 and 24:00 sit inside the bar, clear of its rounded ends; the hours below line up with the marks */
  .lane { position: absolute; inset: 0 10px; }
  .track i { position: absolute; top: 4px; width: 3px; height: 18px; margin-left: -1.5px; border-radius: var(--ha-border-radius-sm, 2px); }
  .track i.draft { background: var(--primary-color); }
  .track i.dev { background: var(--secondary-text-color); opacity: .45; top: 2px; height: 22px; }
  .track i.past { opacity: .4; }
  .track .cursor { position: absolute; top: 0; bottom: 0; width: 2px; margin-left: -1px; background: var(--error-color); }
  .ticks { position: relative; height: 1.4em; font-size: .75em; color: var(--secondary-text-color); margin: 2px 10px; }
  .ticks span { position: absolute; top: 0; transform: translateX(-50%); }
  .wizards { display: flex; flex-wrap: wrap; gap: 8px; }
  .summary { align-items: center; }
  .summary > div { flex: 1; min-width: 200px; }
  .chips.left { justify-content: flex-start; }
  .chips.days .chip { min-width: 2.6em; padding: 4px 8px; }
  .times { display: flex; flex-direction: column; gap: 6px; max-height: 45vh; overflow: auto; }
  .trow { display: flex; align-items: center; gap: 6px; }
  .trow .icon { margin-left: auto; color: var(--secondary-text-color); }
  .trow .icon:disabled { opacity: .3; cursor: default; }
  #dprev { margin-top: 10px; display: flex; flex-direction: column; gap: 4px; }
`;

// -- boost card --------------------------------------------------------------------------------

const MAX_BOOST_DOSES = 100;

/** The schedule's plan (firmware 0.1.1): {every_day, day_ml, day_doses}, or null without a running plan. */
const planOf = (hass, p) => attr(hass, p.ents.schedule, "plan") || null;
/** Unit of a boost: days for a plan that runs every day, otherwise doses (days would hit only a few dose days). */
const boostUnit = (plan) => (plan && plan.every_day === false ? "doses" : "days");
/** About the most one day gets with a boost of v ml over n doses (for the daily limit warning). */
const boostDay = (plan, v, n) => plan.day_ml + (Math.min(plan.day_doses, n) * v) / n;

class LgalDoserBoostCard extends LgalBase {
  static display = ["show_title", "show_hint", "show_preview"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("boostTitle")} · ${pumpName(this._hass, p)}` : this.t("boostTitle")); }
  _configChanged() { this._f = { ml: "10", by: null, n: "3" }; this._pv = null; this._pvKey = ""; }
  _signature() {
    const p = this._pump();
    if (!p) return "none";
    return [p.ents.boost_active, p.ents.boost_remaining, p.ents.mode, p.ents.schedule, p.ents.planned_today, p.ents.daily_limit]
      .map((x) => { const s = st(this._hass, x); return s && [s.state, s.last_updated]; }).concat([this._f, this._pv]);
  }

  connectedCallback() {
    if (!this._prefill) {
      // "Adjust…" in the make-up question after a refill fills this form
      this._prefill = (ev) => {
        const p = this._pump();
        const f = ev.detail || {};
        if (!p || f.device_id !== p.device_id) return;
        this._f = { ml: fmtPlain(f.ml), by: f.by, n: String(f.n) };
        this._render(true);
        this._schedulePreview();
        this.scrollIntoView({ behavior: "smooth", block: "center" });
        this._root.querySelector('[data-f="ml"]')?.focus({ preventScroll: true });
      };
    }
    window.addEventListener("lgal-boost-prefill", this._prefill);
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._prefill) window.removeEventListener("lgal-boost-prefill", this._prefill);
    clearTimeout(this._pvTimer);
  }
  _hassChanged() { this._schedulePreview(); }

  _by(p) { return this._f.by || boostUnit(planOf(this._hass, p)); }
  _active(p) { return isOn(this._hass, p.ents.boost_active) || (num(val(this._hass, p.ents.boost_remaining)) || 0) > 0; }
  _count(by) {
    const n = Number(this._f.n);
    return Number.isInteger(n) && n >= 1 && n <= (by === "days" ? 30 : MAX_BOOST_DOSES) ? n : null;
  }

  // the device's own answer: how many scheduled doses the period covers and when it ends
  _previewKey(p) {
    const hass = this._hass;
    const e = p.ents;
    if (this._active(p) || val(hass, e.mode) !== "auto" || (val(hass, e.schedule) || "none") === "none") return "";
    const by = this._by(p);
    const n = this._count(by);
    if (!n) return "";
    const s = st(hass, e.schedule);
    return `${p.device_id}|${by}|${n}|${s && s.last_updated}|${val(hass, e.next_dose)}`;
  }
  _schedulePreview() {
    const p = this._pump();
    if (!p || !this._hass) return;
    const key = this._previewKey(p);
    if (key === this._pvKey) return;
    this._pvKey = key;
    clearTimeout(this._pvTimer);
    if (!key) { this._pv = null; this._updateShare(); return; }
    const [, by, n] = key.split("|");
    this._pvTimer = setTimeout(async () => {
      let pv;
      try { pv = { key, ...(await callResponse(this._hass, "preview_boost", { device_id: p.device_id, [by]: Number(n) })) }; }
      catch (err) { pv = { key, error: errText(err) }; }
      if (this._pvKey !== key) return;
      this._pv = pv;
      this._updateShare();
    }, 250);
  }

  _state(p) {
    const hass = this._hass;
    const by = this._by(p);
    const ml = parse(this._f.ml);
    const n = this._count(by);
    const ok = ml > 0 && n !== null;
    const pv = this._pv && this._pv.key === this._pvKey ? this._pv : null;
    const none = !!pv && !pv.error && !pv.doses; // the device would refuse it (no_slots)
    return { by, ml, n, ok, pv, none, plan: planOf(hass, p) };
  }

  _shareHtml(p) {
    const { by, ml, n, ok, pv, none, plan } = this._state(p);
    if (!ok) return `<div class="hint">${esc(this.t("boostCount"))}</div>`;
    const end = pv && pv.end ? fmtTime(pv.end) : "";
    const out = [];
    if (by === "doses") out.push(`<div class="hint">${esc(end ? this.t("boostPerUntil", { ml: fmt(ml / n), end }) : this.t("perDosePrev", { ml: fmt(ml / n) }))}</div>`);
    else if (pv && pv.doses === 1) out.push(`<div class="alert warn">${esc(this.t("boostOne", { ml: fmt(ml), end }))}</div>`);
    else if (pv && pv.doses > 1) out.push(`<div class="hint">${esc(this.t("boostPerN", { n: pv.doses, ml: fmt(ml / pv.doses), end }))}</div>`);
    else out.push(`<div class="hint">${esc(this.t("perDayPrev", { ml: fmt(ml / n) }))}</div>`);
    if (none) out.push(`<div class="alert warn">${esc(this.t("boostNoSlots"))}</div>`);
    if (pv && pv.error) out.push(`<div class="error">${esc(pv.error)}</div>`);
    const limit = num(val(this._hass, p.ents.daily_limit));
    const cnt = by === "doses" ? n : pv && pv.doses ? pv.doses : 0;
    const top = plan && cnt > 0 ? boostDay(plan, ml, cnt) : 0;
    if (limit > 0 && top > limit) out.push(`<div class="alert warn">${esc(this.t("boostLimit", { p: fmt(top), l: fmt(limit) }))}</div>`);
    return out.join("");
  }

  _startDisabled(p) {
    const hass = this._hass;
    const { ok, none } = this._state(p);
    return this._busy || !ok || none || val(hass, p.ents.mode) !== "auto" || (val(hass, p.ents.schedule) || "none") === "none";
  }

  _updateShare() {
    const p = this._pump();
    const box = this._root.querySelector("#share");
    if (!p || !box) return;
    box.innerHTML = this._shareHtml(p);
    const btn = this._root.querySelector('[data-act="start"]');
    if (btn) btn.disabled = this._startDisabled(p);
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const hass = this._hass;
    const e = p.ents;
    const a = st(hass, e.boost_remaining)?.attributes || {};
    const rest = num(val(hass, e.boost_remaining)) || 0;
    const mode = val(hass, e.mode);
    if (this._active(p)) {
      const total = num(a.total_ml) || rest;
      const pct = total > 0 ? Math.min(100, (100 * (total - rest)) / total) : 0;
      return `<div class="status">
          <div>${esc(this.t("boostRunning", { rest: fmt(rest), total: fmt(total) }))}</div>
          <div class="bar"><i style="width:${pct}%"></i></div>
          <div class="hint">${[a.end ? this.t("boostEnd", { when: fmtTime(a.end) }) : "",
            a.doses_left ? this.t("boostDosesLeft", { n: a.doses_left, ml: fmt(a.per_dose_ml) }) : "",
            a.today_ml ? this.t("boostToday", { ml: fmt(a.today_ml) }) : ""].filter(Boolean).map(esc).join(" · ")}</div>
          ${mode === "auto" && !isOn(hass, e.boost_active) ? `<div class="hint">${esc(this.t("boostWait"))}</div>` : ""}
          ${mode !== "auto" ? `<div class="alert warn">${esc(this.t("boostPaused"))}</div>` : ""}
        </div>
        <div class="actions"><button class="btn danger" data-act="end" ${this._busy ? "disabled" : ""}>${esc(this.t("endBoost"))}</button></div>`;
    }
    const noSchedule = (val(hass, e.schedule) || "none") === "none";
    const by = this._by(p);
    return `
      ${noSchedule ? `<div class="alert warn">${esc(this.t("boostNoSchedule"))}</div>` : mode !== "auto" ? `<div class="alert warn">${esc(this.t("boostNotAuto"))}</div>` : ""}
      ${this._on("show_hint") ? `<div class="hint">${esc(this.t(by === "doses" ? "boostHintDoses" : "boostHintDays"))}</div>` : ""}
      <div class="row"><span>${esc(this.t("boostAmount"))}</span><span class="ctl"><input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="ml" value="${esc(this._f.ml)}"><span class="unit">ml</span></span></div>
      <div class="row"><span>${esc(this.t("spreadOver"))}</span><span class="ctl">
        <input class="short" type="number" min="1" max="${by === "days" ? 30 : MAX_BOOST_DOSES}" step="1" data-f="n" value="${esc(this._f.n)}">
        <span class="chips"><button class="chip ${by === "days" ? "on" : ""}" data-act="by" data-v="days">${esc(this.t("byDays"))}</button>
          <button class="chip ${by === "doses" ? "on" : ""}" data-act="by" data-v="doses">${esc(this.t("byDoses"))}</button></span></span></div>
      <div id="share" class="status" ${this._on("show_preview") ? "" : "hidden"}>${this._shareHtml(p)}</div>
      <div class="actions"><button class="btn primary" data-act="start" ${this._startDisabled(p) ? "disabled" : ""}>${esc(this.t("startBoost"))}</button></div>`;
  }

  _input(el) {
    this._f = { ...this._f, [el.dataset.f]: el.value };
    this._schedulePreview();
    this._updateShare();
  }

  _act(act, el) {
    const p = this._pump();
    if (!p) return;
    if (act === "by") { this._f = { ...this._f, by: el.dataset.v }; this._render(true); this._schedulePreview(); }
    else if (act === "end") this._do(() => call(this._hass, "stop_boost", { device_id: p.device_id }));
    else if (act === "start") {
      const by = this._by(p);
      this._do(() => call(this._hass, "start_boost", { device_id: p.device_id, amount: parse(this._f.ml), [by]: Number(this._f.n) }));
    }
  }
}

// -- calibration card --------------------------------------------------------------------------

class LgalDoserCalibrationCard extends LgalBase {
  static display = ["show_title", "show_status"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("calTitle")} · ${pumpName(this._hass, p)}` : this.t("calTitle")); }
  _configChanged() { this._target = null; this._measured = null; }
  _signature() {
    const p = this._pump();
    if (!p) return "none";
    return [p.ents.calibration, p.ents.calibration_pending, p.ents.calibration_due, p.ents.activity, p.ents.mode]
      .map((x) => { const s = st(this._hass, x); return s && [s.state, s.last_updated]; }).concat([this._target]);
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const hass = this._hass;
    const e = p.ents;
    const cal = st(hass, e.calibration)?.attributes || {};
    const activity = val(hass, e.activity) || "idle";
    const mode = val(hass, e.mode);
    const pending = isOn(hass, e.calibration_pending) || !!cal.pending;
    const dueAttrs = st(hass, e.calibration_due)?.attributes || {};
    const rate = num(val(hass, e.calibration));
    const status = `${!this._on("show_status") ? "" : `<div class="row"><span>${cal.calibrated !== false && cal.calibrated_at
      ? esc(this.t("calOk", { when: fmtDate(cal.calibrated_at) }))
      : esc(this.t("calNever"))}</span>${rate ? `<span class="hint">${esc(this.t("calRate", { v: fmt(rate, 4) }))}</span>` : ""}</div>`}
      ${dueAttrs.tube_changed ? `<div class="alert warn">${esc(this.t("calTube"))}</div>` : isOn(hass, e.calibration_due) ? `<div class="alert warn">${esc(this.t("calDue"))}</div>` : ""}`;
    if (activity === "calibrating") return status + this._running(p);
    if (pending) {
      const target = num(attr(hass, e.calibration_pending, "target_ml")) || num(cal.target_ml) || 10;
      const measured = this._measured ?? String(target);
      return `${status}
        <div class="section">${esc(this.t("calMeasuredQ"))}</div>
        <div class="row"><span>${esc(this.t("calMeasured"))}</span><span class="ctl"><input class="num" type="number" inputmode="decimal" min="0" step="any" data-f="measured" value="${esc(measured)}"><span class="unit">ml</span></span></div>
        <div class="actions"><button class="btn" data-act="cancel" ${this._busy ? "disabled" : ""}>${esc(this.t("calDiscard"))}</button>
          <button class="btn primary" data-act="apply" ${this._busy ? "disabled" : ""}>${esc(this.t("calApply"))}</button></div>`;
    }
    const off = mode === "disabled";
    const busy = activity !== "idle" && !this._ownHold(activity);
    return `${status}
      ${off ? `<div class="alert warn">${esc(this.t("pumpOff"))}</div>` : ""}
      ${this._ownHold(activity) ? this._running(p) : ""}
      <div class="step"><span class="num-badge">1</span><span class="grow">${esc(this.t("calStep1"))}</span>${this._holdButton(off || busy)}</div>
      <div class="step"><span class="num-badge">2</span><span class="grow">${esc(this.t("calStep2"))}</span></div>
      <div class="step"><span class="num-badge">3</span><span class="grow">${esc(this.t("calStep3"))}</span></div>
      <div class="row"><span>${esc(this.t("calTarget"))}</span><span class="ctl"><input class="num" type="number" inputmode="decimal" min="1" max="200" step="any" data-f="target" value="${esc(this._target ?? (cal.target_ml || 10))}"><span class="unit">ml</span></span></div>
      <div class="actions"><button class="btn primary" data-act="start" ${this._busy || off || activity !== "idle" ? "disabled" : ""}>${esc(this.t("calStart"))}</button></div>`;
  }

  _input(el) {
    if (el.dataset.f === "target") this._target = el.value;
    if (el.dataset.f === "measured") this._measured = el.value;
  }

  _act(act, el) {
    const p = this._pump();
    if (!p) return;
    const hass = this._hass;
    if (act === "stop") this._do(() => call(hass, "stop", { device_id: p.device_id }));
    else if (act === "start") {
      const amount = parse(this._target ?? attr(hass, p.ents.calibration, "target_ml") ?? 10);
      this._measured = null;
      // like the device's web interface: the pump's own speed, no choice here
      this._do(() => call(hass, "calibrate", { device_id: p.device_id, action: "start", ...(amount ? { amount } : {}) }));
    } else if (act === "apply") {
      const target = num(attr(hass, p.ents.calibration_pending, "target_ml")) || num(attr(hass, p.ents.calibration, "target_ml")) || 10;
      const amount = parse(this._measured ?? target);
      if (!(amount > 0)) return;
      this._do(() => call(hass, "calibrate", { device_id: p.device_id, action: "apply", amount }).then(() => { this._measured = null; }));
    } else if (act === "cancel") {
      this._do(() => call(hass, "calibrate", { device_id: p.device_id, action: "cancel" }).then(() => { this._measured = null; }));
    }
  }
}

LgalDoserCalibrationCard.css = `
  .step { display: flex; align-items: center; gap: 10px; min-height: 36px; flex-wrap: wrap; }
  .step .grow { flex: 1; min-width: 140px; }
  .num-badge { width: 22px; height: 22px; border-radius: var(--ha-border-radius-circle, 50%); background: var(--primary-color); color: var(--text-primary-color, #fff);
    font-size: .8em; display: inline-flex; align-items: center; justify-content: center; flex: none; }
`;

// -- pump settings card ------------------------------------------------------------------------

class LgalDoserPumpSettingsCard extends LgalBase {
  // like the device's settings: container size, content and "refilled" are in the overview card,
  // the pump tube in the consumption card
  static display = ["show_title", "show_name", "show_mode", "show_speed", "show_limit", "show_container", "show_thresholds",
    "show_reminder", "show_advanced"];
  _title() { const p = this._pump(); return this._config.title || (p ? `${this.t("settingsTitle")} · ${pumpName(this._hass, p)}` : this.t("settingsTitle")); }
  getCardSize() { return 7; }
  _signature() {
    const p = this._pump();
    if (!p) return "none";
    const ct = containerOf(this._hass, p);
    return Object.values(p.ents).map((x) => { const s = st(this._hass, x); return s && s.state; }).concat([ct.warnDays, ct.lowDays]);
  }

  _numRow(key, label, unit, hint, opts = {}) {
    const eid = this._pump().ents[key];
    if (!eid || !st(this._hass, eid)) return "";
    const s = st(this._hass, eid);
    const v = val(this._hass, eid);
    const a = s.attributes || {};
    return `<div class="row"><span class="lbl">${esc(label)}${hint ? `<small>${esc(hint)}</small>` : ""}</span><span class="ctl">
        <input class="${opts.short ? "short" : "num"}" type="number" inputmode="decimal" min="${a.min ?? 0}" max="${a.max ?? ""}" step="${opts.step || "any"}"
          data-f="${key}" value="${esc(v === null ? "" : fmtPlain(v))}" ${usable(this._hass, eid) ? "" : "disabled"}>
        ${unit ? `<span class="unit">${esc(unit)}</span>` : ""}</span></div>`;
  }

  _chipRow(key, label, options) {
    const eid = this._pump().ents[key];
    if (!eid || !st(this._hass, eid)) return "";
    const cur = val(this._hass, eid);
    const dis = usable(this._hass, eid) ? "" : "disabled";
    return `<div class="row"><span>${esc(label)}</span><div class="chips">${options.map(([v, l]) => `<button class="chip ${v === cur ? "on" : ""}" data-act="set" data-k="${key}" data-v="${v}" ${dis}>${esc(l)}</button>`).join("")}</div></div>`;
  }

  _body() {
    const p = this._pump();
    if (!p) return this._missing();
    const hass = this._hass;
    const e = p.ents;
    const ct = containerOf(hass, p);
    const tracked = ct.tracked;
    // the device tells the threshold in force: that is the default only while the pump has none of its own
    const zeroHint = (key, inForce) => (num(val(hass, e[key])) || inForce === null
      ? this.t("zeroDefaultOnly") : this.t("zeroDefault", { n: inForce }));
    const remind = num(val(hass, e.remind_months));
    const remindOpts = [0, 1, 2, 3, 6, 9, 12, 18, 24];
    if (remind !== null && !remindOpts.includes(remind)) remindOpts.push(remind);
    const retract = val(hass, e.retract);
    const advanced = (e.direction && st(hass, e.direction)) || (e.retract && st(hass, e.retract));
    const on = (k) => this._on(k);
    const box = on("show_container") && tracked;
    const thresholds = box && on("show_thresholds");
    return `
      ${e.name && on("show_name") ? `<div class="row"><span>${esc(this.t("name"))}</span><span class="ctl"><input class="text" type="text" maxlength="23" data-f="name" value="${esc(val(hass, e.name) || "")}" placeholder="${esc(this.t("pump", { n: p.n }))}"></span></div>` : ""}
      ${on("show_mode") ? this._chipRow("mode", this.t("mode"), MODES.map((m) => [m, this.t(m)])) : ""}
      ${on("show_speed") ? this._chipRow("speed", this.t("speed"), TIERS.map((k) => [k, this.t(k)])) : ""}
      ${on("show_limit") ? this._numRow("daily_limit", this.t("dailyLimit"), "ml", this.t("zeroOff")) : ""}

      ${box ? `<div class="section">${esc(this.t("container"))}</div>` : ""}
      ${box && e.on_empty && st(hass, e.on_empty) ? `${this._chipRow("on_empty", this.t("onEmpty"), [["continue", this.t("continue")], ["pause", this.t("pause")]])}
        <div class="hint">${esc(this.t(`onEmptyHint_${ct.onEmpty === "pause" ? "pause" : "continue"}`))}</div>` : ""}
      ${thresholds && tracked ? this._numRow("warn_days", `${this.t("warnDays")} …`, this.t("daysUnit"), zeroHint("warn_days", ct.warnDays), { short: true, step: 1 }) : ""}
      ${thresholds && tracked ? this._numRow("low_days", `${this.t("lowDays")} …`, this.t("daysUnit"), zeroHint("low_days", ct.lowDays), { short: true, step: 1 }) : ""}

      ${e.remind_months && on("show_reminder") ? `<div class="section">${esc(this.t("calTitle"))}</div>` : ""}
      ${e.remind_months && on("show_reminder") ? `<div class="row"><span>${esc(this.t("remind"))}</span><span class="ctl"><select data-f="remind_months">
        ${remindOpts.sort((a, b) => a - b).map((m) => `<option value="${m}" ${m === remind ? "selected" : ""}>${esc(m ? this.t("months", { n: m }) : this.t("remindOff"))}</option>`).join("")}
      </select></span></div>` : ""}

      ${advanced && on("show_advanced") ? `<div class="section">${esc(this.t("advanced"))}</div>
        ${this._chipRow("direction", this.t("direction"), [["cw", this.t("cw")], ["ccw", this.t("ccw")]])}
        ${this._chipRow("retract", this.t("retract"), [["off", this.t("off")], ["global", this.t("global")], ["own", this.t("own")]])}
        ${retract === "own" ? this._numRow("retract_rev", this.t("retractRev"), "", "", { short: true, step: 0.05 }) : ""}` : ""}`;
  }

  _input(el, commit) {
    if (!commit) return;
    const p = this._pump();
    if (!p) return;
    const key = el.dataset.f;
    const eid = p.ents[key];
    if (!eid) return;
    let value = el.value;
    if (key === "name") value = value.trim();
    else if (key === "remind_months") value = Number(value);
    else { value = parse(value); if (value === null) { this._render(true); return; } }
    this._do(() => setEntity(this._hass, eid, value));
  }

  _act(act, el) {
    const p = this._pump();
    if (!p) return;
    if (act === "set") {
      const eid = p.ents[el.dataset.k];
      if (eid) this._do(() => setEntity(this._hass, eid, el.dataset.v));
    } else if (act === "press") {
      const eid = p.ents[el.dataset.k];
      if (eid) this._do(() => setEntity(this._hass, eid));
    }
  }
}

/** A number as an input value (dot decimal, no grouping). */
function fmtPlain(v) { const n = num(v); return n === null ? "" : String(Math.round(n * 1000) / 1000); }

LgalDoserPumpSettingsCard.css = `
  input.text { width: 12em; }
`;

// -- device card -------------------------------------------------------------------------------

class LgalDoserDeviceCard extends LgalBase {
  static display = ["show_title", "show_controls", "show_led", "show_locks", "show_firmware"];
  static confirmDialogs = ["restart"];
  static getConfigForm() {
    return cardForm([{ name: "device", selector: { device: { integration: DOMAIN } } }, { name: "title", selector: { text: {} } }],
      this.display, { device: "doserOnly" });
  }
  getCardSize() { return 6; }
  _title() { return this._config.title || this.t("deviceTitle"); }
  _configChanged() { this._rules = null; this._manual = null; this._dirty = false; }
  _doser() { return pickDoser(this._hass, this._config.device); }
  _signature() {
    const d = this._doser();
    if (!d) return "none";
    return Object.values(d.ents).map((x) => { const s = st(this._hass, x); return s && [s.state, s.last_updated]; }).concat([this._dirty && [this._rules, this._manual], this._dirty]);
  }

  _ensureLocks(d) {
    if (!this._dirty || !this._rules) {
      const rules = attr(this._hass, d.ents.manual_during_lock, "rules") || [];
      this._rules = rules.map((r) => ({ a: r.pumps[0], b: r.pumps[1], gap: r.gap_min }));
      this._manual = val(this._hass, d.ents.manual_during_lock) || "reject";
    }
  }

  _lockProblems() {
    const out = [];
    if (this._rules.some((r) => Number(r.a) === Number(r.b))) out.push(this.t("pSamePump"));
    if (this._rules.some((r) => !Number.isInteger(Number(r.gap)) || Number(r.gap) < 1 || Number(r.gap) > 1440)) out.push(this.t("pGap"));
    return out;
  }

  _body() {
    const d = this._doser();
    if (!d) return `<div class="none">${esc(this.t("none"))}</div>`;
    const hass = this._hass;
    const e = d.ents;
    const pumps = [...d.pumps.values()].sort((a, b) => a.n - b.n);
    let html = "";
    if (e.led_night_mode && st(hass, e.led_night_mode) && this._on("show_led")) {
      const on = isOn(hass, e.led_night_mode);
      const tm = (x) => (val(hass, x) || "").slice(0, 5);
      html += `<div class="section">${esc(this.t("ledNight"))}</div>
        <div class="row"><span>${esc(this.t("ledNightRow"))}</span><div class="chips">
          <button class="chip ${on ? "on" : ""}" data-act="led" data-v="on">${esc(this.t("on"))}</button>
          <button class="chip ${on ? "" : "on"}" data-act="led" data-v="off">${esc(this.t("off"))}</button></div></div>
        ${on && e.led_night_start ? `<div class="row"><span>${esc(this.t("ledFrom"))} / ${esc(this.t("ledTo"))}</span><span class="ctl">
          <input type="time" data-f="led_night_start" value="${esc(tm(e.led_night_start))}"> – <input type="time" data-f="led_night_end" value="${esc(tm(e.led_night_end))}"></span></div>` : ""}
        ${on && e.led_night_brightness ? `<div class="row"><span>${esc(this.t("brightness"))}</span><span class="ctl">
          <input class="short" type="number" min="0" max="100" step="1" data-f="led_night_brightness" value="${esc(fmtPlain(val(hass, e.led_night_brightness)))}"><span class="unit">%</span></span></div>` : ""}`;
    }
    if (e.manual_during_lock && st(hass, e.manual_during_lock) && this._on("show_locks")) {
      this._ensureLocks(d);
      const problems = this._lockProblems();
      const sel = (i, k, cur) => `<select data-f="rule-${k}" data-i="${i}">${pumps.map((p) => `<option value="${p.n}" ${p.n === Number(cur) ? "selected" : ""}>${esc(pumpName(hass, p))}</option>`).join("")}</select>`;
      html += `<div class="section">${esc(this.t("locks"))}</div>
        <div class="hint">${esc(this.t("locksHint"))}</div>
        ${this._rules.length ? this._rules.map((r, i) => `<div class="rule">${sel(i, "a", r.a)}<span>↔</span>${sel(i, "b", r.b)}
            <input class="short" type="number" min="1" max="1440" step="1" data-f="rule-gap" data-i="${i}" value="${esc(r.gap)}"><span class="unit">min</span>
            <button class="icon" data-act="delrule" data-i="${i}" title="${esc(this.t("remove"))}"><ha-icon icon="mdi:close"></ha-icon></button></div>`).join("")
          : `<div class="hint">${esc(this.t("noRules"))}</div>`}
        <div><button class="link" data-act="addrule" ${this._rules.length >= 10 || pumps.length < 2 ? "disabled" : ""}>+ ${esc(this.t("addRule"))}</button></div>
        <div class="row"><span>${esc(this.t("manualInLock"))}</span><div class="chips">
          <button class="chip ${this._manual === "reject" ? "on" : ""}" data-act="manual" data-v="reject">${esc(this.t("reject"))}</button>
          <button class="chip ${this._manual === "queue" ? "on" : ""}" data-act="manual" data-v="queue">${esc(this.t("queue"))}</button>
          <button class="chip ${this._manual === "ask" ? "on" : ""}" data-act="manual" data-v="ask">${esc(this.t("ask"))}</button></div></div>
        <div class="hint">${esc(this.t(`lockHint_${["queue", "ask"].includes(this._manual) ? this._manual : "reject"}`))}</div>
        ${problems.length ? `<div class="error">${problems.map(esc).join(" · ")}</div>` : ""}
        <div class="actions">${this._dirty ? `<span class="badge dirty">${esc(this.t("unsaved"))}</span><span class="spacer"></span><button class="btn" data-act="resetlocks">${esc(this.t("reload"))}</button>` : ""}
          <button class="btn primary" data-act="savelocks" ${!this._dirty || problems.length || this._busy ? "disabled" : ""}>${esc(this.t("saveLocks"))}</button></div>`;
    }
    // firmware and restart at the bottom: both are about the device itself
    const restart = this._on("show_controls") && e.restart ? `<button class="btn" data-act="restart">${esc(this.t("restart"))}</button>` : "";
    if (e.firmware && st(hass, e.firmware) && this._on("show_firmware")) {
      const a = st(hass, e.firmware).attributes || {};
      html += `<div class="section">${esc(this.t("firmware"))}</div>
        <div class="row"><span>${esc(this.t("installed", { v: a.installed_version || "–" }))}${a.latest_version && a.latest_version !== a.installed_version
          ? ` · <strong>${esc(this.t("latest", { v: a.latest_version }))}</strong>` : ` · ${esc(this.t("upToDate"))}`}</span>
          <button class="link" data-act="fw">${esc(this.t("details"))}</button></div>
        ${restart ? `<div class="actions">${restart}</div>` : ""}`;
    } else if (restart) {
      html += `<div class="actions">${restart}</div>`;
    }
    return html;
  }

  _input(el, commit) {
    const d = this._doser();
    if (!d) return;
    const f = el.dataset.f;
    if (f.startsWith("rule-")) {
      const r = this._rules[Number(el.dataset.i)];
      if (f === "rule-a") r.a = Number(el.value);
      else if (f === "rule-b") r.b = Number(el.value);
      else r.gap = el.value === "" ? "" : Number(el.value);
      this._dirty = true;
      if (commit) this._render(true);
      return;
    }
    if (!commit) return;
    const eid = d.ents[f];
    if (!eid) return;
    const value = f === "led_night_brightness" ? parse(el.value) : el.value;
    if (value === null || value === "") return;
    this._do(() => setEntity(this._hass, eid, value));
  }

  _act(act, el) {
    const d = this._doser();
    if (!d) return;
    const hass = this._hass;
    const pumps = [...d.pumps.keys()].sort((a, b) => a - b);
    switch (act) {
      case "restart": this._openDialog("restart"); return;
      case "cancel": this._closeDialog(); return;
      case "restart-go": this._closeDialog(); this._do(() => setEntity(hass, d.ents.restart)); return;
      case "led": this._do(() => setEntity(hass, d.ents.led_night_mode, el.dataset.v === "on")); return;
      case "addrule": this._rules.push({ a: pumps[0], b: pumps[1], gap: 5 }); this._dirty = true; this._render(true); return;
      case "delrule": this._rules.splice(Number(el.dataset.i), 1); this._dirty = true; this._render(true); return;
      case "manual": this._manual = el.dataset.v; this._dirty = true; this._render(true); return;
      case "resetlocks": this._dirty = false; this._rules = null; this._render(true); return;
      case "savelocks":
        this._do(async () => {
          await call(hass, "set_lock_rules", {
            device_id: d.controller, manual: this._manual,
            rules: this._rules.map((r) => ({ pumps: [Number(r.a), Number(r.b)], gap_min: Number(r.gap) })),
          });
          this._dirty = false;
          this._rules = null;
        }, this.t("saved"));
        return;
      case "fw":
        this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: d.ents.firmware } }));
        return;
      default:
    }
  }

  _dialogHtml() {
    return `<div class="dtitle">${esc(this.t("restart").replace("…", ""))}</div><div class="dhint">${esc(this.t("restartConfirm"))}</div>
      <div class="dactions"><button class="btn" data-act="cancel">${esc(this.t("cancel"))}</button><button class="btn primary destructive" data-act="restart-go">${esc(this.t("confirm"))}</button></div>`;
  }
}

LgalDoserDeviceCard.css = `
  .rule { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .rule select { max-width: 9em; }
  .rule .icon { margin-left: auto; color: var(--secondary-text-color); }
`;

// -- history card ------------------------------------------------------------------------------

class LgalDoserHistoryCard extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); this._data = null; this._loading = false; this._at = 0; this._w = 0; this._hidden = new Set(); }
  // the chart is drawn at the card's own width in CSS pixels: text and height stay the same on any screen
  connectedCallback() {
    if (!this._ro && window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this._chartWidth();
        if (w && Math.abs(w - this._w) > 4) { this._w = w; if (this._hass) this._render(); }
      });
    }
    if (this._ro) this._ro.observe(this);
  }
  disconnectedCallback() {
    if (this._ro) this._ro.disconnect();
    if (this._outside) { document.removeEventListener("pointerdown", this._outside, true); this._outside = null; }
  }
  _chartWidth() { return Math.max(0, Math.round(this.clientWidth - 32)); } // ha-card padding 16 px each side
  setConfig(config) { this._config = { days: 14, ...config }; this._days = Number(this._config.days) || 14; this._data = null; if (this._hass) this._load(); }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    LOCALE = (hass && hass.locale && hass.locale.language) || undefined;
    if (first || Date.now() - this._at > 10 * 60 * 1000) this._load(); else if (!this.shadowRoot.innerHTML) this._render();
  }
  getCardSize() { return 5; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }
  static getStubConfig() { return { days: 14 }; }
  static display = ["show_title", "show_range", "show_legend"];
  static getConfigForm() {
    return cardForm([
      { name: "device", selector: { device: { integration: DOMAIN } } },
      { name: "days", default: 14, selector: { select: { options: ["7", "14", "30", "60", "90"] } } },
      { name: "chart", default: "bars", selector: { select: { mode: "dropdown", options: [
        { value: "bars", label: t(LOCALE ? { locale: { language: LOCALE } } : null, "chartBars") },
        { value: "lines", label: t(LOCALE ? { locale: { language: LOCALE } } : null, "chartLines") }] } } },
      { name: "title", selector: { text: {} } },
    ], this.display, { device: "doserOrPump" });
  }

  async _load() {
    const hass = this._hass;
    const d = pickDoser(hass, this._config.device);
    if (!d || !d.controller || this._loading) { this._render(); return; }
    this._loading = true;
    this._at = Date.now();
    try {
      this._data = await callResponse(hass, "get_daily_history", { device_id: d.controller, days: this._days });
      this._err = null;
    } catch (err) {
      this._err = errText(err);
    }
    this._loading = false;
    this._render();
  }

  _render() {
    const hass = this._hass;
    const tr = (k, v) => t(hass, k, v);
    const d = pickDoser(hass, this._config.device);
    if (!d) { this.shadowRoot.innerHTML = `<style>${BASE_CSS}</style><ha-card><div class="none">${esc(tr("none"))}</div></ha-card>`; return; }
    const onlyPump = (() => { for (const p of d.pumps.values()) if (p.device_id === this._config.device) return p.n; return null; })();
    const data = this._data;
    let pumps = data ? data.pumps || [] : [];
    if (onlyPump) pumps = pumps.filter((n) => n === onlyPump);
    if (Array.isArray(this._config.pumps) && this._config.pumps.length) pumps = pumps.filter((n) => this._config.pumps.map(Number).includes(n));
    const days = data ? data.days || [] : [];
    // like Home Assistant's charts: the legend shows and hides a pump (the scale follows), and a day
    // shows its amounts in a tooltip on hover or tap anywhere in its column
    const shown = pumps.filter((n) => !this._hidden.has(n));
    if (!this._w) this._w = this._chartWidth();
    const W = Math.max(240, this._w || 600), H = 150, L = 32, B = 20, T = 8;
    const totals = days.map((day) => pumps.reduce((a, n) => a + (day.ml[n - 1] || 0), 0));
    const max = Math.max(1, ...days.map((day) => Math.max(0, ...shown.map((n) => day.ml[n - 1] || 0))));
    const step = Math.pow(10, Math.floor(Math.log10(max)));
    const top = Math.ceil(max / step) * step;
    const gw = (W - L) / Math.max(1, days.length);
    const bw = Math.max(2, (gw * 0.8) / Math.max(1, shown.length));
    const y = (v) => T + (H - T - B) * (1 - v / top);
    const todayIso = localDate();
    const nameOf = (n) => (data && data.names && data.names[String(n)]) || tr("pump", { n });
    const cx = (i) => L + i * gw + gw / 2;
    const lines = () => shown.map((n) => {
      const pts = days.map((day, i) => `${cx(i).toFixed(1)},${y(day.ml[n - 1] || 0).toFixed(1)}`);
      return `<polyline points="${pts.join(" ")}" fill="none" stroke-width="2" stroke-linejoin="round" style="stroke:${seriesColor(n)}"/>`
        + days.map((day, i) => `<circle cx="${cx(i).toFixed(1)}" cy="${y(day.ml[n - 1] || 0).toFixed(1)}" r="${days.length > 31 ? 1.5 : 2.5}" style="fill:${seriesColor(n)}"/>`).join("");
    }).join("");
    const bars = this._config.chart === "lines" ? lines() : days.map((day, i) => shown.map((n, k) => {
      const v = day.ml[n - 1] || 0;
      const x = L + i * gw + gw * 0.1 + k * bw;
      return `<rect x="${x.toFixed(1)}" y="${y(v).toFixed(1)}" width="${(bw - 1).toFixed(1)}" height="${(H - B - y(v)).toFixed(1)}" rx="1.5" style="fill:${seriesColor(n)}"/>`;
    }).join("")).join("");
    const labelEvery = Math.ceil(days.length / Math.max(2, Math.floor((W - L) / 56))); // a date needs about 56 px
    const labels = days.map((day, i) => ((i % labelEvery === 0 && days.length - 1 - i >= labelEvery) || i === days.length - 1) // the last day always, without a neighbour too close
      ? `<text x="${(L + i * gw + gw / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle">${day.date === todayIso ? esc(tr("todayShort")) : esc(new Date(`${day.date}T12:00:00`).toLocaleDateString(LOCALE, { day: "numeric", month: "numeric" }))}</text>` : "").join("");
    const showTitle = this._config.show_title !== false;
    const showRange = this._config.show_range !== false;
    const grid = [0, 0.5, 1].map((f) => `<line x1="${L}" x2="${W}" y1="${y(top * f)}" y2="${y(top * f)}"/><text x="${L - 4}" y="${y(top * f) + 4}" text-anchor="end">${fmt(top * f, 1)}</text>`).join("");
    const band = `<rect class="band" x="0" y="${T}" width="${gw.toFixed(1)}" height="${(H - B - T).toFixed(1)}" rx="4" visibility="hidden"/>`;
    this.shadowRoot.innerHTML = `
      <style>${BASE_CSS}
        .chart { position: relative; touch-action: pan-y; }
        svg { width: 100%; height: auto; display: block; }
        svg text { font-size: var(--ha-font-size-xs, 10px); fill: var(--secondary-text-color); }
        svg line { stroke: var(--divider-color, rgba(127,127,127,.3)); }
        svg .band { fill: var(--primary-text-color); fill-opacity: .08; }
        .tip { position: absolute; top: 0; z-index: 1; pointer-events: none; min-width: 9em; padding: 8px 10px; font-size: .85em;
          background: var(--card-background-color, #fff); color: var(--primary-text-color);
          border: 1px solid var(--divider-color, rgba(127,127,127,.3)); border-radius: var(--ha-border-radius-md, 8px);
          box-shadow: var(--ha-card-box-shadow, 0 2px 8px rgba(0,0,0,.25)); }
        .tip[hidden] { display: none; }
        .tip .d { font-weight: var(--ha-font-weight-medium, 500); margin-bottom: 4px; white-space: nowrap; }
        .tip .r { display: flex; align-items: center; gap: 6px; white-space: nowrap; line-height: 1.6; }
        .tip .r b { font-weight: var(--ha-font-weight-medium, 500); margin-left: auto; padding-left: 12px; }
        .tip .r small { color: var(--secondary-text-color); min-width: 2.6em; text-align: right; }
        .tip i, .legend i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; flex: none; }
        .legend { display: flex; flex-wrap: wrap; gap: 2px 4px; font-size: .85em; margin: 6px 0 -4px -6px; }
        .legend button { font: inherit; color: var(--primary-text-color); background: none; border: none; cursor: pointer;
          display: inline-flex; align-items: center; gap: 5px; padding: 4px 6px; border-radius: var(--ha-border-radius-sm, 4px); }
        .legend button:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
        .legend button.off { color: var(--secondary-text-color); text-decoration: line-through; }
        .legend button.off i { background: transparent !important; box-shadow: inset 0 0 0 1.5px var(--secondary-text-color); }
        .hdr .chips { margin-left: auto; }
      </style>
      <ha-card>
        ${showTitle || showRange ? `<div class="hdr">${showTitle ? `<span class="title">${esc(this._config.title || tr("history"))}</span>` : ""}
          ${showRange ? `<div class="chips">${[7, 14, 30, 60, 90].map((n) => `<button class="chip ${n === this._days ? "on" : ""}" data-days="${n}">${n}</button>`).join("")}</div>` : ""}</div>` : ""}
        ${this._err ? `<div class="msg err">${esc(this._err)}</div>` : ""}
        ${!data ? `<div class="muted">…</div>` : !days.length || !totals.some((x) => x > 0) ? `<div class="muted">${esc(tr("noData"))}</div>` : `
          <div class="chart"><svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(tr("history"))}">${grid}${band}${bars}${labels}</svg><div class="tip" hidden></div></div>`}
        ${this._config.show_legend === false || !data ? "" : `<div class="legend">${pumps.map((n) => `<button data-pump="${n}" class="${this._hidden.has(n) ? "off" : ""}" aria-pressed="${!this._hidden.has(n)}" title="${esc(tr("showHidePump", { name: nameOf(n) }))}"><i style="background:${seriesColor(n)}"></i>${esc(nameOf(n))}</button>`).join("")}</div>`}
      </ha-card>`;
    this.shadowRoot.querySelectorAll("[data-days]").forEach((el) => el.addEventListener("click", () => { this._days = Number(el.dataset.days); this._load(); }));
    this.shadowRoot.querySelectorAll("[data-pump]").forEach((el) => el.addEventListener("click", () => {
      const n = Number(el.dataset.pump);
      if (this._hidden.has(n)) this._hidden.delete(n); else this._hidden.add(n);
      this._render();
    }));
    const svg = this.shadowRoot.querySelector(".chart svg");
    if (!svg) return;
    const tipEl = this.shadowRoot.querySelector(".tip");
    const bandEl = svg.querySelector(".band");
    let current = -1;
    const hide = () => { current = -1; tipEl.hidden = true; bandEl.setAttribute("visibility", "hidden"); };
    const show = (i) => {
      if (i === current) return;
      current = i;
      const day = days[i];
      const date = new Date(`${day.date}T12:00:00`).toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "numeric" });
      const rows = shown.map((n) => `<div class="r"><i style="background:${seriesColor(n)}"></i>${esc(nameOf(n))}
        <b>${fmt(day.ml[n - 1] || 0)} ml</b><small>${day.doses[n - 1] || 0} ×</small></div>`).join("");
      tipEl.innerHTML = `<div class="d">${esc(date)}${day.date === todayIso ? ` · ${esc(tr("soFar"))}` : ""}</div>${rows}`;
      bandEl.setAttribute("x", (L + i * gw).toFixed(1));
      bandEl.setAttribute("visibility", "visible");
      tipEl.hidden = false;
      // beside the column, on the side with more room
      const box = svg.getBoundingClientRect(), k = box.width / W;
      const colL = (L + i * gw) * k, colR = (L + (i + 1) * gw) * k, tw = tipEl.offsetWidth;
      const left = colR + 8 + tw <= box.width ? colR + 8 : Math.max(0, colL - 8 - tw);
      tipEl.style.left = `${left}px`;
    };
    const dayAt = (ev) => {
      const box = svg.getBoundingClientRect();
      const x = ((ev.clientX - box.left) / box.width) * W;
      const i = Math.floor((x - L) / gw);
      return i >= 0 && i < days.length ? i : -1;
    };
    const onPoint = (ev) => { const i = dayAt(ev); if (i < 0) hide(); else show(i); };
    svg.addEventListener("pointermove", onPoint);
    svg.addEventListener("pointerdown", onPoint);
    svg.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") hide(); });
    // touch: the tooltip stays until a tap outside the chart
    if (this._outside) document.removeEventListener("pointerdown", this._outside, true);
    this._outside = (ev) => { if (!ev.composedPath().includes(svg)) hide(); };
    document.addEventListener("pointerdown", this._outside, true);
  }
}

// -- dashboard template ------------------------------------------------------------------------

/**
 * Dashboard strategy "custom:lgal-doser": per doser an overview (containers, history, device) and per
 * pump a sub page with the pump's cards; tapping a container opens it, the back arrow returns.
 */
class LgalDoserStrategy extends HTMLElement {
  static async generate(config, hass) {
    const tr = (k, v) => t(hass, k, v);
    const dosers = [...registry(hass).dosers.values()].sort((a, b) => a.mac.localeCompare(b.mac));
    if (!dosers.length) {
      return { views: [{ title: "LGAL Doser", path: "doser", cards: [{ type: "markdown", content: tr("none") }] }] };
    }
    const many = dosers.length > 1;
    const views = [];
    dosers.forEach((d, i) => {
      const pumps = [...d.pumps.values()].sort((a, b) => a.n - b.n);
      const dev = d.controller && hass.devices && hass.devices[d.controller];
      const name = (dev && (dev.name_by_user || dev.name)) || "LGAL Doser";
      const base = many ? `doser-${i + 1}` : "doser";
      const pumpPath = (n) => (many ? `${base}-pump-${n}` : `pump-${n}`);
      const device = d.controller || (pumps[0] && pumps[0].device_id);
      views.push({
        title: name, path: base, icon: "mdi:beaker-outline", type: "sections", max_columns: 2,
        sections: [
          { type: "grid", column_span: 2, cards: [{ type: "custom:lgal-doser-card", device, navigation_path: pumpPath("{pump}") }] },
          { type: "grid", cards: [{ type: "custom:lgal-doser-history-card", device }] },
          ...(d.controller && d.control !== false ? [{ type: "grid", cards: [{ type: "custom:lgal-doser-device-card", device: d.controller }] }] : []),
        ],
      });
      for (const p of pumps) {
        const card = (type, title) => ({ type: `custom:${type}`, device: p.device_id, title: tr(title) });
        // read only: the pump's values and history, no controls
        views.push(d.control === false ? {
          title: pumpName(hass, p), path: pumpPath(p.n), subview: true, type: "sections", max_columns: 2,
          sections: [
            { type: "grid", cards: [card("lgal-doser-pump-card", "infoTitle")] },
            { type: "grid", cards: [card("lgal-doser-history-card", "history")] },
          ],
        } : {
          // like the device's pump page: overview, schedule, boost and consumption on the left; manual
          // dosing, calibration and settings on the right; the history below
          title: pumpName(hass, p), path: pumpPath(p.n), subview: true, type: "sections", max_columns: 2,
          sections: [
            { type: "grid", cards: [card("lgal-doser-pump-card", "infoTitle"), card("lgal-doser-schedule-card", "scheduleTitle"),
              card("lgal-doser-boost-card", "boostTitle"), card("lgal-doser-usage-card", "usageTitle")] },
            { type: "grid", cards: [card("lgal-doser-manual-card", "manualTitle"), card("lgal-doser-calibration-card", "calTitle"),
              card("lgal-doser-pump-settings-card", "settingsTitle")] },
            { type: "grid", column_span: 2, cards: [card("lgal-doser-history-card", "history")] },
          ],
        });
      }
    });
    return { title: config.title, views };
  }
}

// -- registration ------------------------------------------------------------------------------

const CARDS = [
  ["lgal-doser-card", LgalDoserCard, "LGAL Doser", "Overview of the pumps of an LG Aquatic Life doser; a tap opens the pump's page (navigation_path)."],
  ["lgal-doser-pump-card", LgalDoserPumpCard, "LGAL Doser pump", "Everything about one pump: container (refilled, edit), dosing, schedule, calibration and pump tube."],
  ["lgal-doser-manual-card", LgalDoserManualCard, "LGAL Doser manual dosing", "Dose one pump by hand."],
  ["lgal-doser-schedule-card", LgalDoserScheduleCard, "LGAL Doser schedule", "Edit the dosing schedule of one pump."],
  ["lgal-doser-boost-card", LgalDoserBoostCard, "LGAL Doser boost", "Extra amount for one pump over days or doses."],
  ["lgal-doser-calibration-card", LgalDoserCalibrationCard, "LGAL Doser calibration", "Calibrate one pump step by step."],
  ["lgal-doser-usage-card", LgalDoserUsageCard, "LGAL Doser consumption", "Daily limit, last run, total and pump tube of one pump; fill and empty the tube."],
  ["lgal-doser-pump-settings-card", LgalDoserPumpSettingsCard, "LGAL Doser pump settings", "Name, mode, speed, daily limit, empty container, thresholds and reminder of one pump."],
  ["lgal-doser-device-card", LgalDoserDeviceCard, "LGAL Doser device", "Status LED night mode, lock times, restart and firmware of a doser."],
  ["lgal-doser-history-card", LgalDoserHistoryCard, "LGAL Doser history", "Dosed amount per day and pump."],
];
window.customCards = window.customCards || [];
for (const [tag, cls, name, description] of CARDS) {
  if (!customElements.get(tag)) customElements.define(tag, cls);
  if (!window.customCards.some((c) => c.type === tag)) window.customCards.push({ type: tag, name, description, preview: false });
}
if (!customElements.get("ll-strategy-dashboard-lgal-doser")) customElements.define("ll-strategy-dashboard-lgal-doser", LgalDoserStrategy);
window.customStrategies = window.customStrategies || [];
if (!window.customStrategies.some((s) => s.type === "lgal-doser")) {
  window.customStrategies.push({
    type: "lgal-doser", strategyType: "dashboard", name: "LGAL Doser",
    description: "Overview of every LG Aquatic Life doser and a page per pump for dosing, schedule, boost, calibration and settings.",
  });
}
console.info(`%c LG Aquatic Life cards %c ${VERSION} `, "background:#0d263b;color:#d69f31;font-weight:bold", "background:#3595a2;color:#fff");
})();
