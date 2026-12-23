# ⚡ Zero45 – Spickzettel für die Spielleitung
<style>body { font-size: 8.3pt; line-height: 1.27; } h1 { font-size: 15pt; } .box { padding: 3pt 8pt; margin: 3pt 0 5pt 0; } h2 { margin: 6pt 0 3pt 0; } .card { padding: 3pt 7pt; margin-bottom: 4pt; } .card h3 { margin-bottom: 1pt; } .cols { column-gap: 10pt; }
.card ul { margin-bottom: 1pt; } @page { margin: 10mm 11mm; }</style>

Seite 1: Vorbereitung und Erklär-Skript (ca. 9 Min.) · Seite 2: Spielverlauf, Auswertung, Fragen, Probleme. Schwarz = erklären, <span class="tip">💡 grün = Tipp dazusagen</span>.

<div class="box" markdown="1">
**Vor dem Start**

1. Spiel starten (`start_spiel.ps1`, Netzwerk-Modus) und **mit einem Handy die `/join`-Adresse testen**.
2. Spiel anlegen mit der Vorlage **„Workshop 90 Min. (1. Runde)“** (Bauphasen {{ preset1 }} Min., höchstens {{ max_teams }} Teams), **Sprache des Spiels** wählen. **Systemcheck** zeigt, wie lange eine Stufe dauert.
3. **„Beamer-Ansicht“** öffnen und auf den Beamer ziehen – die Spielleitungs-Seite (Team-Links, Steuerung) bleibt bei dir.
4. Teams scannen den QR-Code am Beamer (oder öffnen `/join` und geben die PIN ein), **beim Teamnamen stehen lassen**. Andere Sprache: Knopf EN / DE unten links.
5. Zweiter Tab: als Demo-Team „Spielleitung“ beitreten. **Stufe 1 starten** (sonst kein Bauen-Tab), dann im Demo-Team erklären. **Das Erklären läuft in der Bauzeit von Stufe 1 mit** – geplant so.
</div>

## Erklär-Skript

<div class="cols" markdown="1">

<div class="card" markdown="1">
### 1 · Spielziel <em>1 Min.</em>
<span class="where">👉 Übersicht ganz oben</span>

- **{{ n_stages }} Stufen** bis 2045. **Ihr baut, der Computer betreibt:** Stunde für Stunde laufen die günstigsten Anlagen zuerst
- **3 Ziele**, je 0–5 Punkte: ⚡ Versorgung (Stunden ohne Strom) · 🌿 Klimaschutz (Anteil CO₂-frei *und* Mt CO₂ – **der schlechtere zählt**) · 💶 Kosten (€/MWh)
- Höchstens {{ max_points }} Punkte – **um die 40 ist sehr gut**; Gleichstand: weniger CO₂ gewinnt
</div>

<div class="card" markdown="1">
### 2 · Die Stufe <em>½ Min.</em>
<span class="where">👉 Beamer: „Das ist neu“ und die Ziel-Kacheln</span>

- Stufe 1: {{ stages[0].demand }} TWh, Spitzenlast {{ stages[0].peak }} GW, Kohle ≤ {{ stages[0].coal }} GW, CO₂ ≤ {{ stages[0].co2_goal }} Mt

<span class="tip">💡 **Stufe 2 ist der große Sprung** (+{{ jump_pct }} % Verbrauch) – **was ihr baut, bleibt**: früh vorbauen lohnt</span>
</div>

<div class="card" markdown="1">
### 3 · Einflusskarten <em>1½ Min.</em>
<span class="where">👉 Tab „Einfluss“</span>

- **{{ influence_start }} Token**, 1 pro Karte, jede Karte einmal; weitere Token je {{ influence_price }} Bau-Token
- Links Politik: **wirkt sofort** (auch Flexible Verbraucher) · rechts Infrastruktur: **erst ab nächster Stufe** – in der letzten Stufe gesperrt
- **Wasserstoff nur mit Karte**: Demonstrationsprogramm = eigene Elektrolyse, Netz = Import
- <span class="tip">💡 **Elektrolyse läuft nur mit Überschuss** aus eigenen neuen Wind- und Solaranlagen – ohne viel Wind und Sonne steht sie still</span>
- **Flexible Verbraucher** und **Netzausbau Europa** sichern die Versorgung oft günstiger als neue Kraftwerke; **Klimaresilienz** halbiert Katastrophen

<span class="tip">💡 Wasserstoff für 2040 → Karte **spätestens in Stufe 2**</span><br>
<span class="tip">💡 Viel Wind an Land / Freiflächen-PV geplant → **Akzeptanz früh** (halbes Protestrisiko)</span>
</div>

