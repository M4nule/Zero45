# Zero45 – Hintergrund für die Spielleitung

Modell, Daten, Designentscheidungen und Antworten auf typische Fragen · Stand {{ date }}

<p class="small">Spielidee nach „Path to Zero“ von Jesse D. Jenkins und dem Princeton ZERO Lab · Zero45 ist eine unabhängige Adaption · Freie Software (GPL-2.0-or-later) · Lernspiel, keine Prognose</p>

<div class="box note" markdown="1">
**In einem Satz:** Teams bauen in {{ n_stages }} Stufen ({% for s in stages %}{{ s.year }}{% if not loop.last %}, {% endif %}{% endfor %}) ein deutsches Stromsystem; jede Stufe wird mit einem echten Strommarktmodell (PyPSA, Solver HiGHS) für alle 8.760 Stunden eines Jahres durchgerechnet und nach Versorgungssicherheit, Klimaschutz (CO₂-freier Anteil und CO₂-Ausstoß) und Kosten bewertet. **Leitprinzip:** Die Zahlen kommen aus offiziellen Quellen (TYNDP 2024, BNetzA, NEP, PyPSA technology-data); wo das Spiel vereinfacht, ist das dokumentiert. Alle Spielzahlen in diesem Dokument stammen aus den Standard-Einstellungen des Spiels.
</div>

<div class="cols" markdown="1">

1. Spielablauf und Punkte
2. Token, Einfluss, Zufall
3. Das Modell
4. Technologien und Bestand
5. Ausland, Flexibilität, Wasserstoff
6. Kosten und CO₂
7. Datengrundlage
8. Kalibrierung und Abgleich mit Studien
9. Vereinfachungen und Grenzen
10. Fragen und Antworten
11. Technik, Ablauf am Spieltag und Sicherheit

</div>

## 1. Spielablauf und Punkte

Jede Stufe: **Bauen** (Bau-Token verteilen, alte Kraftwerke behalten/stilllegen, Einfluss-Token setzen) → **Testen** im Simulator ({{ sims }}× pro Stufe, Normaljahr, ohne Zufall; ab dem zweiten Test mit Vergleich zum vorigen) → **Fertig melden** (änderbar, bis die Spielleitung schließt; Hinweis bei 2 Minuten Restzeit) → **Jahr simulieren** mit gemeinsamem Zufall für alle Teams → **Punkte** mit 💡 Tipp (was am meisten Punkte gekostet hat, was sich in der nächsten Stufe ändert). Danach Lerneffekte und Proteste je Team (in der letzten Stufe stoppt ein Protest {{ backlash_cut }} % des Geplanten).

Für den Raum gibt es eine eigene **Beamer-Ansicht**: zu Beginn jeder Stufe groß, was neu ist und welche Ziele gelten; nach der Berechnung ein Pop-up mit den Zufallsereignissen, Rangliste und Diagramme; optional die Katastrophenwoche im Zeitraffer; am Ende Siegertreppchen und eine **Auswertung** (Wege der Teams über die Stufen inkl. Anteil von Wind und Sonne, wofür Bau-Token und Geld ausgegeben wurden, wichtige Entscheidungen, Fragen fürs Gespräch). Nach „Spiel beenden & Siegerehrung“ zeigt auch jedes Team-Gerät diese Auswertung (Tab „Endstand“) – mit **Drucken / als PDF speichern** und **allen Ergebnissen als Excel**. Die Spielleitungs-Seite zeigt zusätzlich einen Kasten **„Moderation“** mit Ansagen, typischen Fehlern und Live-Hinweisen.

| Ziel | Maß | Begründung |
|---|---|---|
| Versorgungs­sicherheit | Stunden mit Versorgungslücke (> 100 MW fehlen) | Deutscher Zuverlässigkeitsstandard: 2,77 h/Jahr (BNetzA). |
| Klimaschutz | Der schlechtere von zwei Werten: (1) Anteil CO₂-frei = (Verbrauch + Export − Import − fossile Erzeugung) ÷ Verbrauch, max. 100 %; (2) CO₂-Ausstoß in Deutschland in Mt/Jahr | (1) Amtliche EEG-Logik: exportierter Ökostrom zählt, Importe nicht – 2030 gesetzliches Ziel 80 %. (2) Netto-Null-Logik des Klimaschutzgesetzes: Tonnen, territorial, Exporte gleichen nichts aus. Zusammen schließen sie beide Schlupflöcher (Export-Gutschrift, Import-Verlagerung). 5 Punkte = politisches Ziel erreicht. |
| Bezahlbarkeit | Systemkosten je MWh Verbrauch (ohne Netze, Steuern, Umlagen) | Mit Bots kalibriert; gute Teams können den offiziellen Pfad (66–78 €/MWh) schlagen. |

<div class="thr" markdown="1">

| Schwellen für 5 / 4 / 3 / 2 / 1 P. | Lücke höchstens (h) | CO₂-frei mind. (%) | CO₂ höchstens (Mt) | Kosten höchstens (€/MWh) |
|---|---|---|---|---|
{% for s in stages %}| Stufe {{ s.no }} ({{ s.year }}) | {% if loop.first %}{{ lole | join(" / ") }}{% else %}gleich{% endif %} | {{ s.clean | join(" / ") }} | {{ s.co2 | join(" / ") }} | {{ s.cost | join(" / ") }} |
{% endfor %}

</div>

