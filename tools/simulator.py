#!/usr/bin/env python3
"""
Fake co-op game, to work on the web page without Slay the Spire 2.

    python3 tools/simulator.py [--players 1-4] [--speed 0.4] [--port 8765] [--seed 1]

It serves what the mod will serve later:
    GET /        the page (web/index.html)
    GET /stats   the latest snapshot, as JSON
    GET /events  a live stream of snapshots (Server-Sent Events)

Cards, numbers and enemies are made up; only the shape of the data matters.
"""
import argparse
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from stats import Aggregator

INDEX = Path(__file__).resolve().parent.parent / "web" / "index.html"

# Two Silents on purpose: the page must not mix up players who share a character.
PLAYERS = [
    dict(id="1001", name="Alex", character="Ironclad"),
    dict(id="1002", name="Sam", character="Silent"),
    dict(id="1003", name="Robin", character="Necrobinder"),
    dict(id="1004", name="Charlie", character="Silent"),
]
# (name, damage, block, poison, target of the block)
CARDS = {
    "Ironclad": [("Strike", 6, 0, 0, None), ("Bash", 8, 0, 0, None), ("Twin Strike", 10, 0, 0, None),
                 ("Defend", 0, 5, 0, "self"), ("Shield an ally", 0, 8, 0, "ally")],
    "Silent": [("Strike", 6, 0, 0, None), ("Deadly Poison", 0, 0, 5, None), ("Poisoned Stab", 6, 0, 3, None),
               ("Defend", 0, 5, 0, "self")],
    "Necrobinder": [("Strike", 6, 0, 0, None), ("Osty (pet)", 9, 0, 0, None), ("Defend", 0, 5, 0, "self")],
}
ENCOUNTERS = [["Jaw Worm"], ["Cultist A", "Cultist B"], ["Gremlin A", "Gremlin B", "Gremlin C"]]


def play_run(agg, players, step):
    """Play one run. `step()` is called after every event: it publishes the snapshot, then waits a bit."""
    agg.on_run_start(players, ascension=random.randint(0, 10))
    step()
    for floor in range(1, 16):
        names = random.choice(ENCOUNTERS)
        hp = {n: (30 + floor * 5) * len(players) // len(names) for n in names}
        poison = dict.fromkeys(names, 0)
        agg.on_before_combat_start(floor, " + ".join(names))

        def hit(player, source, target, amount):
            lost = min(amount, hp[target])
            hp[target] -= lost
            agg.on_after_damage_given(player, source, target, lost, amount - lost, killed=lost > 0 and hp[target] == 0)

        def alive():
            return [n for n in names if hp[n] > 0]

        while alive():
            agg.on_round_start()
            for _ in range(3):
                for p in players:
                    if not alive():
                        break
                    target = random.choice(alive())
                    card, dmg, block, stacks, who = random.choice(CARDS[p["character"]])
                    agg.on_after_card_played(p["id"], card)
                    if stacks:
                        poison[target] += stacks
                        agg.on_poison_applied(p["id"], target, stacks)
                    if dmg:
                        hit(p["id"], card, target, dmg)
                    if block:
                        allies = [a for a in players if a is not p] or [p]
                        receiver = random.choice(allies) if who == "ally" else p
                        agg.on_after_block_gained(p["id"], receiver["id"], card, block)
                    step()
            for enemy in alive():
                if poison[enemy]:
                    hit(None, "Poison", enemy, poison[enemy])
                    poison[enemy] -= 1
                    step()
            for enemy in alive():
                attack = random.randint(4, 12)
                blocked = random.randint(0, attack)
                agg.on_after_damage_received(random.choice(players)["id"], enemy, attack - blocked, blocked)
                step()
        agg.on_after_combat_end(won=True)
        step(pause=5)


class Latest:
    """Holds the newest snapshot and wakes up the /events connections when it changes."""

    def __init__(self):
        self.cond, self.number, self.json = threading.Condition(), 0, "{}"

    def set(self, text):
        with self.cond:
            self.number, self.json = self.number + 1, text
            self.cond.notify_all()

    def wait_after(self, number):
        with self.cond:
            self.cond.wait_for(lambda: self.number > number)
            return self.number, self.json


def make_handler(latest):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, content_type, body=b""):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                self.reply(200, "text/html; charset=utf-8", INDEX.read_bytes())
            elif path == "/stats":
                self.reply(200, "application/json", latest.json.encode())
            elif path == "/events":
                self.reply(200, "text/event-stream")
                number = 0
                try:
                    while True:
                        number, text = latest.wait_after(number)
                        self.wfile.write(f"data: {text}\n\n".encode())
                        self.wfile.flush()
                except OSError:
                    pass  # the page was closed
            else:
                self.reply(404, "text/plain", b"not found")

    return Handler


def serve(latest, port, name):
    """Serve the page until Ctrl+C."""
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(latest))
    server.daemon_threads = True
    print(f"{name} running on http://localhost:{port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def main():
    ap = argparse.ArgumentParser(description="Fake co-op game for the stat meter page")
    ap.add_argument("--players", type=int, default=4, choices=range(1, 5))
    ap.add_argument("--speed", type=float, default=0.4, help="seconds between events")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--seed", type=int, help="replay the same random game")
    args = ap.parse_args()
    random.seed(args.seed)

    agg, latest = Aggregator(source="simulator"), Latest()

    def step(pause=1):
        latest.set(json.dumps(agg.snapshot()))
        time.sleep(args.speed * pause)

    def play_forever():
        while True:
            play_run(agg, PLAYERS[:args.players], step)

    threading.Thread(target=play_forever, daemon=True).start()
    serve(latest, args.port, "Simulator")


if __name__ == "__main__":
    main()