<div class="card" markdown="1">
### 4 · Bauen <em>3½ Min.</em>
<span class="where">👉 Tab „Bauen“: Kacheln links, Ampeln rechts</span>

- **{{ stages[0].tokens }} Token** à {{ token_bn }} Mrd. €; Kachel zeigt GW pro Token, ⓘ Details; **übrige verfallen**; Kredit bis +{{ borrow }} (+{{ borrow_pct }} % Kosten)
- Investitionen zahlt ihr **in allen späteren Stufen** ab – deshalb steigen die Kostengrenzen
- Alte Kraftwerke behalten oder stilllegen – **stilllegen ist endgültig**
- Protest: neue Technik eine Stufe gesperrt (letzte Stufe: {{ backlash_cut }} % des Plans werden nicht gebaut); altes Kraftwerk in der nächsten Stufe stillgelegt
- Ampeln = gesicherte Leistung gegen Spitzenlast: **grün ab +10 %** mit Speicher & Flex, **ab +30 %** mit Leitungen. **Start: beide rot** ({{ firm_start }} gegen {{ peak_start }} GW)
- Aus den Folien – vier Antworten: **Speicher, gesicherte Leistung** (Bauen) · **Netze, Flexibilität** (Einflusskarten)

<span class="tip">💡 **Breit bauen** – streut das Protestrisiko</span><br>
<span class="tip">💡 **Gasturbinen**: {{ gas_per_token }} GW pro Token, laufen nur in knappen Stunden → schnellster Weg zu grünen Ampeln, später auf Wasserstoff umrüstbar</span><br>
<span class="tip">💡 **Batterien für Stunden, nicht für Wochen.** Für die Dunkelflaute: Gas oder Wasserstoff = 3 Bausteine (Elektrolyse, Kaverne, umgerüstete Turbinen); das Spiel zeigt, wie viele Tage er reicht</span><br>
<span class="tip">💡 **Kohle** läuft immer mit ≥ 15 % – kostet CO₂, auch wenn ihr sie kaum braucht</span><br>
<span class="tip">💡 **Alte Windräder** gehen vom Netz (an Land 2045 nur noch {{ onwind_left }} %) – ersetzen!</span>
</div>

<div class="card" markdown="1">
### 5 · Simulator <em>1 Min.</em>
<span class="where">👉 Tab „Simulator“, einmal rechnen lassen</span>

- **{{ preset_sims }} Testläufe pro Stufe**, normales Wetter, ohne Zufall
- Punkte, **Abstand zur Punktgrenze**, 💡-Tipp – wie die echte Auswertung
- Knöpfe unterm Diagramm: **wichtige Wochen**; Klick auf „Warum?“-Zeile = passende Woche
- **„Eure Testläufe“**: bester mit ★, **„Wiederherstellen“** holt seinen Plan zurück (kostet keinen Test)

<span class="tip">💡 **Früh testen** (etwa zur Halbzeit), nicht erst am Ende</span>
</div>

<div class="card" markdown="1">
### 6 · Zufall <em>1 Min.</em>
<span class="where">👉 nur erzählen</span>

- Gleich für alle: Wetter (normal {{ weather.normal }} / schwierig {{ weather.hard }} / extrem {{ weather.extreme }} %), Verbrauch ±{{ demand_sd }} %, Katastrophe ({{ disaster_first }} → {{ disaster_last }} %)
- Proteste: für jedes Team einzeln, je nachdem, was es baut

<span class="tip">💡 **Puffer einplanen**: Ampeln grün halten, knapp grün im Simulator reicht oft nicht</span><br>
<span class="tip">💡 **Importe sind kein sicheres Polster**: in einer europaweiten Flaute fehlen sie, CO₂-frei zählen sie nicht</span>
</div>


</div>

<div class="pagebreak"></div>

<div class="card" markdown="1">
### 7 · Abgeben und Team <em>½ Min.</em>
<span class="where">👉 Knopf „Fertig melden“, Timer oben</span>

- „Fertig melden“ – änderbar bis zum Schluss; Hinweis 2 Min. vorher; ohne Meldung zählt der aktuelle Stand
- **Mehrere Geräte pro Team**: Geräte-Symbol oben → QR-Code oder Team-Code

<span class="tip">💡 **Aufgaben verteilen**: eine Person baut, eine testet, eine hat Karten und Zeit im Blick</span><br>
<span class="tip">💡 Nach jeder Stufe den **💡-Tipp** im Tab „Ergebnisse“ lesen</span><br>
<span class="tip">💡 Regeln jederzeit im Tab „Regeln“ (auch am Handy: `/regeln`)</span>
</div>

<div class="box" markdown="1">
**Los geht's**