<p class="small"><b>Anker der CO₂-Schwellen (5 Punkte):</b> 2030 Klimaschutzgesetz Anlage 2a – Energiewirtschaft 108 Mt (inkl. Fernwärme, Raffinerien; Strom grob 70 Mt, eigene Schätzung); 2035 G7-Zusage Elmau 2022 „fully or predominantly decarbonized power sector“ (nicht beziffert – im Spiel so gesetzt, dass es mit den Spielmitteln erreichbar ist); 2040 Kohleausstieg 2038 und Ende neuer Zertifikate im EU-Emissionshandel um 2039/40 (Reform läuft); 2045 Netto-Treibhausgasneutralität (Abfallverbrennung allein ~5 Mt). Die Anteil-Schwellen nach 2030 steigen bis {{ stages[-1].clean_goal }} % im Jahr 2045: Gesetzliches Ziel ist dann Klimaneutralität (Tonnen), das EEG nennt langfristig eine vollständig erneuerbare Stromversorgung. Der Anteil belohnt eigenen Ökostrom gegenüber Stromimporten und verhindert, dass ein Team sein CO₂ per Import „auslagert“. Bewusst nicht 100 %: Sonst entschiede ein knapper Exportüberschuss über die Punkte. Die unteren Stufen sind bewusst breit (auch der halbe Weg bringt Punkte), und die Kostenschwellen sind so gesetzt, dass auch einfache Strategien Punkte bekommen – sonst unterscheiden sich die Teams ab 2040 kaum noch und es frustriert.</p>

Max. 15 Punkte pro Stufe, {{ max_points }} im Spiel. Gleichstand: weniger CO₂ gewinnt. Letzte Stufe: Ein Protest stoppt {{ backlash_cut }} % dessen, was in dieser Stufe von der Technologie geplant war (sonst würde am Ende bedenkenlos alles gebaut). Das kostet keine Punkte direkt, fehlt aber im Ergebnis.

## 2. Token, Einfluss, Zufall

| Element | Wert | Begründung |
|---|---|---|
| Bau-Token | 1 Token = {{ token_bn }} Mrd. €; {{ tokens }} je Stufe; ungenutzte verfallen | Vorne mehr wie der reale Bedarf: EEG-Ausbaupfad Wind+PV ≈ 204 / 157 / 120 / 74 Mrd. € (eigene Schätzung aus EEG-Ausbauzielen und Technologiekosten). Frühe Anlagen wirken in allen Stufen – Front-Loading gab in Bot-Tests ~6 Punkte mehr als dieselben Token spät. |
| Kredit-Token | bis {{ borrow }} je Stufe, +{{ borrow_pct }} % Kosten (nur für genutzte) | Finanzierungsaufschlag für „mehr jetzt“. Nicht genutzte Kredit-Token kosten nichts. |
| Einfluss-Token | {{ influence_start }} zu Beginn; weitere für je {{ influence_price }} Bau-Token (zählt als Programmkosten, Annuität über 20 J.); jede Maßnahme einmal | Wie im Originalspiel (1 Budget-Token = 2 Bau-Token). |

| Maßnahme | Wirkung | ab |
|---|---|---|
| Klimaresilienz | Wirkung von Katastrophen halbiert | dieser Stufe |
| Beschleunigte Innovation | doppelte Lernrate eigener Bauprojekte | dieser Stufe |
| Akzeptanz & Teilhabe | Protestrisiko halbiert | dieser Stufe |
| Demonstrationsprogramm Wasserstoff | eigener grüner Wasserstoff: schaltet Elektrolyse, H₂-Speicher und H₂-Umrüstung frei (Elektrolyse nur mit dieser Karte) | nächster Stufe |
| Wasserstoff-Netz & Import | Pipeline-Wasserstoff für umgerüstete Gasturbinen: {% for h in h2_import %}{{ h.year }}: {{ h.gw }} GW zu {{ h.price }} €/MWh H₂{% if not loop.last %}, {% endif %}{% endfor %} (≈ {% for h in h2_import %}{{ h.el }}{% if not loop.last %} / {% endif %}{% endfor %} GW Strom); schaltet H₂-Speicher und Umrüstung frei, keine Elektrolyse | nächster Stufe |
| Netzausbau Europa | +10 GW Leitungen ins Ausland | nächster Stufe |
| Flexible Verbraucher | Lastverschiebung {{ flex_shift }} GW (innerhalb eines Tages) + Lastverzicht {{ flex_shed }} GW ({{ flex_price }} €/MWh, max. {{ flex_hours }} Volllaststunden); Politik (Tarife, Regeln) statt Bauprojekt | dieser Stufe |

Infrastruktur-Karten (Wasserstoff, Netzausbau) brauchen Bauzeit und sind deshalb in der letzten Stufe gesperrt – ebenso „Beschleunigte Innovation“, die nur spätere Baukosten senkt. Auf der Einfluss-Seite stehen die Karten in zwei Spalten: *Politik & Gesellschaft · wirkt ab dieser Stufe* und *Infrastruktur · wirkt ab der nächsten Stufe*.

