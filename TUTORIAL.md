# Tutorial

How to use the stat tracker, how it is built, and how to change it.
For a short overview, see the [README](README.md).

1. [The big picture](#1-the-big-picture)
2. [Run it with the simulated game](#2-run-it-with-the-simulated-game)
3. [Read the page](#3-read-the-page)
4. [Build and install the mod](#4-build-and-install-the-mod)
5. [How the code is structured](#5-how-the-code-is-structured)
6. [Follow one event from start to finish](#6-follow-one-event-from-start-to-finish)
7. [The snapshot format](#7-the-snapshot-format)
8. [How poison is shared](#8-how-poison-is-shared)
9. [Make a change](#9-make-a-change)
10. [Troubleshooting](#10-troubleshooting)

## 1. The big picture

The page can show a fake game or the real one:

```
 The page, fed by a fake game

 +--------------+  on_*()   +------------+   JSON   +------------+   SSE   +----------+
 | simulator.py | --------> | Aggregator | -------> | web server | ------> | web page |
 | (fake game)  |  events   | (stats.py) | snapshot | (/events)  |  push   | (browser)|
 +--------------+           +------------+          +------------+         +----------+


 The page, fed by the real game

 +--------------+   hooks   +------------+   text   +------------------+  lines  +-----------+
 | Slay the     | --------> | C# mod     | -------> | stat-tracker.log | ------> | bridge.py |
 | Spire 2      |  Harmony  | (mod/)     |          |                  |         |           |
 +--------------+           +------------+          +------------------+         +-----------+
                                       then, as above: Aggregator --> web server --> web page


 THE GOAL: the mod does everything, without Python

 +--------------+   hooks   +----------------------------+   SSE   +----------+
 | Slay the     | --------> | C# mod                     | ------> | web page |
 | Spire 2      |  Harmony  | (Aggregator + server in C#)|         | (as is)  |
 +--------------+           +----------------------------+         +----------+
```

To see the real game, install the mod (section 4), run `python3 tools/bridge.py` and open
<http://localhost:8765/>. Start it before or after the game: it catches up by itself.

## 2. Run it with the simulated game

You need Python 3, with nothing to install. The tests need Python 3.11 or newer.

```sh
python3 tools/simulator.py
```

Open <http://localhost:8765/>. A fake four-player game plays by itself, and the page updates live.
Press `Ctrl+C` in the terminal to stop.

| Option | Default | Effect |
|---|---|---|
| `--players 2` | 4 | Team size, from 1 to 4 |
| `--speed 0.1` | 0.4 | Seconds between events: lower is faster |
| `--port 9000` | 8765 | Use another port |
| `--seed 1` | random | Replay the same game every time |

To run the tests:

```sh
python3 -m unittest discover tests
```

## 3. Read the page

```
 +------------------------------------------------------------+
 | * Live - simulated data - ascension 4 - floor 2 - round 3  |  status
 | Show [This combat]  Stat [Damage dealt]  Details for [Alex]|  filters
 +------------------------------------------------------------+
 | Damage dealt, this combat                                  |
 |   Alex   ####################  62                          |  1. the meter,
 |   Robin  ##############        44                          |     best player first
 |   Sam    #########             28                          |
 +-----------------------------+------------------------------+
 | Damage dealt per round      | Alex: damage dealt by source |
 |      #                      |   Twin Strike  ########  30  |  2. over time (left)
 |   #  #  #                   |   Bash         ######    24  |  3. one player's
 |   1  2  3                   |   Strike       ##         8  |     sources (right)
 +-----------------------------+------------------------------+
 | All stats, this combat                                     |  4. every number
 +------------------------------------------------------------+
```

The three filters:

- **Show**: this combat, or the whole run. With the whole run, panel 2 has one column per combat
  instead of one per round.
- **Stat**: damage dealt, damage taken, block given or cards played. It changes panels 1, 2 and 3.
- **Details for**: the player shown in panel 3.

Hover a bar or a column, or reach it with `Tab`, to see the details.

What the numbers mean:

| Stat | Counts |
|---|---|
| Damage dealt | HP really lost by enemies, without blocked damage or overkill. Pets count for their owner. |
| Overkill | Damage beyond the enemy's last HP |
| Kills | Killing blows. A poison kill goes to the player with the largest share of the poison. |
| Damage taken | HP the player really lost |
| Damage blocked | Damage absorbed by the player's block |
| Block given | Block from the cards you played, whoever received it |
| Block to allies | The part of "block given" that went to teammates |
| Cards played | Number of cards played |

## 4. Build and install the mod

You need the .NET 9 SDK and the game.

```
  game folder                      this project                       game folder
 +--------------------+  copy   +------------------+  copy   +-----------------------+
 | data_sts2_*/       | ------> | tmp/             |         | mods/StatTracker/     |
 |   sts2.dll         |         |   sts2.dll       |         |   StatTracker.dll     |
 |   0Harmony.dll     |         |   0Harmony.dll   |         |   StatTracker.json    |
 |   GodotSharp.dll   |         |   GodotSharp.dll |         |                       |
 +--------------------+         +------------------+         +-----------------------+
                                         |                               ^
                                         | dotnet build                  |
                                         v                               |
                                +------------------------------+         |
                                | mod/bin/Release/net9.0/      | --------+
                                |   StatTracker.dll and .json  |
                                +------------------------------+
```

1. Copy `sts2.dll`, `0Harmony.dll` and `GodotSharp.dll` from the game's `data_sts2_*` folder into `tmp/`.
   They belong to the game: git ignores `tmp/`, so never commit them.
2. Build:

   ```sh
   dotnet build mod -c Release
   ```

   To read the DLLs from another folder, add `-p:GameDir=/path/to/folder`.
3. Copy `StatTracker.dll` and `StatTracker.json` from `mod/bin/Release/net9.0/` into
   `mods/StatTracker/` in the game folder.
4. Start the game and look for `[StatTracker] loaded` in `stat-tracker.log`, in the same
   folder as the game's `godot.log`. The file is emptied each time the game starts.

During a fight, this file gets lines like these (shape only, the names are examples):

```
[StatTracker] COMBAT START run=... ascension=0 floor=1 encounter=... players=IRONCLAD#1234
[StatTracker] TURN side=...
[StatTracker] CARD by=IRONCLAD#1234 card=STRIKE(owner IRONCLAD#1234) target=JAW_WORM@1 ...
[StatTracker] DAMAGE GIVEN from=IRONCLAD#1234 to=JAW_WORM@1 unblocked=6 blocked=0 overkill=0 ...
[StatTracker] COMBAT END
```

`#1234` is the last four digits of the player's id, and `@1` is the creature's id in the combat.
`-` means the game gave no value.

## 5. How the code is structured

```
 sts2-stat-tracker/
 |
 +-- tools/                 Python: the part that works today
 |   +-- simulator.py       fake game + web server
 |   +-- bridge.py          real game: reads the file written by the mod
 |   +-- stats.py           events -> stats -> JSON
 |
 +-- web/
 |   +-- index.html         the whole page: HTML, CSS and JavaScript
 |
 +-- mod/                   C#: the real mod
 |   +-- ModEntry.cs        start-up, logging, error safety
 |   +-- HookPatches.cs     one Harmony patch per game hook
 |   +-- Describe.cs        game objects -> short log text
 |   +-- StatTracker.csproj build settings
 |   +-- StatTracker.json   manifest read by the game
 |
 +-- tests/
 |   +-- test_stats.py      checks the counting rules
 |   +-- test_bridge.py     checks how the mod's lines are read
 |   +-- test_server.py     checks /, /stats and /events
 |   +-- mock_server.py     the real server, without the random game
 |
 +-- tmp/                   game DLLs (ignored by git)
```

Who uses what in Python:

```
 test_server.py --> mock_server.py --+--> simulator.py --> stats.py
                                     |                        ^
                                     +------------------------+
                                     |                        |
 test_stats.py ----------------------+------------------------+
```

`stats.py` depends on no other project file. It knows nothing about HTTP or the simulator,
which makes it easy to test and, later, to port to C#.

### Inside the Aggregator

Each number is added to three counters at once: the run, the current combat and the current round.

```
                      _add("1001", "damageDealt", 6, "Strike")
                                       |
              +------------------------+------------------------+
              v                        v                        v
        +-----------+           +--------------+         +---------------+
        | run       |           | combat       |         | round         |
        | totals    |           | totals       |         | (the last one)|
        +-----------+           +--------------+         +---------------+
        reset by                reset by                 reset by
        on_run_start            on_before_combat_start   on_round_start
```

Players are identified by **id**, never by character: two players can pick the same one.

### Inside the server

The game and the web server run in different threads. `Latest` sits between them and
holds only the newest snapshot.

```
  game thread                                    one thread per open page
 +-------------+  set()   +--------+  wait_after()   +-------------------+
 | play_run()  | -------> | Latest | --------------> | GET /events       | --> browser 1
 +-------------+          +--------+ -------+        +-------------------+
                                            |        +-------------------+
                                            +------> | GET /events       | --> browser 2
                                                     +-------------------+
```

| URL | Returns |
|---|---|
| `/` | The page |
| `/stats` | The latest snapshot, once. Handy for debugging. |
| `/events` | A live stream of snapshots (Server-Sent Events) |

Every message is a **full** snapshot, not a difference. A page opened mid-fight, or one that
missed a message, is correct again at the next one.

### Inside the page

```
 /events --> connect() --> snapshot --> schedule() --> render() --> 4 panels
                                            ^
                                            |
                          a filter changes -+
```

`render()` redraws everything from the latest snapshot and the filters.
`schedule()` limits it to one redraw per screen frame.

### Inside the mod

```
 game calls Hook.AfterCardPlayed(...)
        |
        v
 CardPlayedPatch.Prefix()     HookPatches.cs   runs just before the game's own code
        |
        v
 Describe.Card(), ...         Describe.cs      turns game objects into text
        |
        v
 ModEntry.Safely()            ModEntry.cs      catches errors, so a bug cannot reach the game
        |
        v
 stat-tracker.log
```

This is how `bridge.py` connects the hooks to the Python side:

| Game hook (patched in `HookPatches.cs`) | Method in `stats.py` |
|---|---|
| `BeforeCombatStart`, when the run's seed changes | `on_run_start` |
| `BeforeCombatStart` | `on_before_combat_start` |
| `AfterSideTurnStart` | `on_round_start` |
| `AfterCardPlayed` | `on_after_card_played` |
| `AfterDamageGiven`, on an enemy | `on_after_damage_given` |
| `AfterDamageGiven`, on a player | `on_after_damage_received` |
| `AfterDamageReceived` | not used: the game skips it for killing blows |
| `AfterBlockGained` | `on_after_block_gained` |
| `AfterPowerAmountChanged` | `on_poison_applied` (poison only) |
| `AfterCombatEnd` | `on_after_combat_end` |

## 6. Follow one event from start to finish

Alex (id `1001`) plays Strike on an enemy that has 4 HP left. Strike deals 6.

```
 simulator.py    on_after_card_played("1001", "Strike")
      |          on_after_damage_given("1001", "Strike", "Jaw Worm",
      |                                unblocked=4, overkill=2, killed=True)
      v
 stats.py        cardsPlayed +1, damageDealt +4, overkill +2, kills +1
      |          (in the run, the combat and the round)
      v
 simulator.py    step(): snapshot() -> JSON -> Latest.set()
      |
      v
 /events         data: {"version": 2, "source": "simulator", ...}
      |
      v
 index.html      Alex's bar grows by 4
```

## 7. The snapshot format

`Aggregator.snapshot()` builds the JSON that the page reads. It is the contract between the two:
if the mod sends the same JSON one day, the page will not need to change.

```
 snapshot
 +-- version            2 (increase it on breaking changes)
 +-- source             "simulator" or "game"
 +-- run                null before the first run
 |   +-- players        [ {id, name, character}, ... ] in lobby order
 |   +-- ascension
 |   +-- totals         player id -> stats, with sources
 +-- combat             the current (or last) combat, or null
 |   +-- floor, encounter
 |   +-- won            null while fighting, then true or false
 |   +-- totals         player id -> stats, with sources
 |   +-- rounds         [ player id -> stats, ... ]
 +-- combats            every combat of the run, without rounds or sources
     +-- floor, encounter, won
     +-- totals         player id -> stats
```

The stats of one player, with sources:

```json
{
  "damageDealt": 14, "damageTaken": 3, "blockGiven": 5, "cardsPlayed": 3,
  "damageBlocked": 4, "overkill": 0, "blockToAllies": 0, "kills": 0,
  "sources": {
    "damageDealt": { "Strike": 6, "Bash": 8 },
    "damageTaken": { "Jaw Worm": 3 },
    "blockGiven": { "Defend": 5 },
    "cardsPlayed": { "Strike": 1, "Bash": 1, "Defend": 1 }
  }
}
```

To see a real one while the simulator runs:

```sh
curl -s http://localhost:8765/stats | python3 -m json.tool
```

## 8. How poison is shared

Poison sits on the enemy, so the game does not say whose it is. The Aggregator remembers how many
stacks each player applied, and shares each tick in proportion.

```
 Sam applies 6, Charlie applies 3          enemy has 9 poison

 tick 1: 9 damage    Sam     ######  6
                     Charlie ###     3
                                           one stack is gone: 8 left
                                           shares are now 5.33 and 2.67
 tick 2: 8 damage    Sam     #####   5
                     Charlie ###     3
```

`split_by_share()` rounds the parts so that they always add up to the full damage.

## 9. Make a change

**Change the look.** Edit `web/index.html` and reload the page. There is no build step, and
the simulator does not need a restart.

**Add a fake card.** Add a line to `CARDS` in `tools/simulator.py`, then restart it:

```python
# (name, damage, block, poison, target of the block)
("Iron Wave", 5, 5, 0, "self"),
```

**Add a stat.** For example, a count of the cards drawn:

```
 1. stats.py       add the name to the totals in Stats.__init__
        |
        v
 2. stats.py       add an on_* method that calls self._add(player, "cardsDrawn", n)
        |
        v
 3. simulator.py   call that method in play_run()
        |
        v
 4. index.html     add it to TABLE_COLUMNS: it appears in the table
        |
        v
 5. tests/         add a test in test_stats.py
```

To also offer it in the **Stat** filter, add it to `METRICS` in both `stats.py` and `index.html`,
and pass a source name to `_add()`. Panel 3 needs the sources, and a test checks that they add up
to the total.

**Log another game hook.** Copy a patch in `mod/HookPatches.cs` and change the hook. Harmony matches
parameters by name, so spell them exactly as the game does.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` | Another program uses the port, perhaps a second simulator. Stop it or use `--port 9000`. |
| The page says "Not connected, retrying" | The simulator is stopped. Start it again and the page reconnects by itself. |
| Tests fail with `no attribute 'enterContext'` | Use Python 3.11 or newer. |
| The build cannot find `MegaCrit` or `HarmonyLib` | `sts2.dll`, `0Harmony.dll` or `GodotSharp.dll` is missing from `tmp/`. |
| No `stat-tracker.log` | Check that both files are in `mods/StatTracker/`, then search `godot.log` for `StatTracker`. |
| The page shows a fake game | You started `simulator.py`: stop it and start `bridge.py`. |
| The page says "waiting for a combat" | Normal until the first fight after the game starts. |
