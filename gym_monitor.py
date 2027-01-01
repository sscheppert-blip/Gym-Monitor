#!/usr/bin/env python3
"""Auslastungs-Monitor OrangeGym Neu-Ulm (inoffizielle, öffentliche MySports-Abfrage).
Aufruf: gym_monitor.py  -> misst einmal, hängt an data/messungen.csv an, schreibt docs/index.html"""
import csv, html, json, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = "https://www.mysports.com/nox/public/v1/studios/1210005450/utilization/v2/"
DIR = Path(__file__).resolve().parent
LOG, OUT = DIR / "data" / "messungen.csv", DIR / "docs" / "index.html"
TZ = ZoneInfo("Europe/Berlin")
DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
NAMES = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
# Schwellen aus MySports (utilization/v2/indicator/limits): <41 wenig, 41-81 normal, >81 voll
LOW, HIGH = 41, 81


def get(path):
    req = urllib.request.Request(BASE + path, headers={"x-tenant": "orangegym"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def farbe(v):
    """Zellfarbe für einen Prozentwert, abgestimmt auf dunklen Hintergrund."""
    h = max(0, 150 - v * 1.5)  # 150 = grün (leer) .. 0 = rot (voll)
    return f"hsl({h:.0f},62%,42%)"


def stufe(v):
    """(Label, Farbe) passend zu den MySports-Schwellen."""
    if v < LOW:
        return "Wenig los", "#3fae6b"
    if v < HIGH:
        return "Gut was los", "#ff8c1a"
    return "Rappelvoll", "#e23b3b"


def heatmap(titel, untertitel, data, zeilen):
    """zeilen: Liste von (label, {stunde: prozent})."""
    hours = sorted({h for _, row in zeilen for h in row})
    if not hours:
        return ""
    kopf = "<th></th>" + "".join(f"<th>{h}</th>" for h in hours)
    body = ""
    for label, row in zeilen:
        body += f'<tr><th class="rk">{html.escape(label)}</th>'
        for h in hours:
            v = row.get(h)
            if v is None:
                body += '<td class="leer"></td>'
            else:
                body += f'<td style="background:{farbe(v)}">{v:.0f}</td>'
        body += "</tr>"
    sub = f'<p class="sub">{html.escape(untertitel)}</p>' if untertitel else ""
    return (f'<section class="card"><h2>{html.escape(titel)}</h2>{sub}'
            f'<div class="scroll"><table class="heat"><tr>{kopf}</tr>{body}</table></div></section>')


def hero(cur, now, offen):
    if not offen:
        return ('<section class="hero zu"><div class="jetzt">GESCHLOSSEN</div>'
                '<div class="herosub">gerade nicht geöffnet</div></section>')
    label, col = stufe(cur)
    return (f'<section class="hero" style="--ak:{col}">'
            f'<div class="herolbl">Gerade im Studio</div>'
            f'<div class="jetzt">{cur:.0f}<span>%</span></div>'
            f'<div class="badge" style="background:{col}">{label}</div></section>')


def empfehlung(prof, mess):
    rang = sorted((((prof[d, 16] + prof[d, 17]) / 2, d) for d in range(5)
                   if (d, 16) in prof and (d, 17) in prof))
    if not rang:
        return ""
    chips = ""
    for i, (score, d) in enumerate(rang):
        cls = "top" if i < 2 else ("bad" if i == len(rang) - 1 else "")
        chips += f'<div class="chip {cls}"><b>{LANG[d]}</b><span>Ø {score:.0f}%</span></div>'
    rows = "<tr><th>Tag</th><th>16–17</th><th>17–18</th><th>selbst<br>gemessen</th></tr>"
    for _, d in rang:
        own = [mess[d, h] for h in (16, 17) if (d, h) in mess]
        rows += (f'<tr><th class="rk">{NAMES[d]}</th>'
                 f'<td style="background:{farbe(prof[d,16])}">{prof[d,16]:.0f}</td>'
                 f'<td style="background:{farbe(prof[d,17])}">{prof[d,17]:.0f}</td>'
                 f'<td>{f"{sum(own)/len(own):.0f}" if own else "–"}</td></tr>')
    best = " oder ".join(LANG[d] for _, d in rang[:2])
    return ('<section class="card reco">'
            '<h2>Wann hingehen?</h2>'
            f'<p class="big">{best}</p>'
            f'<p class="sub">Ruhigste Feierabendzeit ab 16 Uhr. Am vollsten: {LANG[rang[-1][1]]}.</p>'
            f'<div class="chips">{chips}</div>'
            f'<div class="scroll"><table class="heat">{rows}</table></div></section>')


def seite(now, cur, offen, prof, mess, rows_raw, n):
    wochenzeilen = [(NAMES[d], {h: prof[d, h] for (dd, h) in prof if dd == d}) for d in range(7)]
    wochenzeilen = [(nm, r) for nm, r in wochenzeilen if r]
    werte = {}
    for ts, _, h, v in rows_raw:
        werte.setdefault(ts[:10], {}).setdefault(int(h), []).append(float(v))
    retro = []
    for tag in sorted(werte, reverse=True)[:28]:
        dd = datetime.fromisoformat(tag)
        retro.append((f"{NAMES[dd.weekday()]} {dd:%d.%m.}",
                      {h: sum(v) / len(v) for h, v in werte[tag].items()}))
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OrangeGym · Auslastung</title>
<style>
:root{{--bg:#0b0b0d;--card:#16171b;--line:#2b2c34;--tx:#f7f7f8;--mut:#b9bbc6;--or:#ff7a24}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--tx);font-size:19px;
 font-family:-apple-system,"Segoe UI",Roboto,system-ui,sans-serif;line-height:1.5}}
.wrap{{max-width:100%;margin:0 auto;padding:26px clamp(16px,4vw,48px) 80px}}
header{{display:flex;align-items:center;flex-wrap:wrap;gap:8px 16px;border-bottom:3px solid var(--or);
 padding-bottom:16px;margin-bottom:26px}}
.logo{{font-weight:900;font-size:32px;letter-spacing:-.5px;text-transform:uppercase}}
.logo span{{color:var(--or)}}
.loc{{color:var(--mut);font-size:15px;text-transform:uppercase;letter-spacing:2px;font-weight:700}}
h2{{font-size:16px;text-transform:uppercase;letter-spacing:2px;color:var(--mut);
 margin:0 0 14px;font-weight:800}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;
 padding:20px;margin-bottom:18px}}
.hero{{background:linear-gradient(135deg,#1c1d22,#101013);border:1px solid var(--line);
 border-left:6px solid var(--ak,var(--or));border-radius:16px;padding:22px 24px;margin-bottom:18px}}
.hero.zu{{border-left-color:#555;color:var(--mut)}}
.herolbl,.herosub{{font-size:14px;text-transform:uppercase;letter-spacing:2px;color:var(--mut);font-weight:700}}
.jetzt{{font-size:80px;font-weight:900;line-height:1;margin:8px 0 12px}}
.jetzt span{{font-size:34px;color:var(--mut);font-weight:700}}
.badge{{display:inline-block;padding:9px 20px;border-radius:999px;font-weight:800;
 font-size:17px;text-transform:uppercase;letter-spacing:1px;color:#111}}
.reco .big{{font-size:38px;font-weight:900;color:var(--or);margin:0 0 6px;text-transform:uppercase;letter-spacing:-.5px;line-height:1.1}}
.sub{{color:var(--mut);font-size:17px;margin:0 0 16px}}
.chips{{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:18px}}
.chip{{background:#1f2026;border:1px solid var(--line);border-radius:12px;padding:11px 16px;font-size:17px}}
.chip b{{display:block}}.chip span{{color:var(--mut);font-size:15px}}
.chip.top{{border-color:var(--or);background:rgba(255,122,36,.14)}}
.chip.bad{{border-color:#e23b3b;background:rgba(226,59,59,.12)}}
.scroll{{overflow-x:auto;-webkit-overflow-scrolling:touch}}
table.heat{{border-collapse:separate;border-spacing:4px;font-size:18px;width:100%}}
table.heat th{{color:var(--mut);font-weight:700;padding:6px 8px;font-size:15px}}
table.heat td{{color:#fff;text-align:center;padding:14px 8px;border-radius:8px;
 min-width:46px;font-weight:800;font-variant-numeric:tabular-nums;
 text-shadow:0 1px 2px rgba(0,0,0,.45)}}
td.leer{{background:#1b1c21!important;color:transparent;text-shadow:none}}
th.rk{{text-align:right;white-space:nowrap;color:var(--tx);font-weight:800;font-size:17px}}
.legend{{display:flex;align-items:center;gap:10px;color:var(--mut);font-size:15px;margin-top:14px}}
.legend i{{height:12px;flex:1;border-radius:6px;
 background:linear-gradient(90deg,hsl(150,62%,42%),hsl(75,62%,42%),hsl(0,62%,42%))}}
footer{{color:var(--mut);font-size:15px;text-align:center;margin-top:30px;line-height:1.8}}
footer a{{color:var(--or)}}
</style></head><body><div class="wrap">
<header><div class="logo">Orange<span>Gym</span></div>
<div class="loc">Neu-Ulm · Auslastung</div></header>
{hero(cur, now, offen)}
{empfehlung(prof, mess)}
{heatmap("Typische Woche", "Durchschnitt laut MySports, Prozent der Kapazität.", prof, wochenzeilen)}
<div class="legend">leer<i></i>voll</div>
{heatmap("Rückblick", "Eigene Messungen je Tag und Stunde, neuester zuerst.", None, retro) if retro else ""}
<footer>Stand {now:%d.%m.%Y %H:%M} Uhr · {n} Messungen<br>
Daten: inoffizielle MySports-Abfrage · alle 15 Min. via GitHub Actions<br>
<a href="https://www.mysports.com/studio/b3JhbmdlZ3ltOjEyMTAwMDU0NTA%3D">Quelle</a></footer>
</div></body></html>"""


def main():
    now = datetime.now(TZ)
    today = get("today")
    week = get("historic/week")["days"]
    cur = next((x for x in today if x["current"]), None)
    rows = []
    if LOG.exists():
        with LOG.open(newline="") as f:
            rows = list(csv.reader(f))
    if cur:  # außerhalb der Öffnungszeiten gibt es keinen aktuellen Slot
        row = [now.isoformat(timespec="minutes"), str(now.weekday()),
               str(now.hour), str(cur["percentage"])]
        with LOG.open("a", newline="") as f:
            csv.writer(f).writerow(row)
        rows.append(row)
    prof = {(d, int(x["startTime"][:2])): x["percentage"]
            for d, key in enumerate(DAYS) for x in week.get(key, [])}
    sums = {}
    for _, d, h, v in rows:
        sums.setdefault((int(d), int(h)), []).append(float(v))
    mess = {k: sum(v) / len(v) for k, v in sums.items()}
    OUT.write_text(seite(now, cur["percentage"] if cur else 0, cur is not None,
                         prof, mess, rows, len(rows)), encoding="utf-8")
    print(now.isoformat(timespec="minutes"), "aktuell:", cur["percentage"] if cur else "geschlossen")


if __name__ == "__main__":
    main()