**Zufall (gemeinsam für alle Teams einer Stufe).** Wetterjahr: normal 2008 ({{ weather.normal }} %), schwierig 1995 ({{ weather.hard }} %, weniger Wind, größtes 2-Wochen-Defizit), extremer Winter 2009 ({{ weather.extreme }} %, höchste Spitzen- und Residuallast; etwa alle 10–20 Jahre). Der Simulator rechnet immer 2008. Nachfrage: ±{{ demand_sd }} % Standardabweichung (begrenzt auf ±10 %). Katastrophen: Wahrscheinlichkeit {{ disaster }} % je Stufe; Sturm/Hochwasser {{ disaster_types.storm }} % (jede Technologie einzeln mit {{ storm_hit }} % getroffen → 4 Wochen halbe Leistung), kalte Dunkelflaute {{ disaster_types.dunkelflaute }} % (2 Wochen Nov–Feb: Wind 30 %, PV 50 %, Verbrauch +5 %), Hitze & Dürre {{ disaster_types.heat }} % (4 Wochen Jun–Sep: Gas/Kohle/Biomasse/Öl 80 %, Laufwasser 60 %, Verbrauch +3 %). Pumpspeicher, Abfall und Import sind nicht betroffen.

**Team-spezifisch.** Protest: neue Technologien je Token kein/niedrig/mittel/hoch = {{ backlash_new }} %; behaltene alte Kraftwerke einmal je Stufe {{ backlash_old }} %. Neue Technologie: Gebautes läuft weiter, eine Stufe Bausperre. Altes Kraftwerk: in der nächsten Stufe komplett und endgültig stillgelegt. Risiken: Wind an Land, Freiflächen-PV, neue Gasturbinen mittel; Kohle hoch; Dach-PV, Batterien, Laufwasser kein. Lerneffekte: je gebautem Token im Mittel −{{ learning }} % Kosten (zufällig, Streuung ±{{ learning_sd }} %), mit Innovation doppelt – zusätzlich zum Kostentrend der Datenbasis.

## 3. Das Modell

- **Typ:** Lineares Optimierungsmodell (PyPSA, Solver HiGHS) für Deutschland als ein Netzknoten, 8.760 Stunden, perfekte Voraussicht über das Jahr, Speicher zyklisch (Jahresende = Jahresanfang). Die Teams legen die Kapazitäten fest; das Modell bestimmt nur den kostenminimalen Einsatz Stunde für Stunde.
- **Zielfunktion:** minimale Betriebskosten (Brennstoff, CO₂, variable Kosten, Import − Export) plus nicht gedeckter Strom zu 10.000 €/MWh (Value of Lost Load).
- **Versorgungslücken:** Das Modell minimiert die fehlende Energie. Ein Tiebreak (Lücke in Hochlaststunden 1 % „billiger“) legt verbleibende Lücken in die Spitzenstunden, damit die Stundenzahl eindeutig ist. Eine Stunde zählt ab 100 MW Fehlmenge. Wegen perfekter Voraussicht und ohne Kraftwerksausfälle ist die Zahl eher eine Untergrenze.
- **Nachfrage:** Netto-Verbrauch ohne Elektrolyse 560/760/875/925 TWh, zuzüglich Netzverluste und Kraftwerkseigenverbrauch (+7/6,5/6/6 %) → {% for s in stages %}{{ s.demand }}{% if not loop.last %} / {% endif %}{% endfor %} TWh; Spitzenlast im Normaljahr {% for s in stages %}{{ s.peak }}{% if not loop.last %} / {% endif %}{% endfor %} GW (im Extremwinter 2009 rund +20 %).
- **Rechenzeit:** 10–20 s je Team und Jahr; bis ~1,2 GB Arbeitsspeicher je Rechnung; parallel nach Kernen und freiem Speicher. Der **Systemcheck** auf der Spielleitungs-Seite misst die Zeit auf dem eigenen Rechner.

## 4. Technologien und Bestand

**Neu baubar** (Kosten {{ stages[0].year }}, sinken bis 2045)

| Technologie | Invest | pro Token | Auslastung | Annahmen |
|---|---:|---:|---:|---|
| {{ techs.onwind.name }} | {{ techs.onwind.invest }} €/kW | ~{{ techs.onwind.per_token }} GW | {{ techs.onwind.cf }} % | 30 J.; PECD-Profil der Stufe |
| {{ techs.offwind.name }} | {{ techs.offwind.invest }} €/kW | ~{{ techs.offwind.per_token }} GW | {{ techs.offwind.cf }} % | inkl. ~30 % Netzanbindung; ×0,85 für Abschattung in Windparkclustern (IWES) |
| {{ techs.solar_utility.name }} | {{ techs.solar_utility.invest }} €/kW | ~{{ techs.solar_utility.per_token }} GW | {{ techs.solar_utility.cf }} % | PECD-Profil ×1,10 (Ausrichtung, Fraunhofer ISE), 40 J. |
| {{ techs.solar_rooftop.name }} | {{ techs.solar_rooftop.invest }} €/kW | ~{{ techs.solar_rooftop.per_token }} GW | {{ techs.solar_rooftop.cf }} % | kein Protestrisiko |
| {{ techs.battery.name }} | {{ techs.battery.invest }} €/kW | ~{{ techs.battery.per_token }} GW | – | Energieinhalt 4 h bei voller Leistung, 92 % Wirkungsgrad (Laden+Entladen), 20 J. |
| {{ techs.h2_package.name }} | {{ techs.h2_package.invest }} €/kW | ~{{ techs.h2_package.per_token }} GW | nach Wind & Sonne | 62–68 % Wirkungsgrad, 25 J. |
| {{ techs.h2_storage.name }} | {{ techs.h2_storage.invest }} €/kWh | ~{{ techs.h2_storage.per_token }} TWh H₂ | – | 100 J.; Ein-/Ausspeicherleistung nicht begrenzt |
| {{ techs.gas_new.name }} | {{ techs.gas_new.invest }} €/kW | ~{{ techs.gas_new.per_token }} GW | steuerbar | OCGT 41 %; Umrüstung auf H₂ +120 €/kW |
| {{ techs.biomass_flex.name }} | {{ techs.biomass_flex.invest }} €/kW | ~{{ techs.biomass_flex.per_token }} GW | steuerbar | mehr Leistung bei gleicher Energie ({{ biomass_twh }} TWh), max. 3× weiterbetriebene Biomasse |

