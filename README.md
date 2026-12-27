# sts2-stat-tracker

A co-op stat meter for Slay the Spire 2: who dealt, took, blocked and played what.
A personal project to learn how to mod the game.

**Status:** the web page works with a simulated game, or with the real one through `tools/bridge.py`,
which reads the file written by the mod. The bridge has not been checked against a real fight yet.

## Try it

Needs Python 3 and nothing else.

```sh
python3 tools/simulator.py          # then open http://localhost:8765/
python3 -m unittest discover tests  # run the tests
```

`--players 2` changes the team size, `--speed 0.1` plays faster, `--seed 1` replays the same game.

## Build the mod

Needs the .NET 9 SDK, plus `sts2.dll`, `0Harmony.dll` and `GodotSharp.dll` copied from the game's `data_sts2_*` folder
into `tmp/` (ignored by git: never commit them).

```sh
dotnet build mod -c Release
```

Copy `StatTracker.dll` and `StatTracker.json` from `mod/bin/Release/net9.0/` into `mods/StatTracker/`
in the game folder. It writes to `stat-tracker.log`, next to the game's `godot.log`.

## See the real game on the page

```sh
python3 tools/bridge.py             # then open http://localhost:8765/ and play
```

`--log PATH` reads another file.

## How it fits together

```
simulator, or mod ──► stat-tracker.log ──► bridge ──► Aggregator ──► snapshot (JSON) ──► /events ──► web page
```

| File | Role |
|---|---|
| `tools/simulator.py` | Pretends to be the game, and serves the page. |
| `tools/bridge.py` | Reads the file written by the mod, and serves the same page with the real game. |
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
