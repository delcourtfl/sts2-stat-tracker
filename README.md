# sts2-stat-tracker

A co-op stat meter for Slay the Spire 2: who dealt, took, blocked and played what.
A personal project to learn how to mod the game.

**Status:** the web page works with a simulated game. The mod is a first
version that only writes game events to the log; it does not feed the page yet.

## Try it

Needs Python 3 and nothing else.

```sh
python3 tools/simulator.py          # then open http://localhost:8765/
python3 -m unittest discover tests  # run the tests
```

`--players 2` changes the team size, `--speed 0.1` plays faster, `--seed 1` replays the same game.

## Build the mod

Needs the .NET 9 SDK, plus `sts2.dll` and `0Harmony.dll` copied from the game's `data_sts2_*` folder
into `tmp/` (ignored by git: never commit them).

```sh
dotnet build mod -c Release
```

Copy `StatTracker.dll` and `StatTracker.json` from `mod/bin/Release/net9.0/` into `mods/StatTracker/`
in the game folder. Its lines in the game log start with `[StatTracker]`.

## How it fits together

```
game events ──► Aggregator ──► snapshot (JSON) ──► /events ──► web page
```

| File | Role |
|---|---|
| `tools/simulator.py` | Pretends to be the game, and serves the page. The mod will replace it. |
| `tools/stats.py` | Turns events into per-player stats, and defines the JSON format. To be ported to C#. |
| `mod/` | The C# mod. `HookPatches.cs` has one patch per game hook. |
| `web/index.html` | The page. No build step: edit it and reload. |

The `on_*` methods in `stats.py` stand in for the game hooks the mod will patch
(`Hook.AfterDamageGiven`, `Hook.AfterCardPlayed`...).

## Counting rules

- **Damage dealt** is HP really lost by enemies: blocked damage and overkill are not included.
- **Pets** count for their owner.
- **Poison** is shared between players according to the stacks each one applied.
- **Block given** counts for whoever played the card, even when it protects a teammate.