**Bestand** (Kraftwerksliste BNetzA, 26.06.2026). Behalten oder stilllegen (endgültig): Kohle {{ start.coal }} GW (gesetzliche Obergrenze {% for s in stages %}{{ s.coal }}{% if not loop.last %} / {% endif %}{% endfor %} GW; Flottenblock: mind. 15 % Leistung, Rampe 40 %/h), Gas {{ start.gas }} GW (Wirkungsgrad 50 %), Biomasse {{ start.biomass }} GW ({{ biomass_twh }} TWh/Jahr). Laufwasser {{ start.ror }} GW läuft fest mit. Alte Wind- und PV-Anlagen altern weg: Wind an Land {{ start.onwind_old }} GW (2045 noch {{ onwind_left }} %; schwächeres Profil, Ø ~20 %), Offshore {{ start.offwind_old }} GW (Ø ~34 %), PV {{ pv_start }} GW (2045 noch ~65 %). Feste Anlagen mit Fahrplan: Pumpspeicher 9,9 GW (6 h, 77 % Rundweg), alte Großbatterien 3,7 GW (1 h, bis 2045 weg), Abfall 1,9 GW (läuft immer, halb erneuerbar), Öl & Sonstige 4,8 GW (ab 2040 weg), Reserve {{ stages[0].reserve }} → {{ stages[-1].reserve }} GW (500 €/MWh, nur im Notfall), Kuppelleitungen 25/28/32/35 GW.

## 5. Ausland, Flexibilität, Wasserstoff

**Nachbarmarkt (Import/Export).** Die 12 Nachbar-Marktgebiete (AT, BE, CH, CZ, DK-O/W, FR, LU, NL, NO-Süd, PL, SE4) sind ein synthetischer Markt: TYNDP-Verbrauch, eigenes PECD-Wetter (gleiches Wetterjahr → Dunkelflauten korreliert), Wind/PV-Anteile nach EU-Mix TYNDP NT+, Atom/Wasser/Bio als konstanter Block. Daraus stündlicher „fossiler Bedarf“ F(t). *Import:* verfügbar ist die freie Kraftwerksleistung der Nachbarn (1,05 × max F − F(t)); Preis und CO₂ steigen mit der Knappheit: Überschuss 10 €/MWh CO₂-frei → GuD-Kosten → Gasturbine → 300 €/MWh; +12 €/MWh Gebühr. *Export:* Nachbarn kaufen, was ihre fossilen Kraftwerke ersetzt (Marktpreis − 5 €), plus jederzeit bis 8 GW Überschuss zu 2 €/MWh (Wasserkraft sparen, Elektrolyse, Wärme). *Speicher im Ausland:* 0,5 TWh, 85 % je Richtung: nimmt deutschen Überschuss, gibt ihn später zum Importpreis zurück; teilt sich die Leitung. *Kalibrierung:* Startpark 2030 importiert ~75 TWh (2024: 67 TWh); TYNDP-Park 2030 exportiert 49 TWh (TYNDP: 54).

**Flexible Verbraucher (nur per Einfluss-Token, wirkt ab der Stufe, in der die Karte gespielt wird).** Lastverschiebung = verlustfreier Speicher mit Energie für 4 h, der sich innerhalb jedes Tages ausgleichen muss (z. B. Abend → Mittag). Lastverzicht = Industrie verzichtet ab {{ flex_price }} €/MWh, max. {{ flex_hours }} Volllaststunden. Werte bewusst unter NEP/TYNDP (dort 14–28 GW explizit plus flexible Haushalte).

**Wasserstoff.** Drei getrennt ausbaubare Bausteine: Elektrolyse (GW; darf in jeder Stunde den Strom der selbst gebauten Wind- und Solaranlagen nutzen – wie ein Liefervertrag nach den EU-Regeln für grünen Wasserstoff: gleiche Stunde, neue Anlagen – oder den deutschen Ökostrom-Überschuss, je nachdem, was größer ist; den übrigen Verbrauch decken dann andere Kraftwerke oder Importe) → Salzkaverne (TWh H₂) → umgerüstete Gasturbinen (41 %, danach nur noch H₂, kein Erdgas). Rundweg ~25–28 %. Umrüsten geht nur, wenn Elektrolyse und Speicher gebaut oder eingeplant sind; die Oberfläche zeigt die Reichweite („reicht für X Tage Volllast“) und warnt, wenn ein Baustein fehlt. Der Speicher wird getrennt ausgebaut, weil eine feste Kopplung an die Elektrolyse für eine Langzeitreserve viel zu klein wäre. Dazu kommt die Einfluss-Karte „Wasserstoff-Netz & Import“. Klimaneutralität ist mit jeder der beiden Wasserstoff-Karten erreichbar, mit mehr Leitungen ins Ausland sogar ohne (Abschnitt 8). Die beiden Wasserstoff-Karten haben getrennte Rollen: Demonstrationsprogramm = Elektrolyse, Speicher, Umrüstung; Netz = Speicher, Umrüstung, Import. Eigene Elektrolyse plus Import kostet zwei Token.

