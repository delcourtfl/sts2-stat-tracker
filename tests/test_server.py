"""Run with: python3 -m unittest discover tests"""
import json
import unittest

from mock_server import MockServer
from simulator import INDEX, PLAYERS

A = PLAYERS[0]["id"]


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server = self.enterContext(MockServer())
        self.agg = self.server.agg
        self.agg.on_run_start(PLAYERS, ascension=0)
        self.agg.on_before_combat_start(1, "Jaw Worm")
        self.agg.on_round_start()
        self.server.publish()

    def hit(self, amount):
        self.agg.on_after_damage_given(A, "Strike", "worm", amount)
        self.server.publish()

    @staticmethod
    def damage(snapshot):
        return snapshot["combat"]["totals"][A]["damageDealt"]

    def test_page_is_served(self):
        status, content_type, body = self.server.get("/")
        self.assertEqual((status, content_type), (200, "text/html; charset=utf-8"))
        self.assertEqual(body, INDEX.read_text(encoding="utf-8"))

    def test_stats_returns_the_latest_snapshot(self):
        self.hit(6)
        status, content_type, body = self.server.get("/stats?x=1")
        self.assertEqual((status, content_type), (200, "application/json"))
        self.assertEqual(json.loads(body), self.agg.snapshot())

    def test_unknown_path_is_404(self):
        self.assertEqual(self.server.get("/nope")[0], 404)

    def test_events_sends_the_current_state_then_each_change(self):
        with self.server.events() as events:
            self.assertEqual(self.damage(next(events)), 0)
            self.hit(6)
            self.assertEqual(self.damage(next(events)), 6)
            self.hit(4)
            self.assertEqual(self.damage(next(events)), 10)

    def test_every_open_page_gets_the_update(self):
        with self.server.events() as one, self.server.events() as two:
            next(one), next(two)
            self.hit(6)
            self.assertEqual([self.damage(next(one)), self.damage(next(two))], [6, 6])

    def test_page_opened_mid_fight_catches_up(self):
        self.hit(6)
        with self.server.events() as events:
            self.assertEqual(self.damage(next(events)), 6)


if __name__ == "__main__":
    unittest.main()
