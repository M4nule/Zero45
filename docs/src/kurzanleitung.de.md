# ⚡ Zero45 – Kurzanleitung
<style>body { font-size: 8.7pt; line-height: 1.3; } h2 { font-size: 11pt; margin: 6pt 0 3pt 0; }
table { font-size: 8.3pt; } th, td { padding: 1.5pt 4pt; } @page { margin: 10mm 11mm; }</style>

Ihr plant als Team den Strom für Deutschland bis 2045 – in {{ n_stages }} Stufen. Jede Stufe: bis zu 5 Punkte für jedes der drei Ziele, insgesamt höchstens {{ max_points }}. **Um die 40 Punkte sind ein sehr gutes Ergebnis.**

<div class="cols" markdown="1">

## 1 · Ablauf einer Stufe

1. **Bauen:** Bau-Token (je {{ token_bn }} Mrd. €) auf neue Anlagen verteilen; alte Kraftwerke behalten oder stilllegen (endgültig).
2. **Einfluss:** Einfluss-Token für Maßnahmen einsetzen (jede einmal im Spiel).
3. **Testen:** Simulator (einige Testläufe pro Stufe, normales Wetter, ohne Zufall) – zeigt den Unterschied zum letzten Test; den Plan eines früheren Tests könnt ihr wiederherstellen.
4. **Fertig melden** – änderbar, bis die Spielleitung schließt. Bei 2 Minuten Restzeit kommt ein Hinweis.
5. **Jahr simulieren:** gleicher Zufall für alle (Wetter, Verbrauch, Katastrophe) → Punkte und 💡 Tipp für die nächste Stufe.

## 2 · Die drei Ziele

- ⚡ **Versorgung:** Stunden, in denen Strom fehlt.
- 🌿 **Klimaschutz:** Anteil CO₂-freier Strom *und* CO₂-Ausstoß in Deutschland – **es zählt der schlechtere Wert**. Exporte zählen beim Anteil mit, Importe nicht.
- 💶 **Bezahlbarkeit:** Erzeugungs- und Speicherkosten je MWh (ohne Netze, Steuern).

## 3 · Was es gibt

- **Wind & Sonne:** billig, aber wetterabhängig. Alte Anlagen gehen nach und nach vom Netz.
- **Batterien, Biomasse-Flex:** für Stunden, nicht für Wochen.
- **Neue Gasturbinen:** gesicherte Leistung; mit Wasserstoff-Karte auf H₂ umrüstbar (dann CO₂-frei).
- **Wasserstoff:** eigene Elektrolyse + Kaverne (Demonstrationsprogramm) oder Import (Wasserstoff-Netz).
- **Kredit:** bis {{ borrow }} Extra-Token pro Stufe, +{{ borrow_pct }} % Kosten – nur für genutzte.
- **Protest:** jeder Token kann Protest auslösen → Technik eine Stufe gesperrt; in der letzten Stufe wird stattdessen {{ backlash_cut }} % des Plans nicht gebaut. Breit bauen!

## 4 · Einfluss-Karten ({{ influence_start }} Token zu Beginn, weitere je {{ influence_price }} Bau-Token)

{% for group, items in cards %}
**{{ group }}**

{% for name, desc in items %}- **{{ name }}:** {{ desc }}
{% endfor %}
{% endfor %}

## 5 · Die Stufen

| | {% for s in stages %}{{ s.short }} | {% endfor %}
|---|{% for s in stages %}---:|{% endfor %}
| Verbrauch | {% for s in stages %}{{ s.demand }} TWh | {% endfor %}
| Spitzenlast | {% for s in stages %}{{ s.peak }} GW | {% endfor %}
| Kohle max. | {% for s in stages %}{{ s.coal }} GW | {% endfor %}
| Bau-Token | {% for s in stages %}{{ s.tokens }} | {% endfor %}

## 6 · Punkteschwellen

| Punkte | 5 | 4 | 3 | 2 | 1 |
|---|---:|---:|---:|---:|---:|
| Lücken-Stunden ≤ | {{ lole | join(" | ") }} |
{% for s in stages %}| CO₂-frei ≥ % ({{ s.short }}) | {{ s.clean | join(" | ") }} |
{% endfor %}{% for s in stages %}| CO₂ ≤ Mt ({{ s.short }}) | {{ s.co2 | join(" | ") }} |
{% endfor %}{% for s in stages %}| Kosten ≤ €/MWh ({{ s.short }}) | {{ s.cost | join(" | ") }} |
{% endfor %}

<div class="box note" markdown="1">
**Gesicherte Leistung** (rechts im Bauen-Tab): steuerbare Kraftwerke im Vergleich zur Spitzenlast. Zwei Ampeln: **+ Speicher & Flex** (grün ab +10 %) und **+ Leitungen** (grün ab +30 %). Wasserstoff-Turbinen zählen nur, soweit der Wasserstoff 2 Wochen reicht.
</div>

## 7 · Tipps

1. Wind und Sonne zuerst: je mehr sie decken, desto weniger CO₂ und Kosten.
2. Erst testen, dann fertig melden – der Simulator kennt keinen Zufall, plant Reserve ein.
3. Übrige Bau-Token verfallen. Früh bauen wirkt in allen späteren Stufen.
4. Stufe 2 ist der große Sprung: viel mehr Verbrauch, kaum noch Kohle.
5. Wasserstoff ist teuer und für die letzten Prozent: Elektrolyse braucht Überschuss; Infrastruktur-Karten wirken erst eine Stufe später.
6. Das CO₂-Ziel sinkt jede Stufe. Alte Gaskraftwerke laufen vor den H₂-Turbinen, weil sie billiger sind: nach und nach stilllegen. Importe zählen nicht als CO₂-frei.
7. Unter dem Diagramm springen Knöpfe zu den wichtigen Wochen; ein Klick auf eine „Warum?“-Zeile zeigt die passende Woche. „Kosten nach Bereichen“ zeigt, was euren Strom teuer macht.
8. Mehrere Geräte pro Team: Geräte-Symbol oben → QR-Code oder Team-Code für das zweite Gerät.

</div>
