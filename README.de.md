# ⚡ Zero45 – Energiewende-Planspiel (Deutschland 2030–2045)

*English version: [README.md](README.md)*

Ein Planspiel für Gruppen: Teams bauen in vier Stufen ein Stromsystem für Deutschland, das
**zuverlässig**, **klimaneutral** und **bezahlbar** ist. Jede Stufe wird mit einem echten
Strommarktmodell (PyPSA + HiGHS) für alle 8.760 Stunden eines Jahres simuliert. Das Spiel läuft auf Deutsch oder
Englisch – festgelegt pro Spiel, umschaltbar pro Browser (siehe „Sprache“ unten) – auf einem Laptop im Raum, ohne Internet.

Die Spielidee stammt von **„Path to Zero“** von Jesse D. Jenkins und dem Princeton ZERO Lab. Zero45 ist eine
unabhängige, inoffizielle Adaption mit eigenem Modell und deutschen Daten; sie ist nicht mit der Princeton
University verbunden oder von ihr unterstützt (siehe [Credits](#credits)).

> **Bitte lesen:** Zero45 ist ein Lernspiel, keine Prognose – siehe [Einordnung](#einordnung-was-das-spiel-ist-und-was-nicht)
> und [Haftungsausschluss](#haftungsausschluss). Freie Software unter der [GPL-2.0-or-later](#lizenz).

**Dokumente** (im Ordner [`docs/`](docs/), deutsch und englisch): Spielregeln, Kurzanleitung, Hintergrund für die
Spielleitung, Spickzettel für die Spielleitung. Sie werden aus bearbeitbaren Quellen in `docs/src/` erzeugt – siehe
[Für Entwickler](#für-entwickler).

---

## Schnellstart

### 1. Einmalig: Installation
Nur auf dem Rechner der Spielleitung nötig – die Teams brauchen nur einen Browser.

Spiel herunterladen: auf GitHub **Code → Download ZIP** und entpacken, oder das Repository mit `git clone` holen.

**Windows** (PowerShell im Spielordner):
```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
**Mac/Linux**:
```bash
bash setup.sh
```
Das installiert [uv](https://docs.astral.sh/uv/) (Python-Paketmanager), ein eigenes Python und alle
Pakete in den Ordner `.venv`. Dauer: 1–3 Minuten, Internet nötig. **Nach jedem Update** des
Spielordners das Setup einmal erneut ausführen (mit Internet) – es installiert dann nur, was sich
geändert hat. Unterstützt: Windows 10/11 (auch ARM-Laptops), macOS ab 14 mit Apple-Chip (noch nicht auf einem echten Mac getestet), Linux x86_64. Auf
Intel-Macs und macOS 13 gibt es einige Pakete nicht fertig gebaut: dann in `pyproject.toml` die Zeile
`no-build = true` löschen (das Setup baut sie dann selbst und braucht dafür die Xcode Command Line Tools).
Fehlt uv, installiert das Setup uv 0.13.6 aus dessen GitHub-Release ins Benutzerprofil (`%USERPROFILE%\.local\bin`
bzw. `~/.local/bin`), geprüft gegen eine feste SHA-256-Prüfsumme: unter Windows der uv-Download selbst, auf Mac/Linux
der offizielle Installer dieses Releases (der den uv-Download prüft). Ein älteres uv wird auf 0.13.6 aktualisiert
(`uv self update`). Die Python-Version steht in `.python-version` (derzeit 3.13.18); uv
lädt sie beim Setup herunter. Auf Windows mit ARM-Prozessor läuft das Spiel nativ mit dem ARM64-Python. Zwei Pakete,
die PyPSA nur zum Lesen und Schreiben von Dateien braucht (pyarrow, pyogrio), gibt es dort nicht und werden weggelassen;
das Spiel nutzt sie nicht. Klappt etwas nativ nicht: `powershell -ExecutionPolicy Bypass -File .\setup.ps1 -X64`
installiert stattdessen das x64-Python (läuft emuliert, langsamer); ein späteres Setup ohne `-X64` wechselt zurück.

### 2. Spielen
| Was | Windows | Mac/Linux |
|---|---|---|
| **Netzwerk-Modus**: Gruppenspiel (Teams im WLAN) | `.\start_spiel.ps1` | `bash start_spiel.sh` |
| **Lokaler Modus**: nur dieser Rechner, mit Einzelspiel | `.\start_spiel.ps1 -Local` | `bash start_spiel.sh --local` |
| Lokaler Modus, öffnet direkt das Einzelspiel | `.\start_spiel.ps1 -Solo` | `bash start_spiel.sh --solo` |

Das Einzelspiel gibt es nur im lokalen Modus – im Netzwerk-Modus können Teams so keine eigenen
Spiele starten und Rechenleistung belegen.

Optionen: `-Port 8000` / `--port 8000`, `-Workers 3` / `--workers 3`. Netzwerk-Modus: `-Bind <IP>` / `--bind <IP>`,
`-NoFirewall` / `--no-firewall`, `-MaxHours 8` / `--max-hours 8` – siehe
[Netzwerk und Sicherheit](#netzwerk-und-sicherheit-am-spieltag).

Verweigert Windows das Skript („Die Ausführung von Skripts ist auf diesem System deaktiviert“ oder Sicherheitswarnung
für heruntergeladene Dateien), wie beim Setup starten: `powershell -ExecutionPolicy Bypass -File .\start_spiel.ps1`
(gilt nur für diesen Aufruf), oder die Skripte im Spielordner einmal freigeben: `Unblock-File .\*.ps1`.

**Rechenprozesse:** Die Zahl gleichzeitiger Berechnungen wird beim Start aus Kernen und freiem Arbeitsspeicher
bestimmt (je Prozess bis ~1,2 GB; das Fenster zeigt z. B. „Simulation processes: 2 (3.4 of 16 GB free …)“). Ab 12 GB
Arbeitsspeicher und 3 Kernen sind es mindestens 2. Mehr erzwingen: `.\start_spiel.ps1 -Workers 3` – reicht der
Speicher dann nicht, lagert Windows aus und es wird langsamer, aber nichts geht verloren. Der Spielserver selbst läuft
zusätzlich zu diesen Prozessen. Der **Systemcheck** auf der Spielleitungs-Seite misst, wie lange eine Stufe auf diesem
Rechner dauert. Ist der Port belegt, nimmt das Spiel automatisch den nächsten freien und zeigt ihn an.

**Spielleitung:** Im Netzwerk-Modus öffnet sich die Spielleitungs-Seite `/host` automatisch im Browser des
Spielleitungs-Rechners (Beamer-Laptop) und funktioniert nur dort – Handys im WLAN werden abgewiesen. Das
Standard-Passwort ist `energiewende`. Ein eigenes: vor dem Start `$env:PTZ_PASSWORD = "geheim"` (PowerShell) bzw.
`export PTZ_PASSWORD='geheim'` (Mac/Linux); `-Password` / `--password` geht auch, landet aber im Befehlsverlauf.
Soll die Spielleitung von einem anderen Gerät aus laufen: `-HostRemote` / `--host-remote` – nur mit eigenem Passwort
(mit dem Standard-Passwort startet das Spiel dann nicht). Das Passwort geht dann unverschlüsselt durchs Netz, also nur
für das Spiel verwenden. Eine Anmeldung gilt, bis der Server endet; nach einem Neustart meldet sich die Spielleitung
neu an. Falsche Passwörter von anderen Geräten werden gebremst: Nach 5 je Gerät oder 20 über alle Geräte innerhalb von
10 Minuten werden weitere Anmeldungen abgelehnt, bis die ältesten Versuche 10 Minuten alt sind (der Spiel-Laptop selbst
wird nie ausgesperrt).

Beim Start zeigt das Fenster das Netz und die Adressen an (Startfenster und Setup sind auf Englisch), z. B.:
```
Firewall: please confirm the Windows prompt (administrator rights). It opens the game port only for this network, ...
Firewall: port 8000 open for 192.168.43.0/24 on 'WLAN' while the game runs.
──────────────────────────────────────────────────
Mode:             network – teams in 'AndroidAP' (192.168.43.0/24)
Teams:            http://192.168.43.12:8000/join   (QR code on the game master page)
Game master:      http://192.168.43.12:8000/host   (this computer only)
Password:         energiewende (default)
Stops at:         18:30 (--max-hours; 0 = never)
Teams cannot connect?  See "Network and security" in the README.
```
Die Teams scannen den QR-Code auf der Spielleitungs-Seite oder öffnen die `/join`-Adresse.

### Sprache: Deutsch oder Englisch
**Sprache des Spiels** (Spiel-Einstellungen, „Ablauf“): In dieser Sprache starten Team-Seiten, Beitreten,
Beamer-Ansicht und Spielleitungs-Seite dieses Spiels. Vorausgewählt ist die Sprache, die die Spielleitungs-Seite gerade
zeigt; Vorlagen speichern sie mit. Unten links auf jeder Seite schaltet der Knopf **EN / DE** die Sprache um – pro
Browser, ohne Internet. Diese Wahl bleibt gespeichert (auch nach Neuladen oder in der nächsten Stufe) und hat Vorrang
vor der Sprache des Spiels. Deutsche und englische Teams können im selben Spiel spielen; Zahlen und Wertung sind
identisch. Seiten ohne Spiel (Startseite, Anmeldung der Spielleitung) starten auf Deutsch.

---

## Ablauf einer Spielrunde

1. Die Spielleitungs-Seite `/host` öffnet sich auf dem Beamer-Rechner; die **Spielleitung** meldet sich an und stellt im
   **Einstellungsfenster** Timer, Simulationen pro Stufe, Budget, Zufall usw. ein
   (als Vorlage speicherbar) → „Spiel erstellen“.
   Zwei fertige Vorlagen sind dabei: **Workshop 90 Min. (1. Runde)** (Bauphasen 20 / 9 / 6 / 6 Minuten, höchstens
   12 Teams) und **2. Runde / erfahrene Gruppen** (8 / 5 / 5 / 5 Minuten, gleiche Regeln und Ziele, als neues Spiel);
   beide geben jedem Team 5 Simulator-Läufe pro Stufe (Standard: 3).
   **Systemcheck** (auf dieser Seite und während des Spiels) rechnet in jedem Rechenprozess gleichzeitig eine
   anspruchsvolle Stufe 4 und schätzt, wie lange eine Stufe für die aktuelle und die höchste Zahl an Teams dauert.
   **Moderationshinweise:** Während des Spiels zeigt die Spielleitungs-Seite einen Kasten „Moderation: Stufe … · Phase“
   mit Ansagen für diese Phase, worauf man achten sollte (typische Fehler) und Live-Hinweisen aus den Plänen der Teams –
   z. B. welche Teams noch nicht getestet oder noch viele Bau-Token übrig haben, bei wem die gesicherte Leistung unter
   der Spitzenlast liegt oder die Wasserstoff-Kette unvollständig ist; nach der Berechnung beste Stufe,
   Versorgungslücken, höchster CO₂-Ausstoß und das günstigste Team. Er lässt sich einklappen und erscheint nie in der
   Beamer-Ansicht.
2. Die Lobby zeigt **QR-Code und PIN**. Teams scannen mit dem Handy oder öffnen `/join`, geben
   die PIN und einen Teamnamen ein.
3. **Stufe starten** → Bauphase mit Timer. Teams setzen Bau-Token, entscheiden über bestehende
   Kraftwerke, setzen Einfluss-Token ein und testen mit dem **Dispatch-Simulator**
   (normales Wetterjahr, begrenzte Anzahl Versuche; die Tabelle „Eure Testläufe“ listet alle Tests der Stufe mit
   Punkten und Kennzahlen, der beste ist mit ★ markiert, und „Wiederherstellen“ setzt den Plan eines früheren Tests
   zurück, ohne eine Simulation zu verbrauchen). Rechts zeigt „Euer Kraftwerkspark“ die gesicherte
   Leistung: Puffer nur mit Kraftwerken (grau), dazu zwei Ampeln: mit Speicher & Flex (grün ab +10 %)
   und mit Speicher, Flex & Leitungen (grün ab +30 %). Details hinter dem Info-Knopf. Auf Wasserstoff
   umgerüstete Gasturbinen zählen nur so weit als gesichert, wie Import und voller Speicher sie zwei
   Wochen lang versorgen (Dauer der kalten Dunkelflaute im Spiel). Der Simulator zeigt beim zweiten Test,
   was sich gegenüber dem letzten Test geändert hat. Bei 2 Minuten Restzeit erscheint ein Hinweis, der Timer blinkt.
   Auf dem Beamer zeigt die Spielleitung zu Beginn jeder Stufe groß, was neu ist (Verbrauch, Kohle, Ziele).
   **Beamer-Ansicht:** Der Knopf „Beamer-Ansicht“ auf der Spielleitungs-Seite öffnet einen zweiten Tab für den Beamer
   (auf den Beamer-Bildschirm ziehen; die Spielleitung arbeitet im ersten Tab weiter). Er folgt dem Spiel von selbst und
   zeigt nur, was alle sehen dürfen – keine Team-Links oder -Codes, keine Steuerung, keine Adressen: in der Lobby
   QR-Code, PIN und Teamnamen; in der Bauphase den großen Timer, wie viele Teams fertig sind, was neu ist und die Ziele
   der Stufe als Kacheln (5 Punkte, dazu was für 3 Punkte nötig ist); nach der Berechnung ein **Pop-up mit den
   Zufallsereignissen** (Wetterjahr, Nachfrage, Katastrophe ab welcher Woche, welche Teams Proteste hatten
   oder durch Klimaresilienz geschützt waren), danach Rangliste, Ziele der nächsten Stufe und Diagramme; am Ende
   Siegertreppchen und Auswertung.
   **Woche abspielen (optional):** Mit dem Schalter „Woche abspielen“ (Spieleinstellungen oder während des Spiels auf
   der Spielleitungs-Seite) kann die Spielleitung nach jeder Stufe eine Woche der letzten Stufe auf dem Beamer abspielen –
   Knopf „Woche auf dem Beamer abspielen“ auf der Spielleitungs-Seite (oder „Woche abspielen“ in der Beamer-Ansicht).
   Gezeigt wird die Woche mit der Katastrophe (darin die mit den größten Versorgungslücken), sonst die Woche mit den
   größten Lücken des Jahres oder die mit dem wenigsten Wind und Sonne. Bis zu vier Teams nebeneinander (erster und
   letzter Platz und die Teams mit Stromlücken; andere lassen sich auswählen); eine rote Linie läuft in etwa 35 Sekunden
   durch die Woche (2× und 4× schneller), ein Ticker zeigt, welchen Teams in dieser Stunde Strom fehlt. Ausgeschaltet
   (Standard): keine Knöpfe, es ändert sich nichts.
4. Die Spielleitung beendet die Bauphase (nichts passiert automatisch; haben noch nicht alle Teams „Fertig“ gemeldet,
   fragt das Spiel vorher nach). Dann werden für **alle
   Teams dieselben** Zufallsereignisse gezogen (Wetterjahr, Nachfrage, Katastrophe) und jedes
   Portfolio simuliert.
   Schlägt die Berechnung für ein Team fehl (z. B. zu wenig Arbeitsspeicher), zeigt die Spielleitungs-Seite
   **Fehlgeschlagene Teams neu berechnen** – mit denselben Ereignissen wie für alle anderen. Ohne Neuberechnung
   bekommen diese Teams für die Stufe keine Punkte. Eine einzelne Berechnung bricht spätestens nach 10 Minuten ab.
5. **Ergebnisse**: Rangliste, Punkte je Kategorie, Strommix- und Kraftwerkspark-Vergleich auf dem Beamer; jedes
   Team sieht seine Details mit Diagramm und einen 💡 Tipp: was am meisten Punkte kostet und welcher Hebel in seiner Lage
   am meisten bringt (z. B. „Legt einen Teil der alten Gaskraftwerke still“), ohne Mengen – derselbe Tipp wie im
   Simulator. Die Hebel sind mit dem Modell an 24 Situationen aus echten Spielen geprüft (`ptz/game/tips.py`). Darunter:
   was sich in der nächsten Stufe ändert, und die „Warum?“-Zeilen (knappste Stunde oder größte Lücke, Strommix,
   verlorener Wind- und Sonnenstrom ab 5 % und eine zum Wasserstoff, z. B. kaum genutzte H₂-Turbinen). Die Punkte-Kästen zeigen die Grenzen auf beiden
   Seiten des Ergebnisses mit dem Abstand. **„Kosten nach Bereichen“** teilt die €/MWh auf: Investitionen (neue
   Anlagen), Wartung & Personal (alle Anlagen), Brennstoff, CO₂-Preis, Importe minus Exporte, Wasserstoff-Import,
   Einfluss-Programme und Kredit.
   Die Knöpfe unter dem Diagramm (auch im Simulator) springen zu
   den wichtigen Wochen – größte Versorgungslücke, Katastrophe, Dunkelflaute, wenigster Wind, Spitzenlast, meiste
   fossile Erzeugung und weitere –, jeweils mit Datum und Kennzahl; Knöpfe für dieselbe Woche werden zusammengefasst.
   Ein Klick auf eine „Warum?“-Zeile unter den Punkten zeigt die passende Woche.
6. Nächste Stufe – insgesamt 4 Stufen: JETZT–2030, 2031–2035, 2036–2040, 2041–2045.
7. **Auswertung** (Spielende): je Team eine Linie über die Stufen für den Anteil von Wind und Sonne, CO₂, Kosten und
   Stunden mit Stromlücke (gestrichelt: der Wert für 5 Punkte), wofür jedes Team seine Bau-Token ausgegeben hat (mit
   Kredit, gekauften Einfluss-Token und verfallenen Token), die Kosten der letzten Stufe aufgeteilt je Team, eine Tabelle
   der wichtigsten Entscheidungen (was jedes Team gebaut hat, Einfluss-Karten und wann, bis wann es Kohle behielt,
   Proteste) und Fragen fürs Gespräch. Sie erscheint auf dem Beamer, auf der Spielleitungs-Seite und – sobald die
   Spielleitung **„Spiel beenden & Siegerehrung“** klickt – auf jedem Team-Gerät (Tab „Endstand“). Downloads dort und
   auf der Spielleitungs-Seite: **drucken / als PDF speichern** (Seite `/auswertung/<PIN>`, A4, für die Spielleitung und
   die Teams des Spiels) und **alle Ergebnisse als Excel** (Rangliste, jede Stufe jedes Teams mit Kennzahlen,
   Kostenaufteilung und Entscheidungen, Kraftwerksparks, Zufall).

Wenn ein Handy die Seite neu lädt, kommt das Team automatisch zurück. Spielstände werden laufend
im Ordner `games/` gespeichert und nach einem Neustart fortgesetzt.

**Mehrere Geräte pro Team:** Der Knopf mit dem Geräte-Symbol oben auf der Team-Seite (am Handy ganz unten) zeigt einen
QR-Code, einen Link und einen kurzen Team-Code (z. B. `K7M-4RP`, auf der Beitritts-Seite nach der PIN einzugeben), mit
dem weitere Geräte demselben Team beitreten – z. B. eines fürs Bauen, eines für den Simulator. Alle Geräte sehen und
ändern denselben Plan; Änderungen erscheinen auf den anderen Geräten nach etwa einer Sekunde. Fällt ein Handy aus, zeigt
die Spielleitung den Link für das Team über das Geräte-Symbol in der Teamliste (nicht am Beamer zeigen: wer den Link
oder Code hat, spielt für das Team mit). Das geht auch, wenn der Beitritt geschlossen ist. Ist ein Link oder Code in
falsche Hände geraten, meldet **Neuen Link und Code erzeugen** im selben Fenster alle Geräte des Teams ab; sie kommen
nur mit dem neuen Code wieder hinein (der Plan des Teams bleibt erhalten). Die Teamliste zeigt, wie viele Geräte jedes
Team gerade offen hat (Mauszeiger darüber: ihre Adressen) – mehr Geräte als Teammitglieder können heißen, dass ein
Link weitergegeben wurde. Die Höchstzahl der Teams lässt sich während des Spiels ändern.

### Punkte (je Stufe 0–5 pro Kategorie, max. 60)
- **Versorgungssicherheit:** Stunden mit Versorgungslücke (5 Punkte bei ≤ 3 h/Jahr – üblicher
  Zuverlässigkeitsstandard in Deutschland und Nachbarländern).
- **Klimaschutz:** zwei Bedingungen, es zählt der **schlechtere** Wert:
  1. **Anteil CO₂-frei** wie in der amtlichen Statistik (EEG-Ziel): CO₂-freie Erzeugung in Deutschland
     inkl. exportiertem Ökostrom, gemessen am Verbrauch; Importe zählen nicht, Abfall zur Hälfte
     (= (Verbrauch + Export − Import − fossile Erzeugung) ÷ Verbrauch, höchstens 100 %).
  2. **CO₂-Ausstoß in Deutschland** (Mt/Jahr, territorial wie im Klimaschutzgesetz; Exporte gleichen
     nichts aus). Die Grenzen sinken jede Stufe bis fast null: 5 Punkte bei ≤ 70 / 45 / 25 / 8 Mt
     (2030: KSG-Energiewirtschaft 108 Mt, davon Strom grob 70; 2035: G7-Zusage „Stromsektor weitgehend
     dekarbonisiert“; 2040: Kohleausstieg 2038 und Ende der Zertifikate im EU-Emissionshandel um
     2039/40; 2045: Netto-Treibhausgasneutralität – die Abfallverbrennung allein stößt ~5 Mt aus).
  5 Punkte nur bei Erreichen der politischen Ziele (Anteil 2030: 80 %, 2045 nahe 100 %).
- **Bezahlbarkeit:** Erzeugungs- und Speicherkosten in €/MWh – **ohne Netze, Umlagen, Steuern**,
  daher nicht mit dem Strompreis vergleichbar (Investitionen als Annuität, Wartung und Personal, variable
  Kosten, Brennstoff, CO₂-Preis, Importkosten abzüglich Exporterlösen, Kreditaufschlag,
  Kosten gekaufter Einfluss-Token). Bestehende Anlagen gehen nur mit Wartung und Personal ein.
  Nicht gedeckter Bedarf (10.000 €/MWh im Modell) zählt nicht für die Kosten-Punkte – eine Versorgungslücke kostet nur die Versorgungs-Punkte, nicht doppelt.
- **Proteste in der letzten Stufe** kosten keine Punkte: Sie stoppen die Hälfte dessen, was in dieser Stufe von der
  Technologie geplant war (nicht gebaut, nicht bezahlt; bei einem alten Kraftwerk geht die Hälfte vom Netz). Bis
  Dezember 2026 kostete jeder −2 Punkte – ältere Spielstände zeigen diesen Abzug weiter an.
- Angezeigt (nicht bepunktet): CO₂-Emissionen kumuliert in Gt, CO₂ je kWh (g/kWh, wie beim UBA; zusätzlich
  mit dem CO₂ der Importe).

### Spielmechanik
- **Bau-Token**: 1 Token = 10 Mrd. € Investition (einstellbar), 18 / 18 / 17 / 17 je Stufe – vorne
  mehr, wie der reale Investitionsbedarf (eigene Schätzung für den EEG-Ausbaupfad bei Wind und PV: ≈ 204 / 157 / 120 / 74 Mrd. €).
  Wie viele GW ein Token bringt, folgt aus den realen Kosten (z. B. ~7 GW Onshore-Wind, ~21 GW
  Freiflächen-PV). Kredit-Token möglich (+20 % Kosten, nur für genutzte).
- **Bestehende Kraftwerke** (Kohle, Gas, Biomasse; Laufwasser läuft fest mit): per Schieberegler weiterbetreiben
  oder endgültig stilllegen. Kohle folgt dem gesetzlichen Ausstiegspfad (KVBG) und läuft, solange sie
  behalten wird, in jeder Stunde mit mindestens 15 % Leistung (Fernwärme, Tagebau-Logistik); sie kann
  ihre Leistung nur um 40 % pro Stunde ändern. Wer z. B. 10 GW behält, erzeugt mindestens ~13 TWh
  Kohlestrom im Jahr.
- **Feste Anlagen** (weder ausbaubar noch stilllegbar, mit festem Fahrplan): Pumpspeicher 9,9 GW
  (Energieinhalt für ca. 6 h bei voller Leistung), bestehende Großbatterien 3,7 GW (ca. 1 h, altern bis
  2045 weg; Heimspeicher nicht berücksichtigt),
  Abfallverbrennung 1,9 GW (läuft immer, halb erneuerbar), Öl & sonstige Konventionelle 4,8 GW
  (Öl, Grubengas u. a.; bis 2035, ab 2040 stillgelegt) sowie Netz- und Kapazitätsreserve (11,1 GW bis 2035, danach
  3,6 GW; nur bei Knappheit, 500 €/MWh).
- **Altanlagen**: Die heutigen Wind- und Solaranlagen gehen nach und nach vom Netz (Wind an Land
  ~25 Jahre: 2045 noch ~30 %; Sonne ~30 Jahre: 2045 noch ~65 %; Offshore ~30 Jahre). Die Kacheln
  zeigen den Rückgang zur nächsten Stufe. Alte Windanlagen haben ein schwächeres Profil (Ø ~20 %
  onshore, ~34 % offshore); neue ~26–29 % bzw. ~45 % (Offshore inkl. Abschattung im Windpark-Cluster).
- **Neue Gasturbinen** (H₂-ready, ~41 % Wirkungsgrad, ~640 €/kW): günstige Reserve, stoßen CO₂ aus.
- **Batteriespeicher**: Energieinhalt für 4 Stunden bei voller Leistung (4 GWh je GW), ~92 % Wirkungsgrad für Laden und Entladen zusammen.
- **Biomasse-Flexibilisierung**: mehr Leistung bei gleicher Jahresenergie, höchstens bis zur
  dreifachen Leistung der weiterbetriebenen Biomasse.
- **Wasserstoff** – drei Bausteine, getrennt ausbaubar: **Elektrolyse** (~1.900 €/kW, 62–68 %,
  25 Jahre, ~5 GW je Token; nutzt in jeder Stunde, was die selbst gebauten Wind- und Solaranlagen des Teams
  gerade erzeugen – wie ein Liefervertrag, nach den EU-Regeln für grünen Wasserstoff (gleiche Stunde, neue
  Anlagen) – oder den deutschen Ökostrom-Überschuss, je nachdem, was größer ist; nie direkt Import- oder
  Fossilstrom), **Wasserstoff-Speicher** in Salzkavernen (~2,7 €/kWh H₂, 100 Jahre,
  ~3,7 TWh H₂ je Token) und **auf H₂ umgerüstete Gasturbinen** (Umrüstung der neu gebauten
  Gasturbinen, 120 €/kW ohne Token, ~41 %; danach nur noch Wasserstoff, kein Erdgas). Rundweg ≈ 25 %.
  Umrüsten geht erst, wenn Elektrolyse und Speicher gebaut oder in der Stufe eingeplant sind (oder Import
  über das Wasserstoff-Netz kommt). Freischaltung jeweils ab der nächsten Stufe: „Demonstrationsprogramm
  Wasserstoff“ → Elektrolyse, Speicher, Umrüstung; „Wasserstoff-Netz & Import“ → Speicher, Umrüstung,
  Import (keine Elektrolyse). Das Spiel zeigt an,
  wie viele Tage der volle Speicher die H₂-Turbinen versorgt, und warnt, wenn ein Baustein fehlt.
- **Import & Export**: Leitungen zu den Nachbarländern (25 / 28 / 32 / 35 GW, angelehnt an den
  TYNDP; mit „Netzausbau Europa“ +10 GW). Verfügbarkeit, Preis und CO₂ der Importe folgen stündlich der
  Knappheit bei den Nachbarn (aus deren Wetter und Verbrauch, TYNDP): bei europaweiter Dunkelflaute ist
  Import knapp und teuer. Die Nachbarn kaufen deutschen Strom, wenn sie ihn brauchen, und nehmen
  jederzeit bis zu 8 GW Überschuss ab (Wasserkraft-Speicher, Elektrolyse, Wärme). Ein Speicher im Ausland
  (Wasserkraft in Norwegen und den Alpen) nimmt Überschuss auf und gibt ihn später teurer zurück.
  Importkosten und Exporterlöse gehen in die Kosten ein; das CO₂ der Importe wird getrennt
  angezeigt (nicht in der deutschen Bilanz, wie in der amtlichen Statistik).
- **Flexible Verbraucher** (nur mit Einfluss-Token – eine Politik-Karte, wirkt also ab der Stufe, in der sie gespielt wird): E-Autos und Wärmepumpen
  verschieben Verbrauch innerhalb eines Tages (5 / 10 / 15 / 20 GW, Energie für 4 h Volllast), die Industrie verzichtet bei
  Knappheit (4 / 6 / 8 / 10 GW, 300 €/MWh, höchstens 200 Volllaststunden im Jahr). Ohne Token gibt es
  keine Lastflexibilität.
- **Einfluss-Token**: Klimaresilienz, Beschleunigte Innovation, Demonstrationsprogramm Wasserstoff,
  Wasserstoff-Netz & Import (Pipeline-H₂ für umgerüstete Gasturbinen ab 2035: 15 / 30 / 45 GW H₂
  ≈ 6 / 12 / 18 GW Strom, zu 140 / 125 / 110 €/MWh H₂ ≈ 4,2 / 3,8 / 3,3 €/kg – Annahme im Rahmen der Studien EWI 2025 und Fraunhofer HYPAT 2024, siehe DATA_SOURCES.md), Akzeptanz & Teilhabe,
  Netzausbau Europa, Flexible Verbraucher – je einmal pro Spiel. 2 zu Beginn; weitere kosten je 2 Bau-Token, das Geld
  zählt als Programmkosten in den Erzeugungs- und Speicherkosten. Zwei Gruppen: **Politik & Gesellschaft** (Akzeptanz,
  Innovation, Klimaresilienz, Flexible Verbraucher) wirkt ab der Stufe, in der die Karte gespielt wird; **Infrastruktur**
  (beide Wasserstoff-Karten, Netzausbau Europa) erst ab der nächsten Stufe. Karten ohne Wirkung in der letzten Stufe
  (Infrastruktur, Beschleunigte Innovation) lassen sich dort nicht spielen.
- **Spielregeln & Überblick**: Seite `/regeln` (Link auf der Startseite, Tab „Regeln“ bei den Teams,
  Knopf „Regeln zeigen“ bei der Spielleitung für den Beamer). Alle Zahlen kommen aus den aktuellen
  Spiel-Einstellungen.
- **Zufall**: Wetterjahr (normal 2008: 60 %, schwierig 1995: 30 %, extremer Winter 2009: 10 % –
  einstellbar), Nachfrageschock, Katastrophen
  (Sturm/Hochwasser, kalte Dunkelflaute, Hitze/Dürre) – für alle Teams gleich. Proteste
  und Lerneffekte sind teamspezifisch.

---

## Daten und Annahmen

Alle Zahlen stehen mit Quelle in `ptz/config/assumptions.yaml`; Spielparameter in
`ptz/config/game_default.yaml`.

| Bereich | Quelle |
|---|---|
| Wind- und PV-Profile (stündlich) | ENTSO-E PECD 3.1 (TYNDP 2024), Marktgebiet DE00, Wetterjahre 1995/2008/2009 |
| Stromnachfrage (stündlich) | TYNDP 2024 Demand Profiles (National Trends 2030/2040, Distributed Energy 2050), skaliert auf 560 / 760 / 875 / 925 TWh Nettostromverbrauch ohne Elektrolyse (2030 nach Monitoringbericht 2025, danach mittlerer Pfad NEP 2037/2045), zuzüglich 6–7 % für Netzverluste und Kraftwerkseigenverbrauch (≈ 600 / 810 / 930 / 980 TWh); der CO₂-freie Anteil bezieht sich darauf, wie die amtliche Statistik auf den Bruttostromverbrauch |
| Import/Export | Synthetischer Nachbarmarkt aus TYNDP-Nachfrage und PECD-Wetter der 12 Nachbar-Marktgebiete und dem EU-Strommix (TYNDP 2024 NT+); Leitungskapazität nach den TYNDP-NT+-Ergebnissen, Speicher und Abnahme der Nachbarn auf die TYNDP-Handelsmengen kalibriert (siehe Abschnitt 8 des Hintergrund-Dokuments in `docs/`) |
| Gasturbinen, Elektrolyse, Kaverne | PyPSA technology-data (OCGT, electrolysis, hydrogen storage underground), EUR 2025 |
| Laufwasser | TYNDP 2024 Hydro Inflows (PEMMDB DE00) |
| Brennstoff- und CO₂-Preise | TYNDP 2024 Commodity Prices (IEA WEO 2022 APS), von EUR 2021 auf EUR 2025 mit Faktor 1,18 (Destatis VPI). CO₂-Preis 134 / 154 / 173 / 186 €/t – deutlich über dem Niveau im Herbst 2026 (EU-Emissionshandel ~80–90 €/t) |
| Emissionsfaktoren | TYNDP 2024 CO₂ emission factors |
| Technologiekosten | PyPSA technology-data (überwiegend Danish Energy Agency Technology Data), EUR 2025 |
| Startkapazitäten | Bundesnetzagentur Kraftwerksliste (Stand 26.06.2026); PV-Aufteilung 66 % Dach / 34 % Freifläche (Solarserver, Feb. 2026) |
| PV-Erträge | Ein PECD-Profil; Freiflächen-PV ×1,10 (~975 Volllaststunden), Dach-PV wie PECD (~885 h) – Annahme nach Fraunhofer ISE „Aktuelle Fakten zur PV“ |
| Pumpspeicher | Kraftwerksliste (9,9 GW inkl. ans deutsche Netz angeschlossener Anlagen in AT/LU); Speicherdauer 6 h ist eine Annahme |

**Wetterjahre:** Die Auswertung `ptz/data/processed/weather_check.csv` zeigt: 2008 ist das
mildeste der drei Jahre, 1995 schwieriger (weniger Wind, größtes Defizit über zwei Wochen), 2009 extrem (sehr kalter
Winter, schwächste Windwoche, höchste Spitzen- und Residuallast – kommt etwa alle 10–20 Jahre vor). Daher: normal 2008 (60 %), schwierig 1995 (30 %), extrem 2009 (10 %). Der Simulator in der
Bauphase rechnet immer mit dem Normaljahr.

**Vereinfachungen** (gehören in die Nachbesprechung): Deutschland als ein Knoten ohne
Netzengpässe; Nachbarländer nur als vereinfachter Markt (kein vollständiges Europamodell);
perfekte Voraussicht des Modells über das Jahr; keine Kraftwerkseinsatzplanung mit
An/Aus-Zuständen (Kohle als ein Block: mind. 15 % Leistung, Rampe 40 % pro Stunde); flexible Verbraucher nur über den Einfluss-Token und kleiner als in den offiziellen Studien; Biomasse kann ihre
Jahresenergie frei verschieben; bestehende Gaskraftwerke altern nicht; ein PV-Profil für Dach- und
Freiflächenanlagen; Speicherwasserkraft (0,8 GW) nicht modelliert; Wasserstoff nur für Strom
(Wasserstoff-Import nur über die Einflusskarte mit fester Leistung und festem Preis, kein Bedarf von Industrie oder Verkehr); Heimspeicher nicht modelliert;
Kohle als ein Block (Braun- und Steinkohle zusammen). Mit „ASSUMPTION“ markierte Werte
in `assumptions.yaml` sind eigene Setzungen ohne direkte Quelle.

**Versorgungslücken:** Ein lineares Modell mit Speichern kann eine Lücke beliebig auf Stunden
verteilen. Damit die Zahl der Lücken-Stunden eindeutig ist, wird nicht gedeckter Bedarf in
Stunden mit höherem Verbrauch minimal (bis 1 %) billiger bewertet – die Lücke landet dann in
den Spitzenstunden. Die Kosten rechnen immer mit den vollen 10.000 €/MWh.

### Daten neu erzeugen
Rohdaten (TYNDP/PECD/BNetzA, ca. 1,4 GB) in den Ordner `raw/` legen, dann:
```bash
uv run --frozen python -m ptz.data.build_inputs               # alles (Nachbarmarkt dauert einige Minuten)
uv run --frozen python -m ptz.data.build_inputs --neighbours  # nur die Import/Export-Daten
```
Die verarbeiteten Daten (`ptz/data/processed/`, ca. 1 MB) liegen bereits bei – für das Spiel sind
die Rohdaten nicht nötig.

---

## Netzwerk und Sicherheit am Spieltag
Das Spiel läuft auf dem Spielleitungs-Rechner, die Teams öffnen es im Browser. Solange das Spiel läuft, kann jedes
Gerät im selben Netz diesen Rechner erreichen. Deshalb: ein Netz, in dem nur die Teilnehmenden sind, und nur der Spielport offen.
**Das Netz in Windows nicht auf „Privat“ stellen** – dann gilt alles, was je für private Netze freigegeben wurde (z. B.
Dateifreigabe), für alle im Netz. Das Spiel funktioniert in „öffentlichen“ Netzen.

**1. Netz wählen**

| Netz | Eignung |
|---|---|
| Reiserouter mit Client-Isolation (z. B. OpenWrt „Isolate clients“), Spielleitungs-Rechner per Kabel | am besten: Teams erreichen nur das Spiel, nicht einander |
| Eigener Handy-Hotspot | gut für kleine Gruppen; die Geräte der Teams erreichen einander; Gerätelimit des Handys beachten |
| Heimnetz | für Familie und Freunde |
| Firmen- oder Hochschulnetz | nur mit Zustimmung der IT; oft erreichen sich Geräte dort gar nicht (Gäste-WLAN, eduroam) |

Eigener Hotspot oder Router: ein Passwort nur für das Spiel; danach abschalten und vor dem nächsten Mal das Passwort
ändern.

**2. Starten** – im Netzwerk-Modus
- fragt das Startskript, in welchem Netz die Teams sind, wenn der Rechner in mehreren ist (z. B. Hotspot und
  Firmen-WLAN). Das Spiel lauscht dann nur in diesem Netz und ist aus den anderen nicht erreichbar; der QR-Code zeigt
  diese Adresse.
- warnt es bei „privaten“ Netzen, sehr großen Netzen und VPN-Adaptern und fragt in einem Firmennetz vor dem Start nach.
- **Windows:** fragt es einmal nach Administratorrechten (Windows-Abfrage). Dann öffnet es den Spielport in der
  Firewall nur für dieses Netz und nur für das Python des Spiels und entfernt die Regel wieder, wenn das Spiel endet
  (Strg+C oder Fenster geschlossen). Außerdem entfernt es Firewall-Sperren für das Python des Spiels, die Windows
  anlegt, wenn man seine Firewall-Abfrage abbricht.
- **Linux** mit ufw oder firewalld: dasselbe über `sudo` (fragt einmal nach dem Passwort). Ohne aktive Firewall wird
  nichts geändert.
- **macOS:** Die macOS-Firewall kennt nur Programme, keine Netze. Fragt sie, ob Python eingehende Verbindungen annehmen
  darf: „Erlauben“ (nach dem Spiel lässt sich Python wieder entfernen: Systemeinstellungen → Netzwerk → Firewall →
  Optionen).
- beendet sich der Server nach 8 Stunden automatisch (`-MaxHours` / `--max-hours`, `0` = nie), damit ein vergessener
  Server nicht erreichbar bleibt.

**3. Während des Spiels:** Wenn alle Teams angemeldet sind, auf der Spielleitungs-Seite **Beitritt schließen** klicken –
dann kann niemand mehr beitreten (angemeldete Teams spielen weiter; wieder öffnen geht jederzeit). Fährt man mit der
Maus über einen Teamnamen, erscheint die Adresse seines Geräts; unbekannte Teams mit dem Papierkorb entfernen. Falsche
PINs und Team-Codes werden gebremst (zusammen 10 pro Minute und Gerät).

**4. Nach dem Spiel:** Strg+C im Spielfenster – die Firewall-Regel verschwindet damit. Hotspot ausschalten. Der Ordner
`games/` behält die Spielstände mit den Teamnamen (für die Rangliste nach einem Neustart): nach dem Workshop sichern
oder löschen – auf der Seite „Neues Spiel“ der Spielleitung mit **Beendete Spiele löschen** oder dem Papierkorb neben
einem laufenden Spiel (Testspiele, abgebrochene Spiele). Spielstände ohne Änderung seit 30 Tagen löscht das Spiel beim Start automatisch (andere Frist: Umgebungsvariable `PTZ_KEEP_DAYS`, `0` = nie).

**Einmal empfohlen unter Windows, wenn Unbekannte im Netz sind** (PowerShell als Administrator; darf dauerhaft so
bleiben): die alten Namensabfragen LLMNR und NetBIOS abschalten. Über sie können andere Geräte im Netz den
Passwort-Hash der Windows-Anmeldung abgreifen. Gilt für alle Netzwerkadapter; alte Dateifreigaben, die nur über
ihren Namen gefunden werden, brauchen danach eventuell ihre IP-Adresse.
```powershell
$k = "HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\DNSClient"
if (-not (Test-Path $k)) { New-Item $k -Force | Out-Null }   # -Force bei vorhandenem Schlüssel löscht dessen andere Werte
Set-ItemProperty $k -Name EnableMulticast -Value 0 -Type DWord
Get-CimInstance Win32_NetworkAdapterConfiguration -Filter "IPEnabled=True" | Invoke-CimMethod -MethodName SetTcpipNetbios -Arguments @{ TcpipNetbiosOptions = [uint32]2 }
```
Außerdem: Windows-Updates installiert, das Spiel als normaler Benutzer gestartet (nicht „Als Administrator
ausführen“), andere Programme, die Verbindungen annehmen (Remotedesktop, Dateifreigabe, andere Entwicklungsserver),
beendet.

**Von Hand** (`-NoFirewall` / `--no-firewall`): Das Spiel ändert nichts an der Firewall und zeigt stattdessen die Befehle
für das gewählte Netz an. Windows (PowerShell als Administrator, im Spielordner):
```powershell
.\firewall.ps1 -Port 8000 -Interface "WLAN" -RemoteAddress 192.168.43.0/24   # öffnen (bleibt bis -Off)
.\firewall.ps1 -Off                                                         # nach dem Spiel schließen
```
Linux: `sudo ufw allow in on <Adapter> from <Netz> to <IP> port 8000 proto tcp`, danach `sudo ufw delete allow …`
(firewalld: `firewall-cmd --add-rich-rule=…`; das Spiel zeigt die genauen Befehle). `Remove-NetFirewallRule` nie ohne
`-DisplayName` oder `-Name` ausführen: Ohne sie löscht der Befehl **alle** Firewall-Regeln.

**Teams kommen nicht rein?**
1. Das Fenster zeigt eine Firewall-Warnung oder „not confirmed“ → neu starten und die Windows-Abfrage bestätigen, oder
   den Port von Hand öffnen (oben).
2. Falsches Netz: Der QR-Code zeigt eine Adresse aus einem anderen Netz → mit `-Bind <IP>` / `--bind <IP>` starten.
3. VPN aktiv (z. B. NordVPN, Firmen-VPN) → trennen; manche VPNs verstecken den Rechner im lokalen Netz.
4. Das Netz trennt Geräte voneinander (Gäste-WLAN, eduroam, Firmen-WLAN) → eigener Hotspot oder Router.
5. Firmenlaptop ohne Administratorrechte, oder die IT verwaltet die Firewall (das Fenster sagt es) → IT fragen oder
   einen anderen Rechner nehmen.
6. „Invalid HTTP request received“ im Fenster ist harmlos – ein Browser hat HTTPS probiert. Adresse mit `http://`
   eingeben.
7. „Invalid host header“: Das Spiel antwortet nur unter seiner IP-Adresse (und am Spielleitungs-Rechner unter
   `localhost`) – die Adresse aus dem Fenster oder dem QR-Code nehmen, keinen Rechnernamen.

**Hinweis für die Teams** (z. B. auf einer Folie):
- Nur ein Browser nötig, nichts installieren. Fragt Windows, ob der Rechner in diesem Netz sichtbar sein soll: **Nein**.
- Ausgedachter Teamname – keine echten Namen, nie ein Passwort.
- „Kein Internet“ ist im Spielnetz normal; andere WLANs mit automatischer Verbindung kurz abschalten.
- Das Gerät im Spielnetz nur für das Spiel nutzen und nie eine Sicherheitswarnung wegklicken. Danach das Netz
  „vergessen“.

**Rechenleistung:** Ein Jahr rechnet je Team ca. 10–20 s; mehrere Teams laufen parallel auf allen Prozessorkernen (je
Rechnung bis ~1,2 GB Arbeitsspeicher; das Spiel begrenzt die Zahl paralleler Rechnungen automatisch nach Kernen und
freiem Speicher). Ein Laptop mit 8 Kernen und 16 GB schafft ~10 Teams in wenigen Minuten.

## Sicherheit (Kurzfassung)
- **Installation:** Alle rund 100 Pakete kommen von PyPI und werden mit `uv sync --frozen` exakt in den
  Versionen aus `uv.lock` installiert, jeweils mit SHA-256-Prüfsumme. Es werden nur fertige
  Pakete (Wheels) installiert – erzwungen durch `no-build = true` in `pyproject.toml` –, nichts wird beim Installieren
  kompiliert oder ausgeführt. Fehlte einmal ein fertiges Paket, bricht das Setup mit einer Fehlermeldung ab. Neue
  Versionen werden erst nach einer Woche übernommen (`exclude-newer` in `pyproject.toml`), weil
  manipulierte Veröffentlichungen meist innerhalb weniger Tage entdeckt werden. Alles landet im
  Projektordner (`.venv`) bzw. bei uv im Benutzerordner – keine Administratorrechte nötig. uv
  nutzt ein eigenes Python (nicht das aus dem Microsoft Store oder ein vorhandenes System-Python).
- **Teilnehmende** brauchen nur einen Browser. Die Seiten laden nichts aus dem Internet (alle
  Skripte kommen vom Spielleitungs-Rechner), es wird nichts heruntergeladen oder installiert und
  kein Konto angelegt. Es wird nur ein Sitzungs-Cookie gespeichert (Teamzugehörigkeit und Sprache).
  Teamnamen werden bereinigt und überall als Text angezeigt.
- **Spielleitungs-Rechner:** Der Server stellt nur die Spielseiten bereit (keine Dateifreigabe,
  keine Uploads, keine Befehle). Im Netzwerk-Modus lauscht er nur im gewählten Netz. Unter Windows und Linux öffnet das
  Startskript nur den Spielport, nur für dieses Netz und nur solange das Spiel läuft; unter macOS kann die Firewall nur
  Python als Ganzes freigeben, und mit `-NoFirewall` verwaltet man die Firewall selbst. Alle in diesem Netz erreichen
  das Spiel – deshalb ein eigenes Hotspot-/Router-Netz nutzen und den Beitritt schließen, wenn alle Teams da sind
  (siehe [Netzwerk und Sicherheit](#netzwerk-und-sicherheit-am-spieltag)).
- **Administratorrechte für die Firewall (Windows):** `firewall.ps1` läuft mit Administratorrechten aus dem
  Spielordner. Was Dateien im Benutzerprofil ändern kann, könnte es vorher verändern – wie bei jedem Skript, das man
  als Administrator startet. Wer das nicht will: `-NoFirewall` und eine einmal von Hand angelegte Firewall-Regel.
- Die Verbindung ist unverschlüsselt (HTTP im lokalen Netz); im eigenen WLAN schützt sie nur dessen Passwort
  (WPA2/WPA3) nach außen. Daher keine echten Namen oder Passwörter als Teamnamen verwenden.

## Für Entwickler
```
ptz/config/      Annahmen mit Quellen (assumptions.yaml), Spielparameter (game_default.yaml)
ptz/data/        Datenpipeline (build_inputs.py) und verarbeitete Daten
ptz/engine/      PyPSA-Modell (model.py): Dispatch, Import/Export, Kennzahlen
ptz/game/        Spielregeln, Zufall, Alterung, Punkte (core.py); runner.py (Simulation, Hinweise)
ptz/server/      Web-Oberfläche (NiceGUI): app.py (Seiten), cli.py (Start), runtime.py (Spielstände,
                 parallele Simulation), player/ (Team-Seite, ein Modul je Reiter), host.py (Spielleitung),
                 settings.py (neues Spiel, Vorlagen), facilitator.py (Hinweise für die Spielleitung), projector.py,
                 standings.py, replay.py, rules.py (/regeln), widgets.py, charts.py, theme.py, security.py,
                 netsetup.py (Netzwerk-Modus)
firewall.ps1     Windows-Firewall-Regel für den Spielport (vom Startskript oder von Hand)
ptz/i18n.py      Sprachumschaltung: tr("deutscher Text {0}", wert) übersetzt beim Anzeigen; Englisch in i18n_en.py
                 (Schlüssel = deutscher Originaltext). Neuer Text → in i18n_en.py ergänzen; tests/test_i18n.py
                 meldet fehlende Übersetzungen.
ptz/calibration/ Bots zur Kalibrierung
docs/            PDFs für den Spieltag; Quellen in docs/src/ (siehe unten)
optimizer/       Offline-Werkzeug für die Spielleitung: günstigster Plan, der alle Ziele erreicht (optional, siehe README dort)
tests/           uv run --frozen pytest   (test_pages.py: simulierte Nutzer auf den echten Seiten;
                 test_network.py, test_resolution.py: Netzwerk-Modus, Neuberechnung)
```
Wie die Teile zusammenspielen (Schichten, wie Seiten aktuell bleiben, Faustregeln; auf Englisch):
[ARCHITECTURE.md](ARCHITECTURE.md).
Code-Kommentare, Konsolenausgaben, Setup- und Netzwerk-Skripte sind englisch; die Web-Oberfläche schaltet zwischen Deutsch und Englisch um. Die deutschen Texte in `tr("…")` und in den Beschriftungstabellen sind die Schlüssel der Übersetzung und dürfen nicht übersetzt werden.
Das Python-Paket heißt aus historischen Gründen `ptz` (Arbeitstitel des Projekts).

**Dokumente (PDFs):** Nicht die PDFs in `docs/` bearbeiten, sondern die Quellen in `docs/src/` (Markdown, eine Datei je
Sprache: `kurzanleitung`, `spickzettel`, `hintergrund`; Gestaltung in `style.css`) und neu erzeugen mit
`uv run --frozen python docs/build_docs.py` (optional ein Teil des Namens, z. B. `… build_docs.py spickzettel`). Zahlen
wie Schwellen, Token und Technologiekosten werden aus den Einstellungen des Spiels eingesetzt (Platzhalter `{{ … }}`),
die Dokumente folgen also Änderungen an `game_default.yaml`. Das Regel-PDF ist die gedruckte Regelseite des Spiels
(`/regeln`). Zum Drucken wird Microsoft Edge oder Google Chrome gebraucht (anderer Browser: Umgebungsvariable
`PTZ_BROWSER`).

### Pakete aktualisieren (Sicherheitsupdates)
`uv.lock` legt jede Paketversion fest. Eine spätere Installation bekommt daher genau dieselben Versionen – auch wenn es
inzwischen neuere mit Sicherheitsfixes gibt. Aktualisiert wird nur, wenn das Repository aktualisiert wird:

- **Benachrichtigen lassen:** Im GitHub-Repository *Dependabot alerts* einschalten (Settings → Advanced Security).
  GitHub liest `uv.lock` und schickt eine E-Mail, wenn eine genutzte Version eine bekannte Lücke hat.
- **Aktualisieren** (bei einer Warnung oder z. B. vor einer neuen Workshop-Saison):
  1. In `pyproject.toml` das Datum bei `exclude-newer` auf etwa eine Woche vor heute setzen (Wartezeit gegen frisch
     veröffentlichte, möglicherweise manipulierte Versionen) und Ausnahmen bei `exclude-newer-package`, falls vorhanden,
     entfernen oder anpassen.
  2. `uv lock --upgrade`, danach `uv sync --frozen` und `uv run --frozen pytest` ausführen.
  3. Python: in `.python-version` die neueste 3.13-Version eintragen (`uv python list 3.13` zeigt sie; Python-
     Sicherheitsfixes, z. B. für TLS-Zertifikate, kommen nur so an). Kennt uv sie noch nicht, uv aktualisieren und
     `UvVersion` / `UV_VERSION` in `setup.ps1` und `setup.sh` anheben (auch mit einer Woche Wartezeit).
  4. Eine Stufe probespielen, dann `pyproject.toml`, `uv.lock`, `.python-version` und die Setup-Skripte committen.

  Gibt es eine neue Version nur als Quellcode (kein fertiges Paket), bricht `uv sync` wegen `no-build = true` mit einem
  Fehler ab; dann die bisherige Version behalten (z. B. nur die übrigen Pakete mit `uv lock --upgrade-package <Paket>`
  aktualisieren).

---

## Einordnung: was das Spiel ist und was nicht

Zero45 ist ein **Lernspiel**. Es macht die Zielkonflikte der Energiewende greifbar – Versorgungssicherheit,
Klimaschutz und Kosten, unter Unsicherheit – und soll Gespräche anstoßen. Es ist **keine Prognose und keine
politische Empfehlung**. Bei der Besprechung der Ergebnisse bitte beachten:

- **Kosten** umfassen nur Erzeugung und Speicher. Netze, Steuern, Umlagen, Netzentgelte und Vertriebsmargen fehlen –
  die €/MWh des Spiels sind daher nicht mit Strompreisen vergleichbar, und die Gesamtkosten liegen weit unter
  Gesamtsystem-Studien.
- **Modell:** Deutschland als ein Knoten („Kupferplatte“, keine Netzengpässe), perfekte Voraussicht über das Jahr, ein
  Wetterjahr je Stufe, keine Kraftwerksausfälle. Kraftwerke (außer Kohle) starten sofort und haben keine
  Mindestleistung. Versorgungslücken sind daher eher eine Untergrenze.
- **Vereinfacht:** Nachbarländer als ein synthetischer Markt, Wasserstoff nur für Strom, flexible Verbraucher nur per
  Einflusskarte, keine Kernkraft und kein CCS (siehe „Vereinfachungen“ oben).
- **Daten und Annahmen** spiegeln amtliche Quellen mit Stand 2026 (TYNDP 2024, BNetzA, NEP, PyPSA technology-data) und
  werden altern. Alle Werte mit Quelle stehen in `ptz/config/assumptions.yaml`; eigene Setzungen sind mit
  `ASSUMPTION` markiert.
- **Zufall** (Wetterjahr, Nachfrage, Katastrophen, Proteste) entscheidet in einem einzelnen Spiel viel – wie in
  der Wirklichkeit.

Ausführlicher (Kalibrierung, Vergleich mit offiziellen Szenarien, Fragen und Antworten): Hintergrund-Dokument in `docs/`.

## Haftungsausschluss

Zero45 wird **„wie besehen“ und ohne jede Gewährleistung** bereitgestellt (siehe Abschnitte 11 und 12 der
[GPL](LICENSE)). **Die Nutzung erfolgt auf eigene Gefahr.** Soweit gesetzlich zulässig, haften die Autoren nicht für
Schäden aus der Nutzung, insbesondere nicht für Schäden an Computern oder anderen Geräten, Datenverlust, Netzwerk- oder
Sicherheitsprobleme oder Entscheidungen auf Grundlage der Spielergebnisse. Die Haftung für Vorsatz und grobe
Fahrlässigkeit sowie für Schäden an Leben, Körper und Gesundheit bleibt unberührt.

Insbesondere:
- Das Setup installiert Software (uv, eine Python-Version und rund 100 Pakete von PyPI) in den Spielordner und in Ihr
  Benutzerprofil. Administratorrechte sind nicht nötig. Im Netzwerk-Modus fragt das Startskript einmal danach, um den
  Spielport in der Firewall zu öffnen, und entfernt die Regel, wenn das Spiel endet; mit `-NoFirewall` ändert es nichts.
- Wer die Firewall von Hand öffnet (`-NoFirewall`), schließt sie nach dem Spiel wieder (`.\firewall.ps1 -Off`).
- Während das Spiel läuft, erreichen alle Geräte im selben Netzwerk die Spielseiten, und die Verbindung ist
  unverschlüsselt. Eigenen Router oder Hotspot nutzen und den Server nach dem Spiel beenden.
- Eine Simulation braucht je Prozess bis ~1,2 GB Arbeitsspeicher; auf schwachen Laptops die Zahl der Prozesse
  verringern (`-Workers`).
- Die Ergebnisse des Spiels sind keine Rechts-, Finanz-, Anlage- oder Politikberatung.

## Credits

- **Originalspiel:** „Path to Zero – The Electricity Decarbonization Game“, entworfen von
  [Jesse D. Jenkins](https://mae.princeton.edu/people/faculty/jenkins), entwickelt vom
  [Princeton ZERO Lab](https://zero.lab.princeton.edu/) und der Princeton Research Software Engineering Group,
  <https://github.com/PrincetonZEROLab/Path-to-Zero>, Lizenz GPL-2.0.
  Zero45 übernimmt das Spielkonzept (Stufen, Bau-Token, Einfluss-Token („shaping tokens“), gesellschaftliche
  Gegenreaktion, gemeinsamer Zufall, Wertung nach Zuverlässigkeit, sauberem Strom und Kosten, die Stufen-Übersicht)
  sowie einige Mechaniken und Parameter (Risikostufen der Gegenreaktion, Wirkung der Karten Resilienz und Akzeptanz).
  Neu sind der Code (Python statt Julia), das Strommarktmodell, die deutschen und europäischen Daten, der
  Nachbarmarkt, Wasserstoff, die Web-Oberfläche und die Zweisprachigkeit. Code des Originals wurde nicht kopiert.
- **Daten:** ENTSO-E und ENTSOG (TYNDP 2024, PECD 3.1, CC BY 4.0), Bundesnetzagentur (Kraftwerksliste, Datenlizenz
  Deutschland), PyPSA technology-data, Danish Energy Agency u. a. – Details und Quellenangaben in
  [DATA_SOURCES.md](DATA_SOURCES.md).
- **Software:** [PyPSA](https://pypsa.org), [linopy](https://github.com/PyPSA/linopy), [HiGHS](https://highs.dev),
  [NiceGUI](https://nicegui.io), [Plotly](https://plotly.com/python/), pandas, NumPy, [uv](https://docs.astral.sh/uv/)
  und viele weitere Open-Source-Pakete (vor allem Lizenzen MIT, BSD, Apache, MPL und PSF).
- **Entwicklung:** Manuel Lerschmacher. Code und Dokumente entstanden mit umfangreicher Unterstützung des
  KI-Assistenten Claude (Anthropic); Konzeptentscheidungen, Tests in Workshops und Verantwortung liegen beim Autor.

## Zitieren

Wer Zero45 in Lehre oder Forschung nutzt, zitiert es bitte – GitHub zeigt dafür den Knopf „Cite this repository“
(aus [CITATION.cff](CITATION.cff)). Bitte auch das Originalspiel „Path to Zero“ und die Datenquellen nennen.

## Lizenz

Copyright (C) 2026 Manuel Lerschmacher

Dieses Programm ist freie Software. Sie können es unter den Bedingungen der GNU General Public License, wie von der
Free Software Foundation veröffentlicht, weitergeben und/oder verändern, entweder gemäß Version 2 der Lizenz oder
(nach Ihrer Wahl) jeder späteren Version. Die Veröffentlichung erfolgt in der Hoffnung, dass es nützlich ist, aber
OHNE IRGENDEINE GARANTIE, sogar ohne die implizite Garantie der MARKTREIFE oder der VERWENDBARKEIT FÜR EINEN
BESTIMMTEN ZWECK. Details in der [GNU General Public License](LICENSE) (verbindlich ist der englische Lizenztext).

Kurz: Zero45 darf frei genutzt, kopiert, verändert und weitergegeben werden, auch kommerziell. Wer eine veränderte
Fassung weitergibt, muss sie wieder unter der GPL mit Quellcode weitergeben und Urheber- und Credit-Hinweise erhalten.

Die Daten in `ptz/data/processed/` behalten ihre eigenen Lizenzen (CC BY 4.0 und Datenlizenz Deutschland –
Namensnennung); siehe [DATA_SOURCES.md](DATA_SOURCES.md).
