#!/usr/bin/env python3
"""Refresh the 2026/27 table and fixtures from Open Matchday."""
import csv
import datetime as dt
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "data.json"
BASE = "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/ENG_1_premier-league/"
OLD = json.loads(TARGET.read_text(encoding="utf-8"))
NAMES = {t["name"] for t in OLD["teams"]}

def read_csv(filename):
    request = Request(BASE + filename, headers={"User-Agent": "United-Survival-Predictor/1.0"})
    with urlopen(request, timeout=30) as response:
        raw = response.read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(raw)))

results = read_csv("results_2627.csv")
upcoming = read_csv("fixtures_2627.csv")
table = {name: {"name": name, "played": 0, "points": 0, "gd": 0, "gf": 0} for name in NAMES}
played = set()
for row in results:
    home, away = row["home"], row["away"]
    if home not in NAMES or away not in NAMES or home == away:
        raise ValueError("Unknown team or invalid match: " + repr(row))
    pair = (home, away)
    if pair in played:
        raise ValueError("Duplicate result: " + repr(pair))
    played.add(pair)
    hs, a_s = int(row["ft_home"]), int(row["ft_away"])
    if not (0 <= hs <= 30 and 0 <= a_s <= 30):
        raise ValueError("Invalid score")
    h, a = table[home], table[away]
    h["played"] += 1
    a["played"] += 1
    h["gf"] += hs
    a["gf"] += a_s
    h["gd"] += hs - a_s
    a["gd"] += a_s - hs
    h["points"] += 3 if hs > a_s else (1 if hs == a_s else 0)
    a["points"] += 3 if a_s > hs else (1 if hs == a_s else 0)

previous = sum(t["played"] for t in OLD["teams"]) // 2
if len(played) < previous:
    raise ValueError("Results feed is older than the current snapshot")
fixtures = []
seen = set()
for row in upcoming:
    home, away = row["home"], row["away"]
    pair = (home, away)
    if home not in NAMES or away not in NAMES or home == away:
        raise ValueError("Unknown fixture team: " + repr(row))
    if pair in played:
        continue
    if pair in seen:
        raise ValueError("Duplicate fixture: " + repr(pair))
    seen.add(pair)
    date = dt.date.fromisoformat(row["date"])
    fixtures.append({"date": date.strftime("%A %-d %B %Y"), "home": home, "away": away})
if len(played) + len(fixtures) != 380:
    raise ValueError("Incomplete feed: expected 380 unique matches, got " + str(len(played) + len(fixtures)))
for name, team in table.items():
    count = sum(name in (f["home"], f["away"]) for f in fixtures)
    if team["played"] + count != 38:
        raise ValueError("Incorrect season match count for " + name)
new = {
    "updated": dt.datetime.now(dt.timezone.utc).isoformat(),
    "source": "Open Matchday",
    "teams": sorted(table.values(), key=lambda t: (-t["points"], -t["gd"], -t["gf"], t["name"])),
    "fixtures": fixtures,
}
TARGET.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Updated", len(played), "results and", len(fixtures), "remaining fixtures")