**Gesicherte Leistung (Anzeige).** „Gesichert“ zählt nur steuerbare Kraftwerke (Gas, H₂-Turbinen, Kohle, Biomasse, Öl, Reserve; Laufwasser halb, Abfall anteilig). Speicher & flexible Verbraucher und Leitungen ins Ausland stehen als eigene Zeilen darunter. Drei Puffer: „nur Kraftwerke“ (grau, gilt für tagelange Flauten), „mit Speicher & Flex“ (Ampel: grün ab +10 %, gelb ab 0 %, deckt die Abendspitze) und „mit Speicher, Flex & Leitungen“ (Ampel strenger: grün ab +30 %, gelb ab +15 %, weil Importe bei europaweiter Flaute fehlen). Geprüft mit Testläufen 2040 (Kraftwerkspark mit viel Speicher, Gas variiert): „+ Speicher & Flex“ +5 % → schwieriges Jahr 0 Lückenstunden, extremer Winter 6; +15 % → 0 bzw. 1. Leitungen bringen rund 20 Prozentpunkte dazu. Auf Wasserstoff umgerüstete Gasturbinen zählen nur so weit, wie Import und voller Speicher sie zwei Wochen lang versorgen (Konvention: Dauer der kalten Dunkelflaute im Spiel). Nur Anzeige – gewertet wird stündlich im Modell.

## 6. Kosten und CO₂

- **Erklärungen nach jeder Stufe** (Ergebnisse und Simulator): ein 💡-Tipp nennt, was am meisten Punkte kostet, und den Hebel, der am meisten bringt – ohne Mengen. Die Hebel sind mit dem Modell geprüft (Dezember 2026: 24 Situationen aus echten Spielen, jede einzelne Entscheidung neu gerechnet): Kohle stilllegen senkt immer CO₂ und Kosten; deckt Wind und Sonne unter etwa 60 % des Verbrauchs, hilft mehr davon am meisten, darüber spart es meist 8- bis 15-mal so viel CO₂, die Hälfte der alten Gaskraftwerke stillzulegen, wie ein weiteres Token Wind zu bauen; Umrüsten auf Wasserstoff bei wenig Wind und Sonne führt zu großen Lücken; Wind an Land senkt die Kosten immer, Dach-PV nur ohne Überschuss; am günstigsten ist eine Mischung mit etwa 25–35 % Solar im Strom aus Wind und Sonne (echte Teams hatten bisher 43–54 %, dort hilft mehr Wind statt Solar). Dazu die „Warum?“-Zeilen (knappste Stunde oder größte Lücke, Strommix, verlorener Wind- und Sonnenstrom ab 5 % und, wenn es etwas zu sagen gibt, eine zum Wasserstoff) sowie das Diagramm „Kosten nach Bereichen“ (Investitionen nur für neue Anlagen, Wartung & Personal für alle, Brennstoff, CO₂-Preis, Importe minus Exporte, Wasserstoff-Import, Programme, Kredit in €/MWh).
- **Kosten je Stufe** = Annuitäten aller bisherigen Investitionen (5 % real, über die Lebensdauer; zählen in allen späteren Stufen) + Wartung und Personal + Brennstoff, CO₂, variable Kosten + Import − Export + Kreditaufschlag + Einfluss-Programme, geteilt durch den tatsächlichen Verbrauch des Jahres. Bestehende Anlagen nur mit Betriebskosten (Kapital ist „versunken“).
- **Fehlender Strom** (Schaden 10.000 €/MWh im Modell) zählt nicht für die Kosten-Punkte und wird den Teams nicht angezeigt – sonst kostete eine Lücke doppelt (Versorgung 0 und Kosten 0); in Tests fiel so eine einzelne schwierige Stufe von 10–12 auf 3 Punkte. Ausnutzen lässt sich das nicht: Wer auf gesicherte Leistung verzichtet, spart nur 1–2 €/MWh, verliert aber bis zu 5 Versorgungspunkte.
- **Preise** in Euro von 2025 (keine Inflation). Brennstoff/CO₂ nach TYNDP 2024 (IEA WEO 2022 APS): CO₂ {% for s in stages %}{{ s.co2_price }}{% if not loop.last %} / {% endif %}{% endfor %} €/t; Erdgas 26,7 → 22,7 €/MWh<sub>th</sub>.
- **CO₂-Ausstoß** nur in Deutschland (territorial wie im Klimaschutzgesetz); Faktoren TYNDP (Gas 0,205, Steinkohle 0,338, Braunkohle 0,364 t/MWh<sub>th</sub>); Abfall 0,5 t/MWh<sub>el</sub>. CO₂ der Importe wird angezeigt, zählt nicht.
- **CO₂ je kWh** (Anzeige): Ausstoß ÷ Verbrauch wie beim UBA (2024: 353 g/kWh, vorläufig; 2025 geschätzt 344 g/kWh) – Importe mit null; zusätzlich ein zweiter Wert „mit Import-CO₂“.
- **Zwei Logiken für Importe:** Beim Anteil zählen Importe als nicht erneuerbar (EEG-Statistik), beim Ausstoß als emissionsfrei (territorial). Netto-Null (KSG) zählt Tonnen in Deutschland; Exporte gleichen nichts aus.

## 7. Datengrundlage

