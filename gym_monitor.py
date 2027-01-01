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
DAYS = ["MONDAY","TUESDAY","WEDNESDAY","THURSDAY","FRIDAY","SATURDAY","SUNDAY"]
NAMES = ["Mo","Di","Mi","Do","Fr","Sa","So"]

def get(path):
    req = urllib.request.Request(BASE + path, headers={"x-tenant": "orangegym"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def table(title, data):
    """data: {(wochentag, stunde): prozent}"""
    hours = sorted({h for _, h in data})
    if not hours:
        return f"<h2>{title}</h2><p>Noch keine Daten.</p>"
    rows = "<tr><th></th>" + "".join(f"<th>{h}</th>" for h in hours) + "</tr>"
    for d, name in enumerate(NAMES):
        rows += f"<tr><th>{name}</th>"
        for h in hours:
            v = data.get((d, h))
            rows += "<td></td>" if v is None else \
                f'<td style="background:hsl({max(0, 120 - v * 1.6):.0f},70%,75%)">{v:.0f}</td>'
        rows += "</tr>"
    return f"<h2>{html.escape(title)}</h2><table>{rows}</table>"

def empfehlung(prof, mess):
    """Rangfolge Mo-Fr für Training ab 16 Uhr (Mittel aus 16-17 und 17-18 Uhr)."""
    rang = sorted((((prof[d, 16] + prof[d, 17]) / 2, d) for d in range(5)
                   if (d, 16) in prof and (d, 17) in prof))
    if not rang:
        return ""
    rows = "<tr><th>Tag</th><th>16-17</th><th>17-18</th><th>selbst gemessen 16-18</th></tr>"
    for _, d in rang:
        own = [mess[d, h] for h in (16, 17) if (d, h) in mess]
        rows += (f"<tr><th>{NAMES[d]}</th><td>{prof[d, 16]:.0f}</td><td>{prof[d, 17]:.0f}</td>"
                 f"<td>{f'{sum(own) / len(own):.0f}' if own else '-'}</td></tr>")
    best = " oder ".join(NAMES[d] for _, d in rang[:2])
    return (f"<h2>Empfehlung ab 16 Uhr: {best}</h2><p>Am ehesten meiden: {NAMES[rang[-1][1]]}. "
            f"Sortiert nach Wochenprofil, leerster Tag zuerst.</p><table>{rows}</table>")

def rueckblick(rows, tage=28):
    """Gemessene Werte je Kalendertag und Stunde (Mittelwert), neuester Tag zuerst."""
    werte = {}
    for ts, _, h, v in rows:
        werte.setdefault(ts[:10], {}).setdefault(int(h), []).append(float(v))
    if not werte:
        return ""
    hours = sorted({h for t in werte.values() for h in t})
    out = "<tr><th>Datum</th>" + "".join(f"<th>{h}</th>" for h in hours) + "</tr>"
    for tag in sorted(werte, reverse=True)[:tage]:
        d = datetime.fromisoformat(tag)
        out += f"<tr><th>{NAMES[d.weekday()]} {d:%d.%m.}</th>"
        for h in hours:
            v = werte[tag].get(h)
            if v:
                m = sum(v) / len(v)
                out += f'<td style="background:hsl({max(0, 120 - m * 1.6):.0f},70%,75%)">{m:.0f}</td>'
            else:
                out += "<td></td>"
        out += "</tr>"
    return f"<h2>Rückblick (letzte {tage} Messtage)</h2><table>{out}</table>"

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
        row = [now.isoformat(timespec="minutes"), str(now.weekday()), str(now.hour), str(cur["percentage"])]
        with LOG.open("a", newline="") as f:
            csv.writer(f).writerow(row)
        rows.append(row)
    prof = {(d, int(x["startTime"][:2])): x["percentage"]
            for d, key in enumerate(DAYS) for x in week.get(key, [])}
    sums = {}
    for _, d, h, v in rows:
        sums.setdefault((int(d), int(h)), []).append(float(v))
    mess = {k: sum(v) / len(v) for k, v in sums.items()}
    n = len(rows)
    OUT.write_text(
        '<!doctype html><meta charset="utf-8"><title>OrangeGym Auslastung</title>'
        '<style>body{font-family:sans-serif}td,th{padding:4px 7px;text-align:center;color:#000;background:#eee}</style>'
        f"<h1>OrangeGym Neu-Ulm</h1><p>Stand {now:%d.%m.%Y %H:%M}, {n} Messungen. Werte in Prozent.</p>"
        + empfehlung(prof, mess)
        + table("Wochenprofil laut MySports", prof)
        + table("Eigene Messungen (Mittelwert)", mess)
        + rueckblick(rows), encoding="utf-8")
    print(now.isoformat(timespec="minutes"), "aktuell:", cur["percentage"] if cur else "geschlossen")

if __name__ == "__main__":
    main()