1. Teams tragen ihren Namen ein → „Beitreten“ → direkt in Stufe 1. Sind alle da: **„Beitritt schließen“**.
2. Restzeit prüfen, bei Bedarf „−5 / −2 / +2 / +5 Min.“; Simulationen per −/+ (je Team oder für alle).
3. **Demo-Team in der Teamliste entfernen, bevor Stufe 1 ausgewertet wird** – sonst steht es in der Rangliste.
</div>

<div class="cols" markdown="1">

## Während des Spiels

- **Neue Stufe:** Der Beamer zeigt „Das ist neu“ und die Ziele. Warnzeile vorlesen:
{% for s in stages %}    - **Stufe {{ s.no }}:** {{ s.note }}
{% endfor %}
- **Kasten „Moderation“** (nur auf der Spielleitungs-Seite): Ansagen, typische Fehler und **„Jetzt im Blick“** – wer noch nicht simuliert hat, viele Token übrig hat, zu wenig gesicherte Leistung hat.
- **Ergebnisse (2–3 Min. je Stufe):** Pop-up mit den Ereignissen (Wetter, Verbrauch, Katastrophe, Proteste) vorlesen, Rangliste zeigen, **einen** Tipp herausgreifen. Optional „Woche abspielen“: die Katastrophenwoche im Zeitraffer.
- **Am Ende:** „Spiel beenden & Siegerehrung“ → Treppchen und **Auswertung** (Wege der Teams, Wind & Sonne, wofür Token und Geld ausgegeben wurden, wichtige Entscheidungen, Fragen fürs Gespräch) – auf dem Beamer **und auf jedem Team-Gerät** (Tab „Endstand“). Dort: **drucken / als PDF speichern** und **alle Ergebnisse als Excel**.

## Auswertung (ca. 9 Min.)

- 3 Teams je 90 Sekunden: **Strategie in einem Satz – was hat überrascht – was würdet ihr anders machen?**
- Für alle: Welches Ziel war am schwersten?
- **Was war im Spiel leichter als in der Wirklichkeit?** Erst sammeln, dann ergänzen, was fehlt: Netze, Genehmigungen & Akzeptanz, Wärme & Verkehr, perfekte Voraussicht, Politik. Einordnen: Lernspiel, keine Prognose.
- Zweite Runde: neues Spiel mit der Vorlage **„2. Runde / erfahrene Gruppen“** ({{ preset2 }} Min.). Herausforderung: 2045 höchstens {{ stages[-1].co2_goal }} Mt ohne Lücken.

## Typische Fragen

- **„Im Simulator war alles gut – trotzdem Lücken?“** Anderes Wetter oder Katastrophe; der Simulator rechnet nur ein normales Jahr.
- **„Wo sind meine übrigen Token?“** Bau-Token verfallen, Einfluss-Token bleiben.
- **„Warum zählt die Wasserstoff-Turbine kaum bei der Ampel?“** Nur so weit, wie der Wasserstoff 2 Wochen reicht.
- **„Wir haben weniger gebaut – warum sind die Kosten gestiegen?“** Frühere Investitionen zahlt ihr weiter ab, dazu steigt der CO₂-Preis.
- **„Wir sind fast 100 % CO₂-frei – warum so wenig Punkte?“** Der schlechtere Wert zählt: Exporte helfen beim Anteil, nicht bei den Tonnen.

</div>

<div class="box warn" markdown="1">
**Wenn etwas schiefgeht**

- **Seite hängt:** neu laden (F5) – das Team ist im Browser gespeichert. **Browser nicht wechseln**, kein privates Fenster.
- **Handy kaputt oder leer:** Geräte-Symbol in der Teamliste der Spielleitung → Link oder Team-Code für ein anderes Gerät (geht auch bei geschlossenem Beitritt).
- **Link oder Code in falschen Händen:** im selben Fenster „Neuen Link und Code erzeugen“ – alle Geräte des Teams werden abgemeldet, der Plan bleibt.
- **Geräte erreichen das Spiel nicht:** meist trennt das WLAN die Geräte oder die Firewall blockiert → README „Netzwerk und Sicherheit am Spieltag“; Notlösung Handy-Hotspot.
- **Spiel abgestürzt:** neu starten → „Laufende Spiele fortsetzen“, Teams laden neu. Lief gerade eine Auswertung: Stufe neu berechnen bzw. alle melden noch einmal „Fertig“.
- **Auswertung schlägt für ein Team fehl:** „Fehlgeschlagene Teams neu berechnen“ (gleiche Ereignisse wie für alle).
</div>

<p class="footer">Stand {{ date }} · Zahlen aus den Standard-Einstellungen des Spiels · Spielidee nach „Path to Zero“ (Jesse D. Jenkins, Princeton ZERO Lab) · Freie Software (GPL-2.0-or-later)</p>
