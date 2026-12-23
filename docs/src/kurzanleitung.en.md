# ⚡ Zero45 – Quick reference
<style>body { font-size: 8.7pt; line-height: 1.3; } h2 { font-size: 11pt; margin: 6pt 0 3pt 0; }
table { font-size: 8.3pt; } th, td { padding: 1.5pt 4pt; } @page { margin: 10mm 11mm; }</style>


As a team you plan Germany's electricity up to 2045 – in {{ n_stages }} stages. Each stage: up to 5 points for each of the three goals, at most {{ max_points }} in total. **Around 40 points is a very good result.**

<div class="cols" markdown="1">

## 1 · How a stage works

1. **Build:** spend build tokens (€{{ token_bn }} bn each) on new plants; keep or retire old power plants (retiring is final).
2. **Influence:** use influence tokens for measures (each once per game).
3. **Test:** simulator (a few test runs per stage, normal weather, no chance) – shows the change since the last test; you can restore the plan of an earlier test.
4. **Mark as ready** – can be changed until the game master closes the phase. A notice appears 2 minutes before the end.
5. **Simulate the year:** the same chance for everyone (weather, demand, disaster) → points and a 💡 tip for the next stage.

## 2 · The three goals

- ⚡ **Security of supply:** hours in which power is missing.
- 🌿 **Climate protection:** share of CO₂-free power *and* CO₂ emissions in Germany – **the worse value counts**. Exports count towards the share, imports do not.
- 💶 **Affordability:** generation and storage costs per MWh (excl. grids, taxes).

## 3 · What there is

- **Wind & sun:** cheap, but weather-dependent. Old plants go offline step by step.
- **Batteries, biomass flex:** for hours, not for weeks.
- **New gas turbines:** firm capacity; convertible to H₂ with a hydrogen card (then CO₂-free).
- **Hydrogen:** own electrolysis + cavern (demonstration programme) or imports (hydrogen grid).
- **Credit:** up to {{ borrow }} extra tokens per stage, +{{ borrow_pct }} % costs – only for those used.
- **Protest:** every token can trigger protest → technology blocked for one stage; in the last stage {{ backlash_cut }} % of the plan is not built instead. Build broadly!

## 4 · Influence cards ({{ influence_start }} tokens at the start, more for {{ influence_price }} build tokens each)

{% for group, items in cards %}
**{{ group }}**

{% for name, desc in items %}- **{{ name }}:** {{ desc }}
{% endfor %}
{% endfor %}

## 5 · The stages

| | {% for s in stages %}{{ s.short }} | {% endfor %}
|---|{% for s in stages %}---:|{% endfor %}
| Demand | {% for s in stages %}{{ s.demand }} TWh | {% endfor %}
| Peak load | {% for s in stages %}{{ s.peak }} GW | {% endfor %}
| Coal max. | {% for s in stages %}{{ s.coal }} GW | {% endfor %}
| Build tokens | {% for s in stages %}{{ s.tokens }} | {% endfor %}

## 6 · Point thresholds

| Points | 5 | 4 | 3 | 2 | 1 |
|---|---:|---:|---:|---:|---:|
| Gap hours ≤ | {{ lole | join(" | ") }} |
{% for s in stages %}| CO₂-free ≥ % ({{ s.short }}) | {{ s.clean | join(" | ") }} |
{% endfor %}{% for s in stages %}| CO₂ ≤ Mt ({{ s.short }}) | {{ s.co2 | join(" | ") }} |
{% endfor %}{% for s in stages %}| Costs ≤ €/MWh ({{ s.short }}) | {{ s.cost | join(" | ") }} |
{% endfor %}

<div class="box note" markdown="1">
**Firm capacity** (on the right of the Build tab): controllable power plants compared with peak load. Two traffic lights: **+ storage & flex** (green from +10 %) and **+ interconnectors** (green from +30 %). Hydrogen turbines only count as far as the hydrogen lasts for 2 weeks.
</div>

## 7 · Tips

1. Wind and sun first: the more they cover, the less CO₂ and cost.
2. Test first, then mark as ready – the simulator knows no chance, plan a reserve.
3. Leftover build tokens expire. Building early helps in all later stages.
4. Stage 2 is the big jump: much more demand, hardly any coal left.
5. Hydrogen is expensive and for the last few per cent: electrolysis needs surplus; infrastructure cards only work one stage later.
6. The CO₂ target falls every stage. Old gas plants run before the H₂ turbines because they are cheaper: retire them step by step. Imports do not count as CO₂-free.
7. Buttons below the chart jump to the important weeks; clicking a “Why?” line shows the matching week. “Cost breakdown” shows what makes your electricity expensive.
8. Several devices per team: devices icon at the top → QR code or team code for the second device.

</div>