| Bereich | Quelle | Verarbeitung |
|---|---|---|
| Wind/PV stündlich | ENTSO-E PECD 3.1 (TYNDP 2024), DE00, Klimajahre 1995/2008/2009, Zieljahre 2030/2040 | Stufen 2030/35 nutzen 2030, 2040/45 nutzen 2040; Korrekturen s. Abschnitt 4 |
| Nachfrage stündlich | TYNDP 2024 Demand Profiles (NT 2030, NT 2040, Distributed Energy 2050) | Nur die Form; skaliert auf die Jahreswerte (Normaljahr), andere Wetterjahre behalten ihr Verhältnis |
| Nachfrage-Niveau | Monitoringbericht Energiewende 2025 (2030), NEP 2037/2045 (2025) Mittelpfad | Netto ohne Elektrolyse + Netzverluste/Eigenverbrauch |
| Laufwasser | TYNDP 2024 Hydro Inflows (PEMMDB DE00) | Profil × Leistung |
| Brennstoff, CO₂ | TYNDP 2024 Commodity Prices; CO₂-Faktoren v2 | EUR 2021 → 2025 (×1,18 Destatis VPI) |
| Technologiekosten | PyPSA technology-data (v. a. Danish Energy Agency), EUR 2025 | je Stufenjahr |
| Bestand | BNetzA Kraftwerksliste 26.06.2026; PV-Aufteilung Dach/Frei 66/34 % | Alterung nach Zubaujahrgängen (Annahme) |
| Nachbarländer | TYNDP-Nachfrage + PECD der 12 Nachbarn, EU-Mix NT+ | synthetischer Markt, kalibriert auf TYNDP-Handelsmengen |
| Kohleausstieg | KVBG | max. {% for s in stages %}{{ s.coal }}{% if not loop.last %} / {% endif %}{% endfor %} GW |
| Wasserstoff-Importpreis | Eigene Annahme im Rahmen von EWI 2025 (Pipeline-Import 2030 ~150 €/MWh) und Fraunhofer HYPAT 2024 (2030: 3,5–6,5 €/kg, 2050: 2–4,5 €/kg) | {% for h in h2_import %}{{ h.price }}{% if not loop.last %} / {% endif %}{% endfor %} €/MWh H₂ |

Alle Werte mit Quelle in `ptz/config/assumptions.yaml`, Spielparameter in `game_default.yaml`. Verarbeitete Daten (~1 MB) liegen bei; Rohdaten (1,4 GB) nur zum Neuerzeugen. Details und Lizenzen: `DATA_SOURCES.md`.

## 8. Kalibrierung und Abgleich mit Studien

<p class="small">Ergebnisse der Kalibrierung vom Oktober 2026 (Bots in <code>ptz/calibration/</code>). Bei geänderten Einstellungen oder Daten neu prüfen.</p>

**Spielbalance.** Adaptiver Bot (probiert je Stufe bis zu 10 Pläne im Simulator, inkl. Teil-Umrüstung, Wasserstoff-Import und Stilllegung alter Gaskraftwerke), 7 Läufe mit der Karte „Wasserstoff-Netz & Import“: 48–55 von 60 Punkten. In 6 von 7 Läufen wird spätestens 2045 Netto-Null erreicht (5–7 Mt), einmal schon 2040; ohne Wasserstoff blieben die Bots bei ~40 Mt. Die Kosten liegen dann bei 67–71 €/MWh. Risiko: In 3 Läufen legte der Bot alle alten Gaskraftwerke still und hatte im schwierigen oder extremen Wetterjahr 23–43 Lückenstunden (Kosten bis 107 €/MWh) – klimaneutral ohne Reserve ist riskant, genau wie in der Realität. Typischer CO₂-Verlauf guter Teams: ~45–50 Mt (2030) → 52–56 (2035, großer Verbrauchssprung) → 39–50 (2040) → 5–40 (2045). Mit eigener Elektrolyse allein kamen die Bots nicht unter ~45–55 Mt. **Wichtige Erkenntnis (Dezember 2026):** Das lag an den wenigen Bauplänen der Bots, nicht am Spiel. Eine Optimierung (`optimizer/`; normales Wetterjahr, ohne Proteste, Katastrophen und Zufall) erreicht Klimaneutralität 2045 mit eigener Elektrolyse ebenso wie mit Import (je ~54 €/MWh im Mittel der Stufen) und mit „Netzausbau Europa“ und „Flexible Verbraucher“ sogar ohne Wasserstoff (~53 €/MWh; das CO₂ der Importe zählt im Ausland). Die Pläne haben keine Reserve: Je nach Wetterjahr verfehlen sie einzelne Ziele. Feste, „naive“ Strategien liegen deutlich darunter (Versorgungslücken oder hoher Ausstoß). Nachprüfung Dezember 2026 nach der Liefervertrag-Regel für die Elektrolyse (8 Bot-Spiele, je mit und ohne Regel): 45–55 Punkte, kein erkennbarer Unterschied; die Unterschiede kamen vom Zufall (Proteste, Wetter).

**Abgleich mit offiziellen Szenarien** (Kraftwerkspark der Studie im Spielmodell gerechnet):

