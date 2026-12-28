"""Append one charger reading to a CSV and drop rows older than KEEP_DAYS.

Usage: CHARGER_ID=... python3 record.py readings.csv
Exits 0 when the charger or its API is unavailable: a failed scheduled run emails the owner, and this runs every 5 minutes.
"""
import json
import os
import sys
import urllib.request

API = "https://mppt.ngocvulab.com/board/"
KEEP_DAYS = 14
HEADER = "time,battery_v,charge_a,panel_v,temp_c"


def parse(board):
    """One CSV row from the /board payload, or None when the charger is offline or the payload is broken."""
    fields = str(board.get("get", "")).split(">")[0].split("|")
    listened = int(board.get("lastListenAt") or 0) // 1000
    if len(fields) < 4 or fields[0] == "-1" or not listened:
        return None
    battery, amp, panel, temp = (float(x) for x in fields[:4])
    if battery <= 0:
        return None
    return f"{listened},{battery / 100:g},{amp / 1000:g},{panel / 100:g},{temp:g}"


def merge(lines, row):
    """Rows sorted by time, one per reading, no older than KEEP_DAYS before the newest."""
    rows = {int(line.split(",")[0]): line for line in [*lines, row]}
    newest = max(rows)
    return [rows[t] for t in sorted(rows) if t > newest - KEEP_DAYS * 86400]


def main(path):
    try:
        # The API refuses urllib's default User-Agent, so name this client.
        request = urllib.request.Request(API + os.environ["CHARGER_ID"], headers={"User-Agent": "charger-recorder/1.0"})
        with urllib.request.urlopen(request, timeout=20) as r:
            row = parse(json.load(r))
    except (OSError, ValueError) as e:
        print("Skipped: could not read the charger API,", type(e).__name__, getattr(e, "code", ""))
        return
    if row is None:
        print("Skipped: the charger is offline")
        return
    old = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = [line for line in f.read().splitlines()[1:] if line]
    new = merge(old, row)
    if new == old:
        print("Skipped: this reading is already saved")
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join([HEADER, *new]) + "\n")
    print(f"Saved 1 reading, {len(new)} in the file")


if __name__ == "__main__":
    main(sys.argv[1])
