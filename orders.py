"""Feeds the line from beads, the issue tracker in the app's repo.

Every ready issue becomes an order, and is marked in progress. When its traveler is finished at
the last station, the issue is closed. Run it beside ./up:   python3 orders.py
"""
import json, pathlib, subprocess, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
APP = (ROOT / json.loads((ROOT / "config.json").read_text())["app"]).resolve()
LINE = "http://127.0.0.1:7885"
LAST = "live"


def bd(*words):
    return subprocess.run(["bd", *words], cwd=APP, capture_output=True, text=True, check=True).stdout


def line(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(LINE + path, data=data)) as answer:
        return json.load(answer)


def once():
    travelers = {t["key"]: t for t in line("/travelers")}
    for issue in json.loads(bd("ready", "--json")):
        if issue["id"] not in travelers:
            note = f"{issue['title']}. {issue.get('description', '')}".strip()
            line("/travelers", {"kind": "feature", "key": issue["id"], "station": "orders", "note": note})
            bd("update", issue["id"], "-s", "in_progress")
            print(f"{issue['id']}: ordered")
    for issue in json.loads(bd("list", "--status", "in_progress", "--json")):
        traveler = travelers.get(issue["id"])
        if traveler and traveler["station"] == LAST and traveler["state"] == "finished":
            bd("close", issue["id"], "--reason", "Shipped by the line")
            print(f"{issue['id']}: closed")


if __name__ == "__main__":
    while True:
        once()
        time.sleep(10)
