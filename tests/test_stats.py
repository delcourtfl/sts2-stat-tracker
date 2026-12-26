"""Run with: python3 -m unittest discover tests"""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from simulator import PLAYERS, play_run  # noqa: E402
from stats import METRICS, Aggregator, split_by_share  # noqa: E402

A, B = "1002", "1004"  # both play Silent


class StatsTest(unittest.TestCase):
    def setUp(self):
        self.agg = Aggregator()
        self.agg.on_run_start(PLAYERS, ascension=0)
        self.agg.on_before_combat_start(1, "Jaw Worm")
        self.agg.on_round_start()

    def combat(self, player):
        return self.agg.snapshot()["combat"]["totals"][player]

    def test_same_character_stays_separate(self):
        self.agg.on_after_damage_given(A, "Strike", "worm", 6)
        self.assertEqual(self.combat(A)["damageDealt"], 6)
        self.assertEqual(self.combat(B)["damageDealt"], 0)

    def test_poison_is_shared_by_stacks_applied(self):
        self.agg.on_poison_applied(A, "worm", 6)
        self.agg.on_poison_applied(B, "worm", 3)
        self.agg.on_after_damage_given(None, "Poison", "worm", 9)
        self.assertEqual(self.combat(A)["damageDealt"], 6)
        self.assertEqual(self.combat(B)["damageDealt"], 3)

    def test_split_never_loses_a_point(self):
        for amount in range(50):
            self.assertEqual(sum(split_by_share(amount, {"a": 1, "b": 1, "c": 5}).values()), amount)

    def test_block_on_teammate_is_credited_to_the_giver(self):
        self.agg.on_after_block_gained(A, B, "Shield", 8)
        self.assertEqual((self.combat(A)["blockGiven"], self.combat(A)["blockToAllies"]), (8, 8))
        self.assertEqual(self.combat(B)["blockGiven"], 0)

    def test_new_combat_resets_combat_but_not_run(self):
        self.agg.on_after_damage_given(A, "Strike", "worm", 6)
        self.agg.on_before_combat_start(2, "Cultist")
        self.assertEqual(self.combat(A)["damageDealt"], 0)
        self.assertEqual(self.agg.snapshot()["run"]["totals"][A]["damageDealt"], 6)

    def test_full_run_adds_up_everywhere(self):
        random.seed(1)
        agg = Aggregator()

        def check(pause=1):
            s = agg.snapshot()
            for p in PLAYERS:
                run = s["run"]["totals"][p["id"]]
                for m in METRICS:
                    self.assertEqual(run[m], sum(c["totals"][p["id"]][m] for c in s["combats"]))
                    self.assertEqual(run[m], sum(run["sources"][m].values()))
                    if s["combat"]:
                        self.assertEqual(s["combat"]["totals"][p["id"]][m],
                                         sum(r[p["id"]][m] for r in s["combat"]["rounds"]))

        play_run(agg, PLAYERS, check)
        self.assertEqual(len(agg.combats), 15)


if __name__ == "__main__":
    unittest.main()
