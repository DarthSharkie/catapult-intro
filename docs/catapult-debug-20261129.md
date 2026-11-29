# Catapult debugging record, 29 November 2026

What happened while bringing the catapult game up to date after two years. General principles drawn from it are in the
[Roblox knowledge base](roblox-kb/README.md).

## Starting errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Nothing started: "You must publish this place" and "Requested module experienced an error" | `LeaderboardService` called `GetDataStore` in an unpublished place; `TargetPlatform` and `Server` require it | Check `game.GameId` before asking for the store |
| Fresh clone would fail in `SpawnPool.Init` | `ServerStorage/Dividers` was an untracked empty directory | Placeholder `.gitignore` |
| `GetCore: PlayerBlockedEvent` error | Legacy chat still enabled | `ChatVersion` in the project file; set by hand in the open place |

## The catapult would not launch

The arm did not move when fired. Motor torque dropped to 0, hinge and spring were `Active`, the spring was stretched,
and nothing errored. The same design (player owning arm and ball) worked in November 2024.

### Attempts

| Theory | Trial | Result |
| --- | --- | --- |
| Spring too weak | Fire at maximum power | No movement; by estimate the spring far outweighed gravity even at default power |
| Player-side simulation | Release five times, cumulatively changing owner, nudge and collisions | Moved once the server owned the arm |
| Ownership alone | Server owns arm and ball | No movement |
| Sleeping arm | Impulse on the arm at each torque change | No movement |
| Reproduction | Release through MCP with no ball loaded | Arm swung every time |
| Ball involvement | Vary the ball's owner and collision | Blocked only by a colliding ball with the same owner |

The early "server owns the arm" success was misleading. It moved the arm to the server but left the ball with the
player, and a pair with different owners does not block.

### Results by setup

| Setup, motor released | Outcome |
| --- | --- |
| No ball | Arm swings |
| Server owns arm and ball, rested 3 s | Stuck (0 of 3) |
| Server owns arm and ball, released after 0.15 s | Launched (3 of 3) |
| Player owns arm and ball, rested 3 s | Stuck twice; once the arm swung without throwing the ball |
| Server owns arm, player owns ball | Arm swung (1 trial) |
| Server impulse on server-owned ball | Launched, 12 of 12 across 8 materials, measured on the server |

In one set of three server impulse trials measured from the client, the ball appeared not to move in two. This is
unexplained. See [physics](roblox-kb/physics.md) for the other wake methods tried.

### Fix

- `Projectile:Wake()` applies a small impulse, called from `Catapult:Launch`.
- The server owns the arm, loaded ball and target blocks, so it can wake the ball itself and clients cannot move
  blocks to raise scores. At 8 players that is up to 480 server-simulated blocks; load and latency are unmeasured.
- Player ownership remains possible: wake with a `CustomPhysicalProperties` change or a client-side impulse, and give
  arm, ball and blocks the same owner.

### Verification

`tests/launch_smoke.luau` passes for all 8 balls and fails for all 8 with `Wake` disabled. Four launches through the
real prompts passed before the PC was locked; the later formatting and despawn changes were tested server-side only.

## Other changes

- Saved stats are no longer overwritten after a failed load.
- Target platforms release their `Heartbeat` connection and pending reset.
- Only the owner can operate a catapult's prompts and drag detector.
- Balls are destroyed after 1.5 s below 2 studs/s, or after 30 s. They may rest on a platform, not just the ground.
  These values are expected to need tuning.
- Deprecated APIs, lighting properties, editor aliases and formatting were updated.

## Known gaps

- The completion UI is unfinished: a server script in the wrong place, and nothing limits launches or fires its events.
- `ChatVersion` must be set by hand in the open place.
- Non-owner rejection at prompts and the drag detector has not been tested with two players.
- `Projectile.new` computes the wrong material name if given a name already ending in `Ball`.
- `LeaderboardService` looks up `ShotsFired` and `BlocksDestroyed`, but creates `Fired` and `Destroyed`.
- `TargetPlatform:SelectPosition` still prints its collision result.
- Player data uses a single `GetAsync` and `SetAsync`.
- Studio warns that asset 203785492 has the wrong type. No reference to it was found in the built place.
- Most modules are untyped, and materials and power levels are constants in code.