- Erträge: PV ±1 %, Wind gesamt −2 % gegenüber NEP; Wind an Land ~10 % niedriger, Offshore zwischen NEP (3.330 h) und TYNDP (4.300 h).
- 2030: EEG-Zielpark (115/30/215 GW) erreicht bei ~650 TWh Verbrauch ~79 % CO₂-frei – passt zur 80-%-Logik. 0 Lückenstunden wie BNetzA-Zielszenario (0,01 h).
- Versorgungssicherheit: Mit Flexibilität und Leitungen wie im TYNDP trifft das Modell die TYNDP-Werte (10 statt 5 h 2030; 13 statt 47 h 2040). Ohne diese Hebel hat derselbe Park 400–550 h – deshalb gibt es die Flex-Karte und die Karte für mehr Leitungskapazität.
- Offizieller Pfad (NEP B) bei CO₂-frei: 97–100 % (2037) bzw. 100 % (2045), wenn H₂ von außen kommt (im Spiel: Karte „Wasserstoff-Netz & Import“).
- Kosten: Spiel 55–70 €/MWh für gute Parks; neue Wind/PV-Anlagen 41–92 €/MWh (Fraunhofer ISE 2024). Heutige durchschnittliche Erzeugungskosten grob ~100 €/MWh (eigene Schätzung). Gesamtsummen im Spiel (~1 Billion € 2026–2045) liegen weit unter Gesamtsystem-Studien, weil Netze (allein Stromnetz-Ausbau bis 2045 ~651 Mrd. €, IMK/Hans-Böckler-Stiftung 2024), Kapital der Altanlagen, Steuern sowie Wärme- und H₂-Infrastruktur fehlen.

## 9. Vereinfachungen und Grenzen

- Ein Netzknoten: keine Netzengpässe in Deutschland, keine Netzkosten, kein Redispatch.
- Perfekte Voraussicht, keine Kraftwerksausfälle, ein Wetterjahr je Stufe → Lücken eher Untergrenze.
- Kein Ein-/Ausschalten einzelner Blöcke (Kohle als Block mit 15 % Mindestlast und 40 %/h Rampe – grob, eher etwas unflexibel).
- Nachbarländer als ein synthetischer Markt; Handelsmengen kalibriert, aber kein Europamodell.
- Wasserstoff: eigene Elektrolyse und Kavernen oder Import per Einfluss-Karte (feste Kapazität und Preis); kein Industrie-H₂-Bedarf; umgerüstete Turbinen verbrennen nur noch H₂ (keine Mischung).
- Flexible Verbraucher nur per Token und kleiner als in Studien; Heimspeicher nicht modelliert.
- Biomasse kann ihre Jahresenergie frei verschieben; bestehende Gaskraftwerke altern nicht; ein PV-Profil (Freifläche ×1,10).
- Keine Atomkraft (Ausstieg 2023), kein CCS, keine Speicherwasserkraft (0,8 GW) in Deutschland.
- Kosten in realen Preisen, fester Zins 5 %; keine Inflation, keine Verteilungsfragen (wer zahlt).

## 10. Fragen und Antworten

**Warum zählt Importstrom nicht als CO₂-frei, auch wenn er aus Wind kommt?** So rechnet die amtliche Statistik: Erneuerbaren-Anteil = in Deutschland erzeugter Ökostrom ÷ Verbrauch. Exportierter Ökostrom zählt mit, importierter nicht. Das CO₂ der Importe zeigen wir trotzdem an.

**Warum zwei Bedingungen beim Klimaschutz – und warum zählt der schlechtere Wert?** Der Anteil (EEG-Logik) lässt sich durch Exporte schönrechnen: Bots kamen auf „100 % CO₂-frei“ und stießen trotzdem 40 Mt aus. Der Ausstoß in Tonnen (Klimaschutzgesetz) lässt sich durch Importe schönrechnen. Mit „der schlechtere zählt“ helfen weder Exporte noch Importe – wie bei Netto-Null in der Realität.

**Ist {{ stages[-1].co2_goal }} Mt in 2045 überhaupt erreichbar?** Ja, zu ähnlichen Kosten auf drei Wegen: eigene Elektrolyse mit Speicher, importierter Wasserstoff oder mehr Leitungen ins Ausland mit flexiblen Verbrauchern. Nötig sind viel Wind und Sonne ab Stufe 1 und am Ende kaum noch alte Gaskraftwerke. Leicht ist das nicht: Proteste und Wetter kommen dazu.

**Was heißt Netto-Null?** Klimaschutzgesetz: Bis 2045 Gleichgewicht zwischen Ausstoß und Abbau durch Senken (Wald, Moore, Technik, ~40 Mt). Die Senken werden für Landwirtschaft und Industrie gebraucht – für Strom bleibt praktisch nichts. Gezählt werden Tonnen, nicht Anteile.

**Ist die Versorgungssicherheit realistisch?** Die Schwelle ({{ lole[0] }} h) entspricht dem deutschen Standard (2,77 h). Das Modell ist eher optimistisch (perfekte Voraussicht, keine Ausfälle). Ohne flexible Verbraucher und mit wenig Leitungen ist das System dagegen schwerer abzusichern als in den Studien – dafür gibt es die Einfluss-Karten.

**Warum ist Wasserstoff so mühsam?** Rundweg-Wirkungsgrad ~25 %: Nur ein Viertel des Stroms kommt zurück – deshalb als Langzeitreserve. Drei Bausteine müssen zusammenpassen (Elektrolyse, Speicher, umgerüstete Turbinen); der Speicher ist billig pro TWh, die Elektrolyse teuer. Import über das Kernnetz ist bequemer, aber teuer und erst ab {{ h2_import[0].year }}.

**Sind die Kosten realistisch? Mein Strompreis ist viel höher.** Das Spiel zählt nur Erzeugung und Speicher (55–70 €/MWh). Netze, Steuern, Umlagen und alte Förderzusagen fehlen – zusammen mehr als die Hälfte des Endkundenpreises.

**Warum steigen die Kosten-Schwellen?** Investitionen werden über ihre Lebensdauer verteilt und belasten alle späteren Stufen; dazu steigt der CO₂-Preis und es braucht mehr Speicher und Reserve.

