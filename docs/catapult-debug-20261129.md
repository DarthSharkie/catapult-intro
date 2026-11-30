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

## The ball did not follow the aim

A loaded ball stayed where it was while the swivel turned. It was resting on the arm, asleep. It is now welded to the
arm until launch, so it cannot fall out however fast the catapult is turned. See
[physics](roblox-kb/physics.md#carrying-a-loose-body) for the comparison with waking it instead.

The first welded version threw only some balls: welding a ball with no set owner returned the arm to
[automatic ownership](roblox-kb/network-ownership.md#welding-and-ownership) and the player took it. Release timing,
settle delays and an unwelded control were all tried on arms in that state, so those results say nothing about them.
The server now reclaims the arm after welding and releasing, and the smoke test checks the owner.

The cup had a hole through its middle and a shallow dish. A replacement mesh with a 1.2 stud bowl curving to the rim
is applied in Studio ([asset notes](../assets/meshes/catapult-arm/README.md)). Throws are faster and flatter with it, and
the smoke test passes for all 8 balls.

## The ball lagged behind the arm on screen

With the physics launch, players saw the ball start after the arm, see
[network ownership](roblox-kb/network-ownership.md#what-the-player-sees-when-a-server-owned-weld-breaks). Client
simulation was rejected because throws must be accurate and resist cheating. Server Authority was considered and put
aside: it needs place-wide settings and the launch rewritten for prediction.

Throws are now planned instead of simulated (`ReplicatedStorage/ThrowPath`):

- The server plans the swing and flight from power, release angle and ball mass, then releases the real ball onto that
  path. Engine physics handles gravity, impacts and targets.
- Each client animates the arm on a motor and draws a stand-in ball. The real ball stays hidden.
- The physics hinge is removed at run time. The wake-up impulse and arm ownership handling are gone with it.
- Speed and elevation were fitted by eye to the old catapult with the new cup. Release angles above 90 now have an
  effect, which they did not before.
- Thrown balls ignore air resistance. The place never had it enabled.

### Impacts

The first version drew the stand-in about as late as the replicated ball, and handed over to that ball at impact.
Targets visibly reacted first: loose blocks started moving 0.03 to 0.12 s after the server hit, the ball replicated
about 0.21 s late. The server now sends the ball's state after each physics step, and the client draws from those
states, about 0.09 s behind. Over 8 throws the stand-in reached the blocks within 0.05 s of their starting to move.

Not tested with network latency, with a second player, on the real target platforms or through the ProximityPrompts.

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
