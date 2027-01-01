<!-- SPDX-FileCopyrightText: 2026 Lars Greiss / LG Aquatic Life -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<p align="center"><a href="https://github.com/ssiergl/lgal-brand"><img src="https://raw.githubusercontent.com/ssiergl/lgal-brand/main/logo/lgal-plaque.svg" width="200" alt="LG Aquatic Life"></a></p>

# LG Aquatic Life für Home Assistant

**English:** the documentation in English is in [README.md](README.md).

Eigene Integration für die Geräte von **LG Aquatic Life**. Sie spricht jedes Gerät direkt im lokalen
Netz über dessen REST-API und eine Live-WebSocket-Verbindung an: keine Cloud, kein MQTT-Broker, keine
zusätzlichen Container. Geräte im Netz werden von selbst gefunden (mDNS); du fügst nur einen
API-Schlüssel ein.

Sie kennt den **LGAL Doser** (1 bis 5 Pumpenköpfe, Firmware `lgal_doser`) und das **LGAL Meter** (pH,
Leitfähigkeit und Salinität oder nur die Temperatur, Firmware `lgal_meter`) und ist für weitere
Gerätetypen gebaut: Jeder ist ein kleines Modul (siehe
[Einen Gerätetyp hinzufügen](#einen-gerätetyp-hinzufügen)).

Für den Doser sind Dashboard-Karten dabei (eine Übersicht aller Pumpen, je Aufgabe einer Pumpe eine
Karte, das Gerät und ein Verlaufsdiagramm), dazu eine **Dashboard-Vorlage**, die eine Übersicht und je
Pumpe eine Seite von selbst aufbaut. Die Integration trägt sie selbst als Dashboard-Ressourcen ein. Die
Messwerte eines Meters sind gewöhnliche Sensoren, für die Karten von Home Assistant.

Voraussetzung: **Home Assistant 2026.10** oder neuer (die Pumpen sind Untergeräte des Dosers). Ab
Doser-Firmware 0.1.1 kommen die Funktionen für einen leeren Behälter (Alarm, Pausieren, Menge seit leer),
Schlauch leeren, die Boost-Vorschau und die Sperrzeit-Option „Nachfragen“ dazu, ab 0.1.8 der Alarm
für eine ausgefallene oder verpasste Dosis; mit älterer Firmware fehlen nur diese Entitäten und Optionen.

## Inhalt

- [Installation](#installation)
- [Einrichtung](#einrichtung)
  - [Weboberfläche in der Seitenleiste](#weboberfläche-in-der-seitenleiste)
- [Geräte und Entitäten](#geräte-und-entitäten)
- [Aktionen](#aktionen)
- [Ereignisse](#ereignisse)
- [Dashboard-Karten](#dashboard-karten)
- [REST/WebSocket oder MQTT?](#restwebsocket-oder-mqtt)
- [Fehlersuche](#fehlersuche)
- [Einen Gerätetyp hinzufügen](#einen-gerätetyp-hinzufügen)
- [Entwicklung und Tests](#entwicklung-und-tests)

## Installation

**Marketplace (Home Assistant 2026.11 und neuer):** **Einstellungen → Marketplace**, oben rechts
*Add from link* (Hinzufügen per Link), `ssiergl/lgal-ha` (oder `https://github.com/ssiergl/lgal-ha`)
eingeben, falls gefragt Typ *Integrations* wählen. „LG Aquatic Life“ installieren und Home Assistant
neu starten. Neue Versionen erscheinen danach als Update.

**HACS (Home Assistant 2026.10):** HACS → ⋮ → Benutzerdefinierte Repositories →
`https://github.com/ssiergl/lgal-ha`, Typ *Integration*; installieren, neu starten. Ab 2026.11 zieht
HACS von selbst in den Marketplace um.

**Von Hand:** `custom_components/lg_aquatic_life` in den Ordner `custom_components` deiner
Home-Assistant-Konfiguration kopieren und neu starten.

## Einrichtung

1. In der Weboberfläche des Geräts auf die **Profi**-Ansicht schalten und **Einstellungen → Anmeldung →
   API-Schlüssel** öffnen. Einen Schlüssel für Home Assistant anlegen und kopieren (`lgal_…`). Du wählst
   dabei, was der Schlüssel darf (ein Doser ab Firmware 0.1.8): *Steuern* reicht für alles, was diese
   Integration tut, *Nur lesen*, wenn Home Assistant das Gerät nur lesen soll (siehe unten). Ein Gerät
   hält bis zu vier Schlüssel; wird der Schlüssel gelöscht, ist Home Assistant wieder ausgesperrt.
2. In Home Assistant erscheint das Gerät meist unter **Einstellungen → Geräte & Dienste → Entdeckt**.
   *Hinzufügen* klicken und den Schlüssel einfügen. Sonst die Integration **LG Aquatic Life**
   hinzufügen und Adresse (`lgal-doser-xxxx.local`, `lgal-meter-ph-xxxx.local` oder die IP-Adresse) und
   Schlüssel eingeben.
3. Der Einrichtungsassistent des Geräts muss abgeschlossen sein; bis dahin meldet die Integration das.

Wird der Schlüssel am Gerät gelöscht oder ersetzt, fragt Home Assistant nach einem neuen
(erneute Authentifizierung).

**Nur lesen oder steuern.** Beim Hinzufügen wählst du, ob Home Assistant das Gerät **steuern** darf
(Einstellungen ändern, Firmware installieren, bei einem Doser auch dosieren, stoppen, Schlauch füllen,
kalibrieren und Zeitpläne ändern). Standard ist aus: Home Assistant **liest** dann nur. Alle Werte
bleiben sichtbar, die Einstellungen (Betriebsart, Geschwindigkeit, Tageslimit, Behältergröße, …)
erscheinen als Sensoren statt als Bedienelemente, Aktionen, die etwas ändern, werden abgelehnt, und die
Karten zeigen nur Werte (die Dashboard-Vorlage lässt die Bedienkarten weg). Ändern jederzeit unter
**Einstellungen → Geräte & Dienste → LG Aquatic Life → Konfigurieren**; das Gerät wird dann mit den
anderen Entitäten neu eingerichtet. Vor dieser Option hinzugefügte Geräte behalten die Steuerung.
*Neu konfigurieren* am Eintrag der Integration ändert Adresse und Schlüssel. Eine neue Adresse wird von
selbst übernommen (mDNS): wenn DHCP eine andere IP-Adresse vergibt, oder wenn sich der `.local`-Name
ändert, weil das Gerät einen anderen Namen bekommen hat. Nur ein Name, den dein Router dem Gerät gibt,
bleibt so, wie du ihn eingetragen hast.

### Weboberfläche in der Seitenleiste

Optional, standardmäßig aus: **Einstellungen → Geräte & Dienste → LG Aquatic Life → Konfigurieren →
Weboberfläche in der Seitenleiste** zeigt die eigene Weboberfläche des Geräts unter **LG Aquatic Life**
in der Seitenleiste, zu Hause und unterwegs über Home Assistant Cloud (Nabu Casa) oder einen anderen
Fernzugriff auf Home Assistant. Ein Doser braucht dafür Firmware **0.1.3-rc.2** oder neuer (die Option
meldet es, wenn das Gerät eine ältere hat). Sind mehrere Geräte eingeschaltet, gibt es eine Geräteauswahl.

- Nur **Administratoren** von Home Assistant sehen das Panel und können die Seiten öffnen.
- Das Gerät fragt weiter nach **seinem eigenen Admin-Passwort**; Home Assistant meldet nicht für dich an.
- Home Assistant reicht die Seiten durch wie das Ingress seiner Apps: ein kurzlebiges Cookie nur für den
  Gerätepfad (HttpOnly, SameSite=Strict, 15 Minuten, erneuert solange das Panel offen ist), keine
  Anmeldung von Home Assistant erreicht das Gerät, und nur das eigene Sitzungs-Cookie des Geräts geht hin.
- Die Seiten laufen dann unter der Adresse von Home Assistant. Die Option nur für ein Gerät einschalten,
  dem du vertraust, wie bei jeder App mit Oberfläche in der Seitenleiste.
- Das Gerät begrenzt falsche Passwörter pro IP-Adresse. Über Home Assistant kommt jeder Versuch von
  dessen Adresse; eine Sperre nach zu vielen falschen Passwörtern gilt dann für alle, die das Gerät über
  Home Assistant öffnen (der API-Schlüssel der Integration ist nicht betroffen).

## Geräte und Entitäten

Jeder Doser ist ein Gerät, **jeder bestückte Pumpenkopf ein eigenes Untergerät**, benannt wie die
Pumpe (z. B. „KH“). Gib dem Doser einen Bereich und lass den der Pumpenköpfe leer: Sie übernehmen
den Bereich des Dosers (einen eigenen nur für einen Kopf, der woanders steht). Die Entitäts-IDs
enthalten die Nummer der Pumpe, nicht ihren Namen, z. B. `sensor.lgal_doser_5_1122_pump_2_container_level`
mit dem angezeigten Namen „KH Füllstand“, und die Entitäten des Dosers selbst enthalten keinen Bereich,
z. B. `binary_sensor.lgal_doser_5_1122_alarm`. Benennst du eine Pumpe um oder stellst den Doser in
einen anderen Bereich, ändern sich die angezeigten Namen, die IDs (und damit deine Automationen)
bleiben. Alte IDs, die Home Assistant beim Entfernen und erneuten Hinzufügen der Integration
zurückgibt, werden einmal auf dieses Schema umbenannt; IDs, die du danach selbst änderst, bleiben.
Nicht bestückte Köpfe bekommen kein Gerät. Werden Köpfe bestückt oder entfernt (Servicebereich des
Geräts), lädt die Integration von selbst neu und entfernt die Geräte nicht mehr vorhandener Köpfe;
ebenso nach einem Firmware-Update des Geräts, das neue Entitäten mitbringen kann.

Wird eine Pumpe am Gerät (oder über die Entität *Name*) umbenannt, ändert sich auch der Name ihres
Geräts in Home Assistant.

### Je Pumpe

| Entität | Typ | Hinweise |
|---|---|---|
| Behälterinhalt, Füllstand, Reichweite | Sensoren | ml (2 Nachkommastellen), %, ganze Tage abgerundet (0 = leer; `exact_days` als Attribut); nur wenn der Behälter verfolgt wird |
| Seit leer | Sensor | ml, die dosiert (oder beim Pausieren ausgelassen) wurden, seit der Behälter leer war, 0 nach dem Auffüllen; Anzahl Dosen als Attribut (das Gerät zählt bis 255) |
| Heute dosiert, Heute geplant, Gesamt dosiert | Sensoren | ml |
| Nächste Dosis, Menge nächste Dosis | Sensoren | Zeitpunkt und ml (mit Boost-Anteil) |
| Aktivität, Dosierfortschritt | Sensoren | Bereit / Dosiert / Füllt (`priming`) / Leert (`draining`) / Kalibriert, live über WebSocket; `paused`, solange ein leerer Behälter die Pumpe pausiert |
| Letztes Ergebnis | Sensor | Ergebnis des letzten Laufs (Erledigt, Abgebrochen, Treiberfehler, Gesperrt, durch einen Stromausfall unterbrochen, …); die Ursache eines Treiberfehlers als Attribut `fault` (z. B. `motor_open`: kein Motor angeschlossen) |
| Letzte Dosis | Sensor | Zeitpunkt: Ende der letzten Dosis, die etwas gefördert hat, egal wer sie gestartet hat (Zeitplan, Boost, von Hand, API, MQTT); mit Doser-Firmware vor 0.1.3 der Beginn der letzten geplanten Dosis oder des letzten Boosts, unbekannt nach einem Neustart des Dosers |
| Heute übersprungen | Sensor | mit dem Grund des letzten Auslassens |
| Boost Rest | Sensor | ml, die Einzelheiten des Boosts als Attribute |
| Zeitplan | Sensor | Keiner / Verteilt / Einzelzeiten; der ganze Plan und die Dosen von heute als Attribute |
| Kalibrierung, Kalibriert am | Sensoren | ml je Umdrehung |
| Pumpenschlauch-Betriebsstunden, Pumpenschlauch-Verschleiß | Sensoren | der Verschleißschlauch im Pumpenkopf |
| Läuft, Behälter leer, Behälter fast leer, Behälter wird knapp, Treiberfehler, Tageslimit erreicht, Kalibrierung fällig, Pumpenschlauch verschlissen, Boost, Kalibrierung wartet auf Messwert | Binärsensoren | *Behälter leer* ist ein kritischer Alarm (rote LED) bei 0 ml, zusammen mit *fast leer*; beide enden mit dem Auffüllen |
| Dosis-Alarm | Binärsensor | ab Firmware 0.1.8: Eine Dosis ist ausgefallen oder wurde verpasst, bis wieder eine läuft, oder der Pumpentreiber antwortet nicht. Grund (`reason`) und Stufe (`level`: `critical` = rote LED, `warning` = gelbe) als Attribute |
| Betriebsart | Auswahl | Automatisch / Nur manuell / Aus |
| Zeitplan | Schalter | Automatisch ↔ Nur manuell |
| Geschwindigkeit, Drehrichtung, Rückzug | Auswahlen | Drehrichtung und Rückzug standardmäßig deaktiviert |
| Bei leerem Behälter | Auswahl | Weiter dosieren (Standard) oder pausieren, bis er aufgefüllt ist |
| Tageslimit, Behältergröße, Behälterinhalt, Behälter-Warnung (Tage), Behälter-Alarm (Tage), Kalibrier-Erinnerung, Rückzug gegen Tropfen | Zahlen | Konfiguration |
| Dosiermenge | Zahl | wird in Home Assistant gehalten; die Taste *Dosieren* nimmt sie |
| Name | Text | bis zu 23 Bytes |
| Dosieren, Stopp, Behälter aufgefüllt, Pumpenschlauch getauscht, Boost beenden | Tasten | |
| Ereignisse | Ereignis | alles, was das Gerät für diese Pumpe aufzeichnet (siehe [Ereignisse](#ereignisse)) |

### Je Doser

| Entität | Typ | Hinweise |
|---|---|---|
| Alarm, Warnung | Binärsensoren | dieselben Regeln wie die Status-LED des Geräts; die Bedingungen als Attribut |
| Uhr, 24-V-Versorgung, Live-Verbindung | Binärsensoren | |
| Versorgungsspannung | Sensor | nur Platine v1.1 |
| Letzter Start, IP-Adresse, Netzwerk, Zeitquelle, Freier Speicher | Sensoren | Diagnose |
| Manuelle Dosis in Sperrzeit | Auswahl | Ablehnen / Warten / Nachfragen (der Aufrufer wählt mit der Option `lock` der Dosis; die Karten fragen nach) |
| LED-Nachtmodus, LED-Nacht Beginn/Ende, LED-Helligkeit nachts | Schalter, Zeiten, Zahl | |
| Neustart, Nach Updates suchen | Tasten | |
| Firmware | Update | eine veröffentlichte Firmware aus Home Assistant installieren, mit Fortschritt |
| Ereignisse | Ereignis | Systemereignisse, Sperrregeln, Alarme |

### Je Meter

Welche Entitäten es gibt, hängt vom Gerät ab: LGAL Meter pH, LGAL Meter EC oder LGAL Meter Temp. Wird
daraus ein anderes (`tools/provision.py --kind` seiner Firmware), verschwinden die Entitäten der alten
Art. Auch sein `.local`-Name ändert sich dann, und Home Assistant übernimmt ihn.

| Entität | Typ | Hinweise |
|---|---|---|
| pH | Sensor | LGAL Meter pH |
| Salinität, Leitfähigkeit | Sensoren | LGAL Meter EC: PSU und µS/cm bei 25 °C |
| Temperatur | Sensor | nicht, wenn das Meter mit einer festen rechnet |
| Sonde, Temperaturfühler | Sensoren | Zustände: Bereit, Startet, Kalibrierung, Nicht kalibriert, Kein brauchbarer Wert, Kein EZO, … |
| Zustand der Sonde | Sensor | LGAL Meter pH: Gut, Altert, Verbraucht, Zweifelhaft, aus der letzten Kalibrierung; Steilheit und Versatz als Attribute |
| Kalibriert am, Nächste Kalibrierung | Sensoren | die zweite nur für pH |
| Kalibrierung fällig | Binärsensor | LGAL Meter pH |
| Wasser, Temperatur des Wassers, Feste Temperatur, Kalibrier-Erinnerung | Auswahlen, Zahlen | die Einstellungen des Meters |
| Untere und obere Grenze von pH, Salinität (im Süßwasser Leitfähigkeit) und Temperatur | Zahlen | außerhalb davon gibt es einen Alarm; 0 bei der unteren und die größte Zahl bei der oberen heißen keine Grenze |
| Alarm, Warnung | Binärsensoren | dieselben Regeln wie die Status-LED des Geräts; die Bedingungen als Attribut |
| Uhr, Versorgung, Live-Verbindung | Binärsensoren | |
| Versorgungsspannung, letzter Start, Netzwerk, LED, Neustart, Firmware | | wie bei einem Doser |

Kalibriert wird am Gerät oder in seiner Weboberfläche, nicht aus Home Assistant.

### Aktualisierung

Live-Werte eines Dosers (Aktivität, Fortschritt, Behälter, heute dosiert) kommen als Push über den
WebSocket, sofort und mindestens alle 10 s. Ebenso ein neuer Zustand eines Meters, zum Beispiel eine
Sonde ohne brauchbaren Wert; seine Messwerte werden abgefragt, denn sie bewegen sich immer ein wenig, und
Home Assistant speichert jede Änderung. Alles andere wird alle 30 s abgefragt (alle 10 s, solange die
Live-Verbindung fehlt); Zeitpläne, Systeminfos, LED und Firmware-Stand alle 5 Minuten und um
Mitternacht.

## Aktionen

Die Aktionen sind für den Doser. Alle nehmen ein `device_id`: ein **Pumpengerät** oder den **Doser**
zusammen mit `pump: 1…5`.

| Aktion | Was sie tut |
|---|---|
| `lg_aquatic_life.dose` | jetzt `amount` ml dosieren (optional `speed`; `lock: queue/override`, wenn der Doser in einer Sperrzeit nachfragen soll) |
| `lg_aquatic_life.stop` | eine Pumpe stoppen (der Doser stoppt je eine Pumpe; ein „alles stoppen“ gibt es nicht) |
| `lg_aquatic_life.prime` | den Schlauch mit der Geschwindigkeit der Pumpe füllen: `action: start` mit `duration` (s), oder halten mit `start` + `beat` (alle < 1,5 s) + `stop` |
| `lg_aquatic_life.drain` | den Schlauch rückwärts in den Behälter leeren, dieselben Felder wie `prime` (vorher das Schlauchende aus dem Aquarium nehmen) |
| `lg_aquatic_life.calibrate` | `start` (optional Zielmenge `amount`; läuft mit der Geschwindigkeit der Pumpe, mit der sie auch dosiert), dann `apply` mit der gemessenen Menge `amount`, oder `cancel` |
| `lg_aquatic_life.set_container` | `capacity` allein = ein neuer voller Behälter dieser Größe; `remaining` setzt den Inhalt |
| `lg_aquatic_life.refill` | Behälter bis zu seiner Größe aufgefüllt |
| `lg_aquatic_life.set_tube_hours` | Pumpenschlauch getauscht (`hours: 0`) oder seine Stunden setzen |
| `lg_aquatic_life.set_schedule` | ein Plan aus Feldern (`kind`, `amount`, `doses`, `start`, `end`, `times`, `days`, `weekdays`, `every`, `anchor`, `power_loss`, `catch_up_min`) oder das JSON des Geräts als `schedule` |
| `lg_aquatic_life.start_boost` / `stop_boost` | zusätzlich `amount` ml über `days` Tage oder `doses` Dosierungen |
| `lg_aquatic_life.preview_boost` | was ein jetzt gestarteter Boost über `days` oder `doses` abdecken würde: Anzahl geplanter Dosen und sein Ende (Antwort) |
| `lg_aquatic_life.set_lock_rules` | Sperrzeiten zwischen Pumpen (`rules: [{pumps: [1, 2], gap_min: 5}]`) und `manual: reject/queue/ask` |
| `lg_aquatic_life.get_history` | Ereignisse des Geräts, die letzten `days` (1–90) Tage oder `from_date` bis `to_date` (Antwort) |
| `lg_aquatic_life.get_daily_history` | dosierte ml, Dosen und ausgelassene Dosen je Tag und Pumpe, dieselben Zeiträume (Antwort) |

Fehler des Geräts kommen als verständliche, übersetzte Meldungen zurück (z. B. „Der Zeitplan
überschreitet das Tageslimit.“, „Eine Sperrzeit zu Pumpe 2 läuft; möglich ab 10:05.“).

```yaml
# 24 ml in 12 Dosen zwischen 08:00 und 20:00, jeden Tag
action: lg_aquatic_life.set_schedule
data:
  device_id: <Pumpengerät>
  kind: spread
  amount: 24
  doses: 12
  start: "08:00"
  end: "20:00"
  days: daily
```

```yaml
# Tagesmengen der letzten 14 Tage als Antwort
action: lg_aquatic_life.get_daily_history
data:
  device_id: <Doser-Gerät>
  days: 14
response_variable: history
```

## Ereignisse

Alles, was ein Doser in seiner Historie aufzeichnet (Dosierungen, ausgelassene Dosen, Füllen, Leeren,
Kalibrierung, Behälter, Pumpenschlauch, Alarme, Boost, Änderungen an Betriebsart und Zeitplan,
Systemereignisse), ist

- eine **Ereignis-Entität** je Pumpe und eine je Doser (in der Oberfläche als Auslöser von Automationen
  nutzbar), und
- ein Ereignis `lg_aquatic_life_event` auf dem Event-Bus, mit `device_id` (Doser), `pump_device_id`,
  `host` und den Feldern des Historien-Eintrags des Geräts: `kind`, `pump` (0 = Gerät), `code` (Ergebnis,
  Grund oder Alarm), `source` (schedule, manual, api, boost, …), `utc`, `local` und die Mengen der Art.

```yaml
triggers:
  - trigger: event
    event_type: lg_aquatic_life_event
    event_data:
      kind: skip
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Dosis von Pumpe {{ trigger.event.data.pump }} ausgelassen ({{ trigger.event.data.code }})"
```

## Dashboard-Karten

Die Integration liefert die Karten aus (`/lg_aquatic_life_static/lgal-cards.js`) und trägt sie selbst
als Dashboard-Ressource ein (Speichermodus). Im YAML-Modus die Ressource selbst eintragen:

```yaml
lovelace:
  resources:
    - url: /lg_aquatic_life_static/lgal-cards.js?v=0.7.3
      type: module
```

Alle Karten haben einen visuellen Editor und finden den Doser und seine Pumpen selbst. Farben, Flächen,
Tasten und Felder kommen aus deinem Home-Assistant-Theme, ebenso Schriftgrößen und -stärken, die
Rundung der Ecken und der Hintergrund der Dialoge (`--ha-font-size-*`, `--ha-font-weight-*`,
`--ha-border-radius-*`): Die im Benutzerprofil eingestellte Textgröße gilt auch für die Karten. Die
Texte folgen der Sprache des Benutzers (Deutsch oder Englisch).

Die Eingabefelder sehen aus wie die von Home Assistant und nehmen wie diese `card-background-color` als
Fläche. Ein Theme mit durchscheinenden Karten kann ihnen eine eigene Fläche geben:

```yaml
    lgal-input-background-color: "rgba(0, 0, 0, 0.2)"
    lgal-input-background-color-hover: "rgba(0, 0, 0, 0.3)"
```

### Dashboard-Vorlage

**Einstellungen → Dashboards → Dashboard hinzufügen → LGAL Doser** legt ein Dashboard an, das sich
selbst aufbaut: je Doser eine Übersicht (Behälter, Historie, Gerät) und je Pumpe eine **Unterseite**,
aufgebaut wie die Pumpenseite des Geräts: links die Übersicht der Pumpe (Behälter und alle Werte),
Dosierplan, Boost und Verbrauch; rechts manuelle Dosierung, Kalibrierung und Pumpeneinstellungen;
darunter die Historie. Tippen auf einen Behälter öffnet die Seite der Pumpe, der Zurück-Pfeil führt
zurück, wie überall in Home Assistant. Neue Pumpen erscheinen von selbst. Wer das Layout ändern will,
nimmt im Menü des Dashboards *Kontrolle übernehmen* (ab dann ist es ein gewöhnliches Dashboard). In YAML:

```yaml
strategy:
  type: custom:lgal-doser
```

### Doser-Übersicht — `custom:lgal-doser-card`

Je Pumpe ein Messzylinder mit dem Füllstand in %, einer ml-Skala, der Restmenge, der Reichweite in
ganzen Tagen („< 1 Tag“, solange noch etwas da ist; gelb/rot unter den Warn- und Alarmschwellen der
Pumpe), ein leerer Behälter rot mit „Leer · seitdem x ml dosiert“ (oder *ausgelassen*, wenn die Pumpe
pausiert, dann auch mit dem Chip *Pausiert*), der Fortschritt von heute, die nächste Dosis (mit
Boost-Anteil hervorgehoben) und kleine Symbole für eine laufende Pumpe, Alarme, Warnungen und Boost.
Tippen öffnet die Seite der Pumpe (`navigation_path`), ohne diese den Mehr-Info-Dialog der Aktivität
der Pumpe. Fortschritt und Stopp einer Dosis von Hand stehen auf dieser Seite, in der Karte *Manuelle
Dosierung*.

Die Pumpen stehen nebeneinander, so weit die Breite der Karte reicht: alle in einer Reihe (Desktop),
sonst zwei je Reihe (Tablet: 2, 2 und 1), auf dem Handy und im Browserfenster bis etwa 500 px eine.
`max_columns: 4` begrenzt auf höchstens vier, auch wo alle fünf passen würden.

```yaml
type: custom:lgal-doser-card
# device: <ID des Doser- oder Pumpengeräts>  # optional; ohne der erste Doser, ein Pumpengerät zeigt nur diese Pumpe
# pumps: [1, 2, 3]                    # optional; Standard: jede bestückte Pumpe
# title: Dosierung                    # optional; standardmäßig kein Titel
# navigation_path: pump-{pump}        # eine Ansicht dieses Dashboards ({pump} = Pumpennummer) oder ein absoluter Pfad
# max_columns: 4                      # höchstens so viele Pumpen je Reihe
# show_alerts / show_icons / show_mode / show_scale / show_amount /
# show_days_left / show_today / show_next: true
```

### Was eine Karte zeigt

Im Editor jeder Karte gibt es den Bereich **Anzeige** mit einem Schalter für jeden Teil, der wegfallen
darf, alle standardmäßig an (`show_…: false` in YAML). Was eine Karte zum Arbeiten braucht (Mengen,
Start- und Speichern-Tasten, die Kalibrierschritte), bleibt immer.

| Karte | Schalter |
|---|---|
| Übersicht | max. Pumpen je Reihe, Alarme und Warnungen, Symbole, Betriebsart und *Pausiert*, ml-Skala, Restmenge, Reichweite, heute, nächste Dosis |
| Pumpen-Übersicht | Titel, Alarme und Warnungen, Behälter, *Nachgefüllt* und *Ändern*, Werte: Dosierung / Behälter / Pumpe |
| Manuelle Dosierung | Titel, Geschwindigkeit, heute dosiert und Tageslimit, Nachfrage vor dem Dosieren (`confirm`) |
| Verbrauch | Titel, Tageslimit, letzter Lauf, insgesamt dosiert, Pumpenschlauch (mit *Pumpenschlauch getauscht*), Füllen, Leeren |
| Dosierplan | Titel, 24-h-Balken, Assistenten, Wochentage, nach einem Stromausfall |
| Boost | Titel, Erklärung, Vorschau vom Gerät |
| Kalibrierung | Titel, Kalibrierstatus |
| Pumpeneinstellungen | Titel, Name, Betriebsart, Geschwindigkeit, Tageslimit, Behälter (bei leerem Behälter), Warnschwellen, Kalibrier-Erinnerung, Erweitert |
| Gerät | Titel, Neustart, LED-Nachtmodus, Sperrzeiten, Firmware |
| Historie | Titel, Tagesauswahl, Legende |

### Karten für eine Pumpe

Jede nimmt `device: <ID des Pumpengeräts>` (oder den Doser plus `pump: 2`); ohne beides nimmt sie die
erste Pumpe des ersten Dosers. Die Dashboard-Vorlage stellt sie auf eine Seite je Pumpe; du kannst sie
auch selbst anordnen, z. B. in einer Unteransicht (`subview: true`) je Pumpe.

| Karte | Was sie tut |
|---|---|
| `custom:lgal-doser-pump-card` | **Pumpen-Übersicht**: der Behälter wie auf der Übersichtskarte, darunter *Nachgefüllt* und *Ändern* (Behältergröße und Inhalt jetzt) wie am Gerät; die Alarme und Warnungen der Pumpe und jeder Wert der Pumpe in Gruppen (Dosierung, Behälter, Pumpe); Tippen auf eine Zeile öffnet die Entität. Nach dem Auffüllen mit einer Menge seit leer bietet sie an, diese **als Boost nachzuholen** (wie die Weboberfläche des Geräts; *Anpassen…* füllt die Boost-Karte). Die erste Karte der Pumpenseiten. |
| `custom:lgal-doser-manual-card` | **Manuelle Dosierung**: Menge, Geschwindigkeit, eine Bestätigung vor dem Start der Pumpe, Fortschritt und Stopp. In einer Sperrzeit mit der Option *Nachfragen* fragt sie, ob danach oder trotzdem dosiert werden soll (*Danach dosieren* / *Trotzdem dosieren*); solange ein leerer Behälter die Pumpe pausiert, ist Dosieren gesperrt. |
| `custom:lgal-doser-usage-card` | **Verbrauch**, wie die Karte *Verbrauch* am Gerät: Tageslimit, letzter Lauf (was, wie viel, Ergebnis), insgesamt dosiert, Betriebsstunden des Pumpenschlauchs mit Verschleißbalken; den Schlauch **füllen** und **leeren** durch Halten einer Taste; *Pumpenschlauch getauscht* (setzt den Zähler zurück, danach füllen und kalibrieren). |
| `custom:lgal-doser-schedule-card` | **Dosierplan**: die Dosen von heute auf einem 24-h-Balken, die Assistenten *Neuer Zeitplan…*, *Gesamtmenge anpassen…* und *Anzahl Dosierungen ändern…*, eine Zusammenfassung, die aktiven Wochentage (Antippen schaltet einen Tag ein oder aus) und *Bearbeiten…* für den ganzen Plan (Tagesmenge auf N Dosen verteilt oder bis zu 24 Einzelzeiten; täglich, an Wochentagen oder alle N Tage; Verhalten nach einem Stromausfall). Änderungen bleiben ein Entwurf bis *Plan speichern*; das Gerät prüft den Plan gegen das Tageslimit, die Sperrzeiten und die Laufzeit jeder Dosis, und eine Ablehnung zeigt die Karte an. |
| `custom:lgal-doser-boost-card` | **Boost**: zusätzliche Menge über 1–30 Tage oder die nächsten 1–100 Dosen (Tage für einen Plan, der jeden Tag läuft, sonst Dosen), mit der Vorschau des Geräts auf die abgedeckten Dosen, den Anteil je Dosis und sein Ende; warnt, wenn eine einzelne Dosis alles bekäme oder das Tageslimit überschritten wird; ein laufender Boost zeigt Rest, Ende und verbleibende Dosen und lässt sich beenden. |
| `custom:lgal-doser-calibration-card` | **Kalibrier-Assistent**: Schlauch füllen, den Auslass in einen Messbecher halten, die Zielmenge laufen lassen, eingeben, was im Becher ist, übernehmen oder verwerfen. |
| `custom:lgal-doser-pump-settings-card` | **Pumpeneinstellungen**: Name, Betriebsart (Automatisch / Nur manuell / Aus), Geschwindigkeit, Tageslimit, was bei leerem Behälter passiert (weiter dosieren / pausieren), Warn- und Alarmschwellen in Tagen, Kalibrier-Erinnerung und (wenn ihre Entitäten aktiviert sind) Drehrichtung und Rückzug gegen Tropfen. Jede Änderung gilt sofort. Behältergröße, Inhalt und *Nachgefüllt* stehen in der Pumpen-Übersicht, der Pumpenschlauch in der Verbrauchskarte. |

```yaml
type: custom:lgal-doser-schedule-card
device: <ID des Pumpengeräts>         # oder der Doser plus "pump: 2"
# title: KH-Plan
```

Halten von *Füllen* oder *Leeren* startet den Lauf und sendet, solange gehalten wird, ein
Lebenszeichen; die Integration hält den schnellen Herzschlag des Geräts. Verschwindet der Browser,
stoppt die Pumpe spätestens nach 1,5 s (und das Gerät stoppt selbst nach 500 ms ohne Herzschlag von
Home Assistant).

### Gerät — `custom:lgal-doser-device-card`

Doser neu starten, der Nachtmodus der Status-LED (an/aus, von/bis, Helligkeit), die **Sperrzeiten**
(Mindestabstand zwischen den Dosen zweier Pumpen und ob eine manuelle Dosis in einer Sperrzeit
abgelehnt wird, wartet oder nachfragt) und die Firmware-Version mit einem Link zum Update.

```yaml
type: custom:lgal-doser-device-card
# device: <ID des Doser-Geräts>       # optional; ohne der erste Doser
```

### Historie — `custom:lgal-doser-history-card`

Dosierte ml je Tag und Pumpe als Balken oder Linien (7/14/30/60/90 Tage zur Auswahl). Wie in den
Diagrammen von Home Assistant zeigt Überfahren oder Antippen eines Tages Menge und Dosen jeder Pumpe an
diesem Tag, und Antippen eines Namens in der Legende blendet diese Pumpe aus oder ein (die Skala folgt).
Das Diagramm wird in der Breite der Karte gezeichnet: Text und Höhe bleiben auf dem Handy und auf einem
breiten Bildschirm gleich.

```yaml
type: custom:lgal-doser-history-card
# device: <ID des Doser- oder Pumpengeräts>  # ein Pumpengerät zeigt nur diese Pumpe
# days: 14
# chart: bars                         # oder lines
```

## REST/WebSocket oder MQTT?

Die Geräte können auch an einen MQTT-Broker senden, mit *Home-Assistant-Discovery*. Das ist der Weg ohne
diese Integration (oder für andere Systeme, die MQTT lesen): Das Gerät erscheint dann über die
MQTT-Integration mit seinen Sensoren (beim Doser je Pumpe) und, wenn erlaubt, ein paar Steuerungen.

Diese Integration nutzt **kein** MQTT, sondern spricht direkt mit dem Gerät. Damit steht alles zur
Verfügung, was das Gerät kann (Zeitpläne, Kalibrierung, Boost, Sperrzeiten, Historie,
Firmware-Updates, Karten), ohne Broker und mit verständlichen Fehlermeldungen.

**Für Home Assistant nur einen der beiden Wege nutzen.** Mit dieser Integration in den MQTT-Einstellungen
des Geräts die *Home-Assistant-Discovery* ausschalten (oder MQTT ganz), sonst erscheint alles
doppelt. MQTT für andere Abnehmer (Node-RED, Logger, …) kann an bleiben.

## Fehlersuche

| Meldung | Ursache |
|---|---|
| *Der API-Key wurde abgelehnt.* | Schlüssel vertippt, am Gerät gelöscht, oder das Gerät wurde zurückgesetzt |
| *Der API-Key von Home Assistant darf dieses Gerät nur lesen.* | der Schlüssel hat die Stufe *Nur lesen*, Home Assistant darf das Gerät aber steuern: unter *Neu konfigurieren* einen Schlüssel mit *Steuern* eintragen oder die Steuerung unter *Konfigurieren* ausschalten |
| *Schließe zuerst die Ersteinrichtung des Geräts ab.* | zuerst den Einrichtungsassistenten in der Weboberfläche des Geräts durchlaufen |
| *Das Gerät ist nicht erreichbar.* | falsche Adresse, Gerät nicht im Netz, oder `.local`-Namen werden in deinem Netz nicht aufgelöst (die IP-Adresse nehmen) |
| *Das ist kein LG-Aquatic-Life-Gerät.* / *… wird noch nicht unterstützt.* | unter der Adresse antwortet ein anderes Gerät, oder ein Gerätetyp, den diese Version nicht kennt |
| *Live-Verbindung* aus | das Gerät erlaubt vier Live-Verbindungen (Tabs der Weboberfläche zählen mit); die Werte kommen dann per Abfrage alle 10 s |

Die Diagnosedaten (⋮ → *Diagnosedaten herunterladen* am Gerät) enthalten die Rohdaten des Geräts ohne
Schlüssel und MAC-Adresse. Debug-Protokoll:

```yaml
logger:
  logs:
    custom_components.lg_aquatic_life: debug
```

## Einen Gerätetyp hinzufügen

Den Gerätetyp bestimmt `firmware.project` aus `/api/v1/system/info`. Ein neuer braucht

1. eine Unterklasse von `LgalCoordinator` (`coordinator.py`), die ihre Daten aus den Endpunkten des
   Geräts füllt (`meter.py` ist das kurze Beispiel); was jedes Gerät von seiner Core-Firmware hat, liest
   sie von selbst: Systeminfos, Status-LED und Firmware-Update,
2. ihre Entitätsbeschreibungen in einem `ModelEntities` (`meter_entities.py`), neben denen, die jedes
   Gerät hat (`core_entities.py`),
3. einen Eintrag in `DEVICE_TYPES` (`models.py`) und die Texte in `tools/gen_translations.py`.

Konfigurationsablauf, Erkennung, API-Schlüssel, die Live-Verbindung, Übersetzung der Gerätefehler,
Diagnose und die Plattformen sind gemeinsam.

## Entwicklung und Tests

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements_test.txt
.venv/bin/python -m pytest tests
```

`requirements_test.txt` legt Home Assistant (über pytest-homeassistant-custom-component), dessen
Frontend für den Prüfstand und pytest-playwright für die Browser-Tests auf feste Versionen fest.

Die Tests starten die Geräte-Mocks der Firmware aus daneben liegenden Checkouts von
[lgal-doser](https://github.com/ssiergl/lgal-doser) (`../lgal-doser` oder `../lgal_doser`, oder
`LGAL_DOSER_REPO`) und [lgal-meter](https://github.com/ssiergl/lgal-meter) (genauso mit `meter`) und lassen
die Integration in einem echten Home-Assistant-Core laufen: Einrichtung, Untergeräte, Dosieren über die
Live-Verbindung, Füllen, Kalibrieren, Zeitpläne, Boost, Historien-Ereignisse, die drei Arten von Metern,
ihre Zustände, Einstellungen und Alarme, übersetzte Fehler, Konfigurationsablauf und erneute
Authentifizierung, die Weboberfläche in der Seitenleiste; dazu Prüfungen, dass Übersetzungen, Symbole,
Aktionen und die Kartendatei zusammenpassen.

Die Übersetzungen werden erzeugt: `tools/gen_translations.py` bearbeiten und ausführen

```bash
python3 tools/gen_translations.py custom_components/lg_aquatic_life/translations
```

`tools/dev_ha.py` startet einen kompletten lokalen Prüfstand: den Geräte-Mock des Dosers und Home Assistant (mit
installiertem `home-assistant-frontend`) in `./config`, eingerichtet mit einem Testbenutzer, dem
Mock-Doser und einem Dashboard aus der Dashboard-Vorlage, unter `http://127.0.0.1:8123/lgal-dev` (Benutzer
`dev`, Passwort `dev-password`).

### Browser-Tests

`tests/e2e/` bedient die Karten in Chromium (Playwright) gegen diesen Prüfstand: Pumpen je Reihe der
Übersicht bei 1400, 1000, 768 und 500 px und mit `max_columns`, die Anzeige-Schalter jedes
Karteneditors, nur lesen (Option `control` aus), manuelle Dosierung mit `confirm: false`, den Weg von
der Übersicht zu einer Pumpenseite und zurück und die Weboberfläche des Geräts in der Seitenleiste.

```bash
.venv/bin/playwright install chromium
.venv/bin/python tools/dev_ha.py   # in einem zweiten Terminal, bis es "ready" meldet
.venv/bin/python -m pytest tests/e2e
```

Ohne pytest-playwright oder einen laufenden Prüfstand werden sie übersprungen; `-m "not e2e"` lässt sie
weg.

GitHub Actions führen die Unit- und Browser-Tests bei jedem Push, Pull Request und Release aus,
hassfest und die HACS-Prüfung zusätzlich wöchentlich (`.github/workflows/`). Die Tests laufen in einem
Debian-13-Container (`python:3.14-slim-trixie`) mit den Geräte-Mocks aus Checkouts der Firmware;
*Actions* › *Tests* › *Run workflow* startet sie von Hand. Dort macht `LGAL_CI=1` aus einem fehlenden
Mock oder Prüfstand einen Fehler statt übersprungener Tests.
Die Browser-Tests bauen ihre Karten auf einem eigenen Dashboard auf (`lgal-e2e`, am Ende entfernt),
schalten den Doser kurz auf nur lesen und dosieren 0,1 ml am Mock. `--headed` zeigt den Browser;
`LGAL_E2E_URL`, `LGAL_E2E_USER` und `LGAL_E2E_PASSWORD` richten sie auf eine andere Instanz.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE). Name und Logo von LG Aquatic Life
(`custom_components/lg_aquatic_life/brand/`) kennzeichnen die Marke und fallen nicht unter die Lizenz.