**Warum mehr Bau-Token am Anfang?** Der reale Investitionsbedarf ist vorne am größten (eigene Schätzung für den EEG-Pfad: ≈ 204 Mrd. € bis 2030, 74 Mrd. € 2041–45), und früh Gebautes hilft in allen Stufen.

**Warum muss Kohle immer laufen?** Die behaltene Kohleflotte läuft mit mind. 15 % (Fernwärme, Tagebau-Logistik) und ändert die Leistung höchstens um 40 % pro Stunde. Einzelne Blöcke wären flexibler, könnten aber nur mit stundenlangen Startzeiten wieder anfahren – das bildet die Regel grob ab.

**Warum verschwinden meine alten Windräder?** Anlagen haben eine Lebensdauer (Wind an Land ~25 Jahre). Bis 2045 läuft nur noch ~{{ onwind_left }} % des heutigen Onshore-Bestands – Ersatz ist Teil der Aufgabe.

**Woher kommen die Wetterjahre?** Aus der europäischen Klimadatenbank PECD: 2008 ist mild, 1995 windarm, 2009 hatte einen extremen Winter (alle 10–20 Jahre). Alle Teams bekommen dasselbe Jahr.

**Warum gibt es keine Atomkraft oder CCS?** Atomkraft: gesetzlicher Ausstieg 2023. CCS: Seit der Novelle des Kohlendioxid-Speicherungsgesetzes (Bundestag November 2025) ist CO₂-Abscheidung an Gaskraftwerken rechtlich möglich, an Kohlekraftwerken verboten. In den hier genutzten Szenarien (NEP, TYNDP) spielt CCS für den Stromsektor keine Rolle; das Spiel konzentriert sich auf deren Optionen.

**Wie genau ist das Modell?** Für ein Lernspiel sehr detailliert (echte Wetter- und Lastdaten, stündlich, echtes Optimierungsmodell) und mit offiziellen Szenarien abgeglichen. Es ist aber kein Prognosemodell: ein Netzknoten, vereinfachtes Ausland, perfekte Voraussicht.

## 11. Technik, Ablauf am Spieltag und Sicherheit

- **Aufbau:** Python-Anwendung (NiceGUI-Webserver) auf dem Spielleitungs-Laptop; Teams brauchen nur einen Browser (keine Installation, die Seiten laden nichts aus dem Internet, nur ein Sitzungs-Cookie). Läuft unter Windows 10/11 (auch nativ auf ARM-Laptops), macOS und Linux.
- **Seiten:** Spielleitung (`/host`, nur am Laptop selbst; sonst `-HostRemote` mit eigenem Passwort), Beamer-Ansicht (zweiter Tab der Spielleitung, ohne Team-Links und Steuerung), Team-Seite (`/join` mit PIN), Regeln (`/regeln`). Sprache: Deutsch oder Englisch, festgelegt beim Anlegen des Spiels, je Browser umschaltbar (Knopf EN / DE unten links); Teams in beiden Sprachen können im selben Spiel spielen.
- **Vorbereitung:** Vorlagen „Workshop 90 Min. (1. Runde)“ (Bauphasen {{ preset1 }} Min.) und „2. Runde / erfahrene Gruppen“ ({{ preset2 }} Min.); Systemcheck misst die Rechenzeit; höchstens {{ max_teams }} Teams (während des Spiels änderbar).
- **Mehrere Geräte pro Team:** Link, QR-Code oder kurzer Team-Code (Geräte-Symbol). Alle Geräte sehen denselben Plan; die Spielleitung sieht, wie viele Geräte jedes Team offen hat, und kann Link und Code neu erzeugen (meldet alle Geräte des Teams ab).
- **Netzwerk-Modus:** Das Startskript fragt nach dem Netz der Teams, öffnet den Spielport nur für dieses Netz und nur solange das Spiel läuft (Windows, Linux) und beendet den Server nach 8 Stunden. Falsche PINs und Team-Codes werden gebremst (10 pro Minute und Gerät), falsche Spielleitungs-Passwörter von anderen Geräten auch (5 je Gerät und 20 insgesamt in 10 Minuten). Beitritt schließen, sobald alle da sind. Details: README „Netzwerk und Sicherheit am Spieltag“.
- **Datenschutz:** Teamnamen werden bereinigt und als Text angezeigt; keine Uploads, keine Dateifreigabe, keine Befehle. Spielstände mit Teamnamen liegen in `games/` und werden nach 30 Tagen ohne Änderung beim Start gelöscht (sofort: „Beendete Spiele löschen“ bzw. Papierkorb neben einem laufenden Spiel).
- **Installation:** mit uv, exakt die Versionen aus `uv.lock` mit Prüfsummen, nur fertige Pakete, eine Woche Wartezeit für neue Versionen; eigenes Python, keine Administratorrechte (außer einmal für die Firewall-Regel).
- **Rechenressourcen:** je Team-Rechnung 10–20 s und bis ~1,2 GB RAM; parallele Prozesse automatisch nach Kernen und freiem Speicher (16 GB mit wenig offenen Programmen: 2–3 Prozesse; 5 Teams ≈ 1 Minute pro Stufe).
- **Diese Dokumente** werden aus `docs/src/` erzeugt (`uv run --frozen python docs/build_docs.py`); die Zahlen kommen dabei aus den Einstellungen des Spiels, die Spielregeln sind die gedruckte Regelseite des Spiels.
