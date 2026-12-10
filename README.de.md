<p align="center"><a href="https://github.com/ssiergl/lgal-brand"><img src="https://raw.githubusercontent.com/ssiergl/lgal-brand/main/logo/lgal-plaque.svg" width="200" alt="LG Aquatic Life"></a></p>

# LG Aquatic Life für Home Assistant

Kurzfassung auf Deutsch. Die vollständige Doku (alle Entitäten, Aktionen, Karten-Optionen) steht in
[README.md](README.md).

Eigene Integration für die Geräte von **LG Aquatic Life**. Sie spricht jedes Gerät direkt im lokalen
Netz über dessen REST-API und eine Live-WebSocket-Verbindung an: keine Cloud, kein MQTT-Broker, keine
zusätzlichen Container. Geräte im Netz werden per mDNS von selbst gefunden; du fügst nur einen
API-Schlüssel ein.

Erster Gerätetyp ist der **LGAL Doser** (1 bis 5 Pumpenköpfe). Weitere Gerätetypen kommen als kleine
Module dazu. Dashboard-Karten und eine **Dashboard-Vorlage** (Übersicht plus eine Unterseite je
Pumpe) sind dabei und werden von der Integration selbst als Ressource eingetragen.

Voraussetzung: **Home Assistant 2026.10** oder neuer. Ab Firmware 0.1.1 kommen „Behälter leer“
(Alarm, Pausieren, Menge seit leer), Schlauch leeren, die Boost-Vorschau und die Sperrzeit-Option
„Nachfragen“ dazu; mit älterer Firmware fehlen nur diese Entitäten und Optionen.

## Installation

**Marketplace (Home Assistant 2026.11 und neuer):** **Einstellungen → Marketplace**, oben rechts
*Add from link* (Hinzufügen per Link), `ssiergl/lgal-ha` (oder `https://github.com/ssiergl/lgal-ha`)
eingeben, falls gefragt Typ *Integrations* wählen. „LG Aquatic Life" installieren und Home Assistant
neu starten. Neue Versionen erscheinen danach als Update.

**HACS (Home Assistant 2026.10):** HACS → ⋮ → Benutzerdefinierte Repositories →
`https://github.com/ssiergl/lgal-ha`, Typ *Integration*; installieren, neu starten. Ab 2026.11 zieht
HACS von selbst in den Marketplace um.

**Von Hand:** `custom_components/lg_aquatic_life` in den Ordner `custom_components` deiner
Home-Assistant-Konfiguration kopieren und neu starten.

## Einrichtung

1. In der Weboberfläche des Dosers auf die **Profi**-Ansicht schalten, **Einstellungen → Anmeldung →
   API-Schlüssel** öffnen, einen Schlüssel für Home Assistant anlegen und kopieren (`lgal_…`).
2. In Home Assistant erscheint der Doser meist unter **Einstellungen → Geräte & Dienste → Entdeckt**.
   *Hinzufügen* klicken und den Schlüssel einfügen. Sonst die Integration **LG Aquatic Life**
   hinzufügen und Adresse (`lgal-doser-xxxx.local` oder IP) und Schlüssel eingeben.
3. Der Einrichtungsassistent des Geräts muss abgeschlossen sein.

Wird der Schlüssel am Gerät gelöscht, fragt Home Assistant nach einem neuen.

**Nur lesen oder steuern.** Beim Hinzufügen wählst du, ob Home Assistant das Gerät **steuern** darf
(dosieren, stoppen, Schlauch füllen, kalibrieren, Zeitpläne und Einstellungen ändern, Firmware
installieren). Standard ist aus: Home Assistant **liest** dann nur. Alle Werte bleiben sichtbar, die
Einstellungen (Betriebsart, Geschwindigkeit, Tageslimit, Behältergröße, …) erscheinen als Sensoren statt
als Bedienelemente, Aktionen, die etwas ändern, werden abgelehnt, und die Karten zeigen nur Werte (die
Dashboard-Vorlage lässt die Bedienkarten weg). Ändern jederzeit unter **Einstellungen → Geräte &
Dienste → LG Aquatic Life → Konfigurieren**; das Gerät wird dann mit den anderen Entitäten neu
eingerichtet. Vor dieser Option hinzugefügte Geräte behalten die Steuerung.

