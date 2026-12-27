"""Run with: python3 -m unittest discover tests"""
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from bridge import Bridge, follow, publish  # noqa: E402
from mock_server import MockServer  # noqa: E402

A, B = "SILENT#1", "NECROBINDER#22"
WORM = "JAW_WORM@3"


def start(run="SEED", floor=1):
    return f"COMBAT START run={run} ascension=4 floor={floor} encounter=JAW_WORM_WEAK players={A},{B}"


def hit(dealer, target, lost, card="-", blocked=0, overkill=0, killed=False, props="Move"):
    return (f"DAMAGE GIVEN from={dealer} to={target} unblocked={lost} blocked={blocked} overkill={overkill} "
            f"total={lost + blocked} hpNow=9 killed={killed} props={props} card={card}")


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.bridge = Bridge()
        self.feed(start(), "TURN side=Player")

    def feed(self, *lines):
        for line in lines:
            self.bridge.feed(f"[INFO] [StatTracker] {line}\n")

    def stats(self, player, scope="combat"):
        return self.bridge.agg.snapshot()[scope]["totals"][player]

    def test_run_info(self):
        s = self.bridge.agg.snapshot()
        self.assertEqual((s["source"], s["run"]["ascension"], s["combat"]["encounter"]), ("game", 4, "Jaw Worm Weak"))
        self.assertEqual(s["run"]["players"][1], dict(id=B, name="Player 2", character="Necrobinder"))

    def test_card_and_damage(self):
        card = f"TWIN_STRIKE(owner {A})"
        self.feed(f"CARD by={A} card={card} target={WORM} auto=False play=0/2",
                  f"CARD by={A} card={card} target={WORM} auto=False play=1/2",
                  hit(A, WORM, 4, card, blocked=1, overkill=2, killed=True),
                  hit(A, WORM, 4, card).replace("GIVEN", "RECEIVED"))
        s = self.stats(A)
        self.assertEqual([s[k] for k in ("cardsPlayed", "damageDealt", "overkill", "kills")], [1, 4, 2, 1])
        self.assertEqual(s["sources"]["damageDealt"], {"Twin Strike": 4})

    def test_pet_counts_for_its_owner_but_not_when_hit(self):
        osty = f"OSTY@5(pet of {B})"
        self.feed(hit(osty, WORM, 9), hit(WORM, osty, 7))
        self.assertEqual((self.stats(B)["damageDealt"], self.stats(B)["damageTaken"]), (9, 0))

    def test_damage_taken(self):
        self.feed(hit(WORM, A, 5, blocked=3))
        self.assertEqual((self.stats(A)["damageTaken"], self.stats(A)["damageBlocked"]), (5, 3))
        self.assertEqual(self.stats(A)["sources"]["damageTaken"], {"Jaw Worm": 5})

    def test_block(self):
        self.feed(f"BLOCK to={B} amount=8 props=Move card=SHIELD(owner {A})",
                  f"BLOCK to={B} amount=5,0 props=Unpowered card=-",
                  f"BLOCK to={WORM} amount=6 props=Move card=-")
        self.assertEqual((self.stats(A)["blockGiven"], self.stats(A)["blockToAllies"]), (8, 8))
        self.assertEqual((self.stats(B)["blockGiven"], self.stats(B)["blockToAllies"]), (5, 0))

    def test_poison_is_shared(self):
        self.feed(f"POWER POISON_POWER on={WORM} change=6 by={A} card=-",
                  f"POWER POISON_POWER on={WORM} change=3 by={B} card=-",
                  hit("-", WORM, 9, props="Unblockable, Unpowered"),
                  f"POWER POISON_POWER on={WORM} change=-1 by=- card=-",
                  hit("-", WORM, 8, props="Unblockable, Unpowered"))
        self.assertEqual((self.stats(A)["damageDealt"], self.stats(B)["damageDealt"]), (11, 6))

    def test_restarted_fight_is_not_counted_twice(self):
        self.feed(hit(A, WORM, 6), "COMBAT END", start(floor=2), hit(A, WORM, 5), start(floor=2), hit(A, WORM, 5))
        self.assertEqual(self.stats(A, "run")["damageDealt"], 11)
        self.assertEqual(len(self.bridge.agg.combats), 2)

    def test_new_run_resets(self):
        self.feed(hit(A, WORM, 6), start(run="OTHER"))
        self.assertEqual(self.stats(A, "run")["damageDealt"], 0)


class FollowTest(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "stat-tracker.log"

    def test_half_lines_and_emptied_file(self):
        self.path.write_bytes(b"one\ntw")
        batches = follow(self.path, pause=0)
        self.assertEqual(next(batches), ["one"])
        with open(self.path, "ab") as file:
            file.write(b"o\n")
        self.assertEqual(next(batches), ["two"])
        self.path.write_bytes(b"new\n")
        self.assertEqual(next(batches), ["new"])

    def test_from_file_to_page(self):
        with MockServer() as server, server.events() as events:
            bridge = Bridge()
            threading.Thread(target=publish, args=(self.path, bridge, server.latest), daemon=True).start()
            self.assertIsNone(next(events)["run"])
            lines = [start(), "TURN side=Player", hit(A, WORM, 6)]
            self.path.write_text("".join(f"[StatTracker] {line}\n" for line in lines))
            self.assertEqual(next(events)["combat"]["totals"][A]["damageDealt"], 6)


if __name__ == "__main__":
    unittest.main()
