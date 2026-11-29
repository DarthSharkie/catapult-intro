# Engineering notes

What we learned bringing this project up to date in November 2026, after a two year gap. Written to carry over to
later work on this game or a new one. Platform behaviour changes, so each claim says how it was established:
**tested** (reproduced in Studio), **documented** (Roblox's pages), or **inferred**.

## Physics: sleeping assemblies can block mechanisms

### Symptom

The catapult arm did not move when fired. The motor torque dropped to 0, the hinge and spring reported `Active`, the
spring was stretched, no script errored, and the arm angle did not change at all. It had worked in November 2024.

### Cause

A ball resting on the arm falls asleep and then holds the arm still, although the spring force is far larger than
the weight involved.

| Setup, motor released | Arm swung and ball flew | Status |
| --- | --- | --- |
| No ball loaded | Arm swings | tested |
| Server owns arm and ball, ball rested 3 s | Never (0 of 3, arm unmoved) | tested |
| Server owns arm and ball, released 0.15 s after spawning | 3 of 3 | tested |
| Player owns arm and ball, ball rested 3 s | Never (arm unmoved twice; once it swung and left the ball) | tested |
| Server owns arm, player owns ball | Arm swings | tested |

The likely mechanism (**inferred**): changing a constraint property wakes the arm, but the ball is a separate
assembly. Contact only wakes it if the other body is moving faster than 1 stud/s
([sleep system](https://create.roblox.com/docs/physics/sleep-system), **documented**), and an arm starting from rest
against a sleeping ball never gets there.

Why it changed (**inferred**, unproven): Roblox
[replaced the sleep system](https://devforum.roblox.com/t/improved-sleep-system-enhancing-accuracy-consistency-and-performance/3587885)
in 2025, with no opt-out from about 29 July 2025. The announcement says nothing about contacts or catapults.

### What wakes the pair

| Action at release | Server-owned ball | Player-owned ball |
| --- | --- | --- |
| Small `ApplyImpulse` on the ball, from the server | Works (12 of 12, all 8 materials) | Fails (0 of 3) |
| Change `CustomPhysicalProperties`, from the server | Works (3 of 3) | Works (3 of 3) |
| Small `ApplyImpulse` on the ball, from the owning client | Not applicable | Works (3 of 3) |
| Change `RootPriority` (on the documented wake list) | Fails (0 of 12) | Not tried |
| Large angular impulse on the arm | Fails | Not tried |
| Toggle the spring, or toggle or reverse the motor | Fails | Not tried |

All **tested**. Setting the arm's angular velocity directly also freed it. In one set of three server impulse trials
measured from the client, the ball appeared not to move in two; server-side measurements never showed this and it is
unexplained.

The fix is `Projectile:Wake()`, called from `Catapult:Launch`.

### General rule for new mechanisms

Anything that pushes on a resting body (launchers, lifts, conveyors, traps, doors) should wake that body explicitly,
and be tested after it has rested for several seconds. A test that releases immediately after spawning passes even
when the mechanism is broken.

## Network ownership

The current choice is **server ownership** of the arm, loaded ball and target blocks.

- The server can wake the ball itself with a plain impulse.
- The ball and everything it touches are simulated in one place.
- Clients cannot move blocks to inflate scores, which matters more with currency or unlocks.
- Cost: the owning player sees replicated motion, so latency may show. **Not measured**; Studio has no real latency.
- Server physics load grows with players (up to 480 target blocks at 8 players). **Not measured**.

Player ownership is workable if latency proves a problem: wake the ball by changing a physical property from the
server, or with an impulse from a `LocalScript`. It needs ownership assigned to arm, ball and blocks together.

Left on automatic ownership, parts go to the nearest player, so call `SetNetworkOwner` explicitly.

## Data stores

- `GetDataStore` logs an error in an unpublished place, even inside `pcall`. Check `game.GameId == 0` first.
- Never save a record that failed to load; a blank default would overwrite real data.
- Loading yields. Handle events that arrive before it finishes, and players who leave during it.
- In a published place with Studio API access enabled, playtests read and write the live store.
- Limits as of November 2026 (**documented**,
  [limits](https://create.roblox.com/docs/cloud-services/data-stores/error-codes-and-limits)): 4 MB per key; storage
  of 500 MB plus 1 MB per lifetime user; per-minute budgets of 300 + 40 per concurrent user for reads and
  300 + 20 per concurrent user for writes.

## Development workflow

| Task | Command |
| --- | --- |
| Install tools | `rokit install` |
| Live sync | `rojo serve` (port 2282), then connect the Studio plugin |
| Build a place | `rojo build -o catapult.rbxl` |
| Lint | `selene src tests` |
| Format | `stylua src lune tests` |
| Editor types for Lune | `lune setup` |

Things that caught us out:

- Git does not track empty directories. Rojo folders that must exist need a placeholder such as an empty
  `.gitignore`.
- Live sync did not apply `TextChatService.ChatVersion` to an open place. Set such properties in Studio and check
  that `rojo build` output has them too.
- A legacy `Script` in `ReplicatedStorage` does not run.
- A runtime error in a `require`d module cascades into "Requested module experienced an error". Read the first error.
- Exceptions do not stop in the debugger here, so watch the Output window or the Studio logs. Logs are in
  `%LOCALAPPDATA%\Roblox\logs`; lines tagged `FLog::Creator*` are script output.

## Studio MCP server

Studio [includes an MCP server](https://create.roblox.com/docs/studio/mcp). Turn it on in Assistant → … →
Manage MCP Servers. Registration that works from Claude Code in WSL:

```sh
claude mcp add Roblox_Studio -- cmd.exe /c 'cd /d %LOCALAPPDATA%\Roblox && .\mcp.bat'
```

- An empty tool list means the Studio toggle is off.
- `list_roblox_studios` can return nothing for about ten seconds after a client connects.
- `execute_luau` targets the Edit, Server or Client datamodel, and `start_stop_play` controls playtests.
- `execute_luau` can `require` game modules, so classes like `Catapult` can be driven directly.
- With the PC locked the client stops rendering and proximity prompts stop responding. Server-side tests still work.
- The launch prompt needs a one second hold.
- Measure server-owned physics on the server.
- Put test rigs over terrain, or projectiles fall out of the world.
- It can modify the open place. Edits to Rojo-managed content belong in the files.

### Testing

`tests/launch_smoke.luau` runs in a playtest's Server datamodel and fires every projectile after it has had time to
fall asleep. It passes with the fix and fails for all eight projectiles without it.

### Debugging approach

Several fixes failed here because they were based on theory. What worked was reproducing the fault from a script,
changing one thing per trial, repeating trials, and including a control. Check that a trial changes only one thing:
changing network owner also disturbs sleep state, which led to a wrong conclusion.

## Publishing

As of November 2026 (**documented**,
[publishing](https://create.roblox.com/docs/en-us/production/publishing/publish-experiences-and-places)): new games
are private. Releasing to ages 16+ needs an age check and the content questionnaire. Releasing to all ages also needs
2FA, an evaluation, and two consecutive months of Roblox Plus or Premium or a refundable 1,000 Robux per game.

## Before growing this into a larger game

Recommendations, whether this becomes a fuller catapult game or a tower defence or tycoon game.

- **Player data:** add a schema version, use `UpdateAsync`, retries, periodic saves and session locking before
  storing currency or unlocks. The current code does a single `GetAsync` and `SetAsync`.
- **Content as data:** materials, power levels and platforms are constants spread through modules. Move them into
  definition tables that unlocks can refer to.
- **Authority:** keep game state and rewards on the server and treat client requests as untrusted. Check ownership in
  each handler, as the catapult prompts do.
- **Lifecycle:** every connection and delayed task needs an owner that releases it on reset and on player exit.
- **Types and tests:** most modules are untyped. Adopting `--!strict` and Luau classes early is cheaper than later.
  Keep pure logic apart from engine calls so Lune can test it.

## Known gaps

- The completion UI is unfinished: a server script in the wrong place, and nothing limits launches or fires its events.
- Rejection of a non-owner at another player's catapult has not been tested with two players.
- `Projectile.new` computes the wrong material name if given a name already ending in `Ball`.
- `LeaderboardService` looks up `ShotsFired` and `BlocksDestroyed`, but creates `Fired` and `Destroyed`.
- `TargetPlatform:SelectPosition` still prints its collision result.
- Studio warns that asset 203785492 has the wrong type. No reference to it was found in the built place.
- Rojo `syncback` is untried; it may help keep models and terrain in source control.