### Weboberfläche in der Seitenleiste

Optional, standardmäßig aus: **Einstellungen → Geräte & Dienste → LG Aquatic Life → Konfigurieren →
Weboberfläche in der Seitenleiste** zeigt die eigene Weboberfläche des Geräts unter **LG Aquatic Life**
in der Seitenleiste, zu Hause und unterwegs über Home Assistant Cloud (Nabu Casa) oder einen anderen
Fernzugriff auf Home Assistant. Dafür braucht der Doser Firmware **0.1.3-rc.2** oder neuer (die Option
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
Pumpe (z. B. „KH"). Gib dem Doser einen Bereich und lass den der Pumpenköpfe leer: Sie übernehmen
den Bereich des Dosers (einen eigenen nur für einen Kopf, der woanders steht). Die Entitäts-IDs
enthalten die Nummer der Pumpe, nicht ihren Namen, z. B. `sensor.lgal_doser_5_1122_pump_2_container_level`
mit dem angezeigten Namen „KH Füllstand“, die Entitäten des Dosers selbst enthalten keinen Bereich,
z. B. `binary_sensor.lgal_doser_5_1122_alarm`. Benennst du eine Pumpe um oder stellst den Doser in
einen anderen Bereich, ändern sich die angezeigten Namen, die IDs (und damit deine Automationen)
bleiben. Alte IDs, die Home Assistant beim Entfernen und erneuten Hinzufügen der Integration
zurückgibt, werden einmal auf dieses Schema umbenannt; IDs, die du danach selbst änderst, bleiben. Pro Pumpe gibt es u. a.
Behälterinhalt (2 Nachkommastellen), Füllstand, Reichweite (ganze Tage, abgerundet; 0 = leer, genauer
Wert als Attribut `exact_days`), „Seit leer“ (ml und Dosen seit der Behälter leer war), heute
dosiert/geplant, nächste Dosis, Aktivität mit Fortschritt (live, auch „Leert“ und „pausiert“),
letztes Ergebnis, Zeitplan, Kalibrierung, Pumpenschlauch-Verschleiß, Alarme als Binärsensoren (neu:
**Behälter leer**, kritisch, zusammen mit „fast leer“, endet mit dem Auffüllen), Betriebsart, „Bei
leerem Behälter“ (weiter dosieren / pausieren), Tageslimit, Behältergröße, Name, Tasten für
Dosieren/Stopp/Aufgefüllt und eine Ereignis-Entität. Am Doser: Alarm und Warnung (wie die Status-LED), Uhr, 24-V-Versorgung,
Live-Verbindung, LED-Nachtmodus, Neustart und Firmware-Update. Gestoppt wird je Pumpe, wie in der Weboberfläche des Dosers.

## Aktionen

`dose` (mit `lock: queue/override` für die Sperrzeit-Option „Nachfragen“), `stop`, `prime`, `drain`
(Schlauch rückwärts in den Behälter leeren), `calibrate`, `set_container`, `refill`, `set_tube_hours`,
`set_schedule`, `start_boost`, `preview_boost` (welche Dosen ein Boost träfe und wann er endet),
`stop_boost`, `set_lock_rules` (`manual: reject/queue/ask`), `get_history`, `get_daily_history` (1–90
Tage oder `from_date`/`to_date`) (Domain `lg_aquatic_life`). Alle nehmen ein `device_id`: das Pumpengerät oder den Doser plus `pump: 1…5`.
Fehler des Geräts kommen als verständliche, übersetzte Meldung zurück.

Jeder Eintrag der Geräte-Historie (Dosierung, ausgelassene Dosis, Füllen, Leeren, Kalibrierung, Alarme, …)
ist ein Ereignis der Ereignis-Entitäten und ein `lg_aquatic_life_event` auf dem Event-Bus.

## Karten

Am einfachsten: **Einstellungen → Dashboards → Dashboard hinzufügen → LGAL Doser**. Das Dashboard
baut sich selbst: je Doser eine Übersicht (Behälter, Historie, Gerät) und je Pumpe eine
**Unterseite**, aufgebaut wie die Pumpenseite des Geräts: links Übersicht der Pumpe (Behälter und alle Werte), Dosierplan,
Boost und Verbrauch, rechts manuelle Dosierung, Kalibrierung und Einstellungen, darunter die Historie. Tippen auf einen Behälter öffnet die Seite der Pumpe, der
Zurück-Pfeil führt zurück – wie überall in Home Assistant. Neue Pumpen erscheinen von selbst; wer
das Layout ändern will, nimmt im Dashboard-Menü *Kontrolle übernehmen*. In YAML:
`strategy: {type: custom:lgal-doser}`.

```yaml
type: custom:lgal-doser-card            # Übersicht: ein Messzylinder je Pumpe mit Füllstand, ml-Skala,
                                        # Reichweite (ganze Tage, „< 1 Tag“), leer rot mit „Leer · seitdem
                                        # x ml dosiert/ausgelassen“ und „Pausiert“, heute, nächste Dosis
navigation_path: pump-{pump}            # Tippen öffnet diese Ansicht ({pump} = Pumpennummer);
                                        # ohne: Mehr-Info-Dialog der Pumpe
```

Die Pumpen stehen nebeneinander, so weit die Breite der Karte reicht: alle in einer Reihe (Desktop),
sonst zwei je Reihe (Tablet: 2, 2 und 1), auf dem Handy und im Browserfenster bis etwa 500 px eine.
`max_columns: 4` begrenzt auf höchstens vier, auch wo alle fünf passen würden.

Die Karten für eine Pumpe (`device: <Pumpengerät>` oder der Doser plus `pump: 2`), etwa für eine
eigene Unterseite je Pumpe:

| Karte | Inhalt |
|---|---|
| `custom:lgal-doser-pump-card` | Übersicht einer Pumpe: Behälter wie auf der Übersichtskarte, darunter „Nachgefüllt“ und „Ändern“ (Behältergröße, Inhalt jetzt) wie am Gerät; Alarme und Warnungen, alle Werte nach Dosierung, Behälter und Pumpe; Tippen auf eine Zeile öffnet die Entität. Nach dem Auffüllen das Angebot, die fehlende Menge als Boost nachzuholen. Erste Karte der Pumpenseiten |
| `custom:lgal-doser-manual-card` | Manuelle Dosierung (Menge, Geschwindigkeit, Bestätigung, Stopp); bei „Nachfragen“ in einer Sperrzeit: „Danach dosieren“ oder „Trotzdem dosieren“ |
| `custom:lgal-doser-usage-card` | Verbrauch wie die gleichnamige Karte am Gerät: Tageslimit, letzter Lauf, insgesamt dosiert, Pumpenschlauch (Stunden und Verschleiß), Schlauch füllen und leeren per Halten, „Pumpenschlauch getauscht“ |
| `custom:lgal-doser-schedule-card` | Dosierplan: 24-h-Balken, Assistenten (Neuer Zeitplan, Gesamtmenge, Anzahl Dosierungen), Wochentage zum Antippen, Editor (Tagesmenge verteilen oder Einzelzeiten, Tage, Stromausfall), speichern |
| `custom:lgal-doser-boost-card` | Boost über Tage (Plan täglich) oder Dosierungen (sonst), mit Vorschau vom Gerät (Dosen, Anteil je Dosis, Ende), Warnung bei nur einer Dosis oder über dem Tageslimit; laufenden Boost beenden |
| `custom:lgal-doser-calibration-card` | Kalibrier-Assistent Schritt für Schritt |
| `custom:lgal-doser-pump-settings-card` | Name, Betriebsart, Geschwindigkeit, Tageslimit, „Bei leerem Behälter“, Schwellen, Erinnerung, Erweitert; Behälter und Pumpenschlauch stehen in der Übersicht und im Verbrauch |
| `custom:lgal-doser-device-card` | (Doser) Neustart, Nachtmodus der Status-LED, Sperrzeiten (ablehnen / warten / nachfragen), Firmware |
| `custom:lgal-doser-history-card` | dosierte ml je Tag und Pumpe als Balken oder Linien (`chart: lines`), 7/14/30/60/90 Tage; ein Tag zeigt beim Überfahren oder Antippen die Mengen aller Pumpen, ein Name in der Legende blendet die Pumpe aus und ein |

**Was eine Karte zeigt:** Im Editor jeder Karte gibt es den Bereich **Anzeige** mit einem Schalter für
jeden Teil, der wegfallen darf, alle standardmäßig an (`show_…: false` in YAML): z. B. Titel, Alarme,
ml-Skala, Reichweite, nächste Dosis (Übersicht), „Nachgefüllt“/„Ändern“ und die Wertegruppen (Pumpen-Übersicht), Geschwindigkeit,
Nachfrage vor dem Dosieren (Manuell), Tageslimit, letzter Lauf, Pumpenschlauch, Füllen, Leeren (Verbrauch), 24-h-Balken, Assistenten, Wochentage
(Dosierplan), Erklärung und Vorschau (Boost), Kalibrierstatus, jeden Abschnitt der Pumpeneinstellungen
und der Gerätekarte, Tagesauswahl und Legende (Historie). Was eine Karte zum Arbeiten braucht (Mengen,
Start- und Speichern-Tasten, die Kalibrierschritte), bleibt immer.

Alle Karten haben einen visuellen Editor, finden Doser und Pumpen selbst, nehmen Farben, Flächen und
Bedienelemente aus dem Theme und sprechen Deutsch oder Englisch je nach Sprache des Benutzers.

Die Eingabefelder sehen aus wie die von Home Assistant und nehmen wie diese `card-background-color` als
Fläche. Ein Theme mit durchscheinenden Karten kann ihnen eine eigene Fläche geben:

```yaml
    lgal-input-background-color: "rgba(0, 0, 0, 0.2)"
    lgal-input-background-color-hover: "rgba(0, 0, 0, 0.3)"
```

## REST/WebSocket oder MQTT?

Der Doser kann auch an einen MQTT-Broker senden, mit *Home-Assistant-Discovery*. Das ist der Weg ohne
diese Integration (oder für andere Systeme, die MQTT lesen): Das Gerät erscheint dann über die
MQTT-Integration mit Sensoren je Pumpe und, wenn erlaubt, ein paar Steuerungen.

Diese Integration nutzt **kein** MQTT, sondern spricht direkt mit dem Gerät. Damit steht alles zur
Verfügung, was das Gerät kann (Zeitpläne, Kalibrierung, Boost, Sperrzeiten, Historie,
Firmware-Updates, Karten), ohne Broker und mit verständlichen Fehlermeldungen.

**Für Home Assistant nur einen der beiden Wege nutzen.** Mit dieser Integration in den MQTT-Einstellungen
des Dosers die *Home-Assistant-Discovery* ausschalten (oder MQTT ganz), sonst erscheint jede Pumpe
doppelt. MQTT für andere Abnehmer (Node-RED, Logger, …) kann an bleiben.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE). Name und Logo von LG Aquatic Life
(`custom_components/lg_aquatic_life/brand/`) kennzeichnen die Marke und fallen nicht unter die Lizenz.
