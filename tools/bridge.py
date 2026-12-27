#!/usr/bin/env python3
"""
Shows the real game on the web page: follows the file written by the mod and publishes the stats.

    python3 tools/bridge.py [--log PATH] [--port 8765]

Start it before or after the game. It reads the file from the start, so it catches up by itself.
"""
import argparse
import copy
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

from simulator import Latest, serve
from stats import Aggregator

TAG = "[StatTracker] "
PLAYER = re.compile(r"\w+#\d+")


def default_log():
    if sys.platform == "win32":
        base = Path(os.environ["APPDATA"])
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return base / "SlayTheSpire2" / "logs" / "stat-tracker.log"


def pretty(text):
    """TWIN_STRIKE(owner IRONCLAD#1) -> Twin Strike"""
    return re.split(r"[(@#]", text)[0].replace("_", " ").title()


def owner(text):
    """The player in a creature or card: themselves, the pet's owner or the card's owner. None for an enemy."""
    found = PLAYER.search(text)
    return found and found[0]


def is_player(text):
    return bool(PLAYER.fullmatch(text))


class Bridge:
    """Turns the mod's lines (see mod/HookPatches.cs) into calls to the Aggregator."""

    def __init__(self):
        self.agg = Aggregator(source="game")
        self.run = None            # seed of the current run
        self.fighting = False
        self.before_combat = None  # copy of the stats, to undo a fight that is restarted

    def feed(self, line):
        """Returns True if the line changed the stats."""
        _, tag, text = line.rstrip("\r\n").partition(TAG)
        fields = dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", text))
        if not tag:
            return False
        if text.startswith("COMBAT START") and "players" in fields:
            self.combat_start(fields)
        elif not self.fighting:
            return False
        elif text.startswith("COMBAT END"):  # the game only sends it for a victory
            self.agg.on_after_combat_end(won=True)
            self.fighting = False
        elif text.startswith("TURN") and fields["side"] == "Player":
            self.agg.on_round_start()
        elif text.startswith("CARD") and fields["play"].startswith("0/"):  # a replayed card counts once
            self.agg.on_after_card_played(fields["by"], pretty(fields["card"]))
        elif text.startswith("DAMAGE GIVEN"):  # DAMAGE RECEIVED is the same hit, but is missing when it kills
            self.damage(fields)
        elif text.startswith("BLOCK") and owner(fields["to"]):
            receiver, card = owner(fields["to"]), fields["card"]
            source = "Other" if card == "-" else pretty(card)
            self.agg.on_after_block_gained(owner(card) or receiver, receiver, source, number(fields["amount"]))
        elif text.startswith("POWER POISON_POWER") and not owner(fields["on"]):
            by, stacks = owner(fields["by"]) or owner(fields["card"]), number(fields["change"])
            if by and stacks > 0:  # the Aggregator already removes one stack per tick
                self.agg.on_poison_applied(by, fields["on"], stacks)
        else:
            return False
        return True

    def combat_start(self, fields):
        floor = int(fields["floor"])
        if fields["run"] != self.run:
            self.run = fields["run"]
            players = [dict(id=p, name=f"Player {i}", character=pretty(p))
                       for i, p in enumerate(fields["players"].split(","), 1)]
            self.agg.on_run_start(players, int(fields["ascension"]))
        elif self.fighting and self.agg.combats[-1]["floor"] == floor:
            self.agg = self.before_combat  # quit and continue: the game replays the fight from its start
        self.before_combat = copy.deepcopy(self.agg)
        self.agg.on_before_combat_start(floor, pretty(fields["encounter"]))
        self.fighting = True

    def damage(self, fields):
        dealer, target, card = fields["from"], fields["to"], fields["card"]
        lost, blocked, overkill = (number(fields[k]) for k in ("unblocked", "blocked", "overkill"))
        source = pretty(card if card != "-" else dealer) if (card, dealer) != ("-", "-") else "Other"
        if is_player(target):
            self.agg.on_after_damage_received(target, source, lost, blocked)
        elif owner(target):
            pass  # a pet was hit: its owner lost nothing
        elif player := owner(dealer) or owner(card):
            if card == "-" and is_player(dealer):
                source = "Other"  # a relic, a potion or a power: the game does not say which
            self.agg.on_after_damage_given(player, source, target, lost, overkill, fields["killed"] == "True")
        elif (dealer, card) == ("-", "-") and "Unblockable" in fields["props"]:
            # Poison has no dealer. If nobody poisoned this enemy, the Aggregator ignores the hit.
            self.agg.on_after_damage_given(None, "Poison", target, lost, overkill, fields["killed"] == "True")


def number(text):
    return int(float(text.replace(",", ".")))  # some languages write 5,0


def follow(path, pause=0.2):
    """Yield the lists of new lines, forever. Starts again when the game empties the file."""
    position, rest = 0, b""
    while True:
        try:
            with open(path, "rb") as file:
                if os.fstat(file.fileno()).st_size < position:
                    position, rest = 0, b""
                file.seek(position)
                data = file.read()
                position = file.tell()
        except OSError:  # not created yet
            data = b""
        *lines, rest = (rest + data).split(b"\n")  # the last line may be half written
        if lines:
            yield [line.decode("utf-8", "replace") for line in lines]
        time.sleep(pause)


def publish(path, bridge, latest):
    latest.set(json.dumps(bridge.agg.snapshot()))
    for lines in follow(path):
        changed = False
        for line in lines:
            try:
                changed |= bridge.feed(line)
            except (KeyError, ValueError) as error:  # one odd line must not stop the page
                print(f"Skipped: {line.strip()} ({error!r})", file=sys.stderr)
        if changed:
            latest.set(json.dumps(bridge.agg.snapshot()))


def main():
    ap = argparse.ArgumentParser(description="Show the real game on the stat meter page")
    ap.add_argument("--log", type=Path, default=default_log(), help="file written by the mod (default: %(default)s)")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    print(f"Reading {args.log}" + ("" if args.log.exists() else " (not there yet: waiting for the game)"))
    latest = Latest()
    threading.Thread(target=publish, args=(args.log, Bridge(), latest), daemon=True).start()
    serve(latest, args.port, "Bridge")


if __name__ == "__main__":
    main()
