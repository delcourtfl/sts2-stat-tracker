"""
Turns raw game events into per-player stats.

This file knows nothing about HTTP or about the simulator. The C# mod will need the same logic, so keep it simple:
each `on_*` method is named after the game hook that will call it (MegaCrit.Sts2.Core.Hooks.Hook.*).

Every player is identified by an id (the game's Player.NetId), never by character name: two players can
pick the same character.
"""
from collections import defaultdict

METRICS = ("damageDealt", "damageTaken", "blockGiven", "cardsPlayed")


class Stats:
    """Counters for one player over some period (a round, a combat, or a run)."""

    def __init__(self):
        self.totals = dict.fromkeys(METRICS + ("damageBlocked", "overkill", "blockToAllies", "kills"), 0)
        self.sources = {m: defaultdict(int) for m in METRICS}  # metric -> card/power/enemy name -> amount

    def add(self, metric, amount, source=None):
        self.totals[metric] += amount
        if source and amount:
            self.sources[metric][source] += amount

    def to_json(self, with_sources=False):
        if not with_sources:
            return dict(self.totals)
        return {**self.totals, "sources": {m: dict(s) for m, s in self.sources.items()}}


def split_by_share(amount, shares):
    """Split an integer between keys in proportion to `shares`. The parts always add up to `amount`."""
    total = sum(shares.values())
    if total <= 0:
        return {}
    exact = {k: amount * v / total for k, v in shares.items()}
    parts = {k: int(x) for k, x in exact.items()}
    by_remainder = sorted(exact, key=lambda k: exact[k] - parts[k], reverse=True)
    for k in by_remainder[:amount - sum(parts.values())]:
        parts[k] += 1
    return parts


class Aggregator:
    def __init__(self, source="game"):
        self.source = source
        self.run = None
        self.combats = []
        self.poison = {}  # target id -> {player id: poison stacks still credited to that player}

    # ---- lifecycle ---------------------------------------------------------------

    def on_run_start(self, players, ascension):
        """players: list of {id, name, character}, in lobby order (the page uses the order to pick colours)."""
        self.run = dict(players=players, ascension=ascension, totals=self._new_stats(players))
        self.combats = []

    def on_before_combat_start(self, floor, encounter):
        self.poison = {}
        self.combats.append(dict(floor=floor, encounter=encounter, won=None,
                                 totals=self._new_stats(self.run["players"]), rounds=[]))

    def on_round_start(self):
        self.combats[-1]["rounds"].append(self._new_stats(self.run["players"]))

    def on_after_combat_end(self, won):
        self.combats[-1]["won"] = won

    # ---- actions -----------------------------------------------------------------

    def on_after_card_played(self, player, card):
        self._add(player, "cardsPlayed", 1, card)

    def on_after_damage_given(self, player, source, target, unblocked, overkill=0, killed=False):
        """
        player: who gets the credit. For a pet this is its owner. None for poison, which is shared out below.
        unblocked: HP really lost by the enemy, so neither blocked damage nor overkill inflates the meter.
        """
        if player is None and source == "Poison":
            self._poison_tick(target, unblocked, overkill, killed)
            return
        self._add(player, "damageDealt", unblocked, source)
        self._add(player, "overkill", overkill)
        self._add(player, "kills", int(killed))

    def on_after_damage_received(self, player, enemy, unblocked, blocked):
        self._add(player, "damageTaken", unblocked, enemy)
        self._add(player, "damageBlocked", blocked)

    def on_after_block_gained(self, giver, receiver, source, amount):
        """Block is credited to whoever played the card, so protecting a teammate counts for you."""
        self._add(giver, "blockGiven", amount, source)
        if giver != receiver:
            self._add(giver, "blockToAllies", amount)

    def on_poison_applied(self, player, target, stacks):
        shares = self.poison.setdefault(target, defaultdict(float))
        shares[player] += stacks

    def _poison_tick(self, target, unblocked, overkill, killed):
        """Poison belongs to the enemy, not to a player: share each tick by the stacks each player applied."""
        shares = self.poison.get(target, {})
        for player, part in split_by_share(unblocked, shares).items():
            self._add(player, "damageDealt", part, "Poison")
        for player, part in split_by_share(overkill, shares).items():
            self._add(player, "overkill", part)
        if killed and shares:
            self._add(max(shares, key=shares.get), "kills", 1)
        stacks = sum(shares.values())
        if stacks:  # one stack is gone after the tick: everyone's share shrinks in proportion
            for player in shares:
                shares[player] *= max(0, stacks - 1) / stacks

    # ---- output ------------------------------------------------------------------

    def snapshot(self):
        """The JSON contract read by web/index.html. Bump `version` on breaking changes."""
        if not self.run:
            return dict(version=2, source=self.source, run=None, combat=None, combats=[])
        current = self.combats[-1] if self.combats else None
        return dict(
            version=2,
            source=self.source,
            run=dict(players=self.run["players"], ascension=self.run["ascension"],
                     totals=self._json(self.run["totals"], True)),
            combat=current and dict(self._combat_info(current),
                                    totals=self._json(current["totals"], True),
                                    rounds=[self._json(r) for r in current["rounds"]]),
            combats=[dict(self._combat_info(c), totals=self._json(c["totals"])) for c in self.combats],
        )

    # ---- helpers -----------------------------------------------------------------

    @staticmethod
    def _new_stats(players):
        return {p["id"]: Stats() for p in players}

    def _add(self, player, metric, amount, source=None):
        combat = self.combats[-1]
        for stats in (self.run["totals"], combat["totals"], *combat["rounds"][-1:]):
            stats[player].add(metric, amount, source)

    @staticmethod
    def _combat_info(c):
        return dict(floor=c["floor"], encounter=c["encounter"], won=c["won"])

    @staticmethod
    def _json(stats, with_sources=False):
        return {pid: s.to_json(with_sources) for pid, s in stats.items()}
