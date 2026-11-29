# Players and interaction

## Joining and spawning

- **Advice:** per-player setup often yields, for example while loading data. The player may leave meanwhile, so check
  `player.Parent == Players` afterwards, and make cleanup safe against partial setup.
- **Advice:** create a player's spawn point before setting `RespawnLocation` and calling `LoadCharacterAsync`.
- **Tested:** `RespawnLocation` with `LoadCharacterAsync` spawned a character at a per-player spawn and respawned it
  after death.

## Proximity prompts

- **Advice:** a prompt on a shared server object is usable by every player. Where an object has an owner, compare the
  player passed to `Triggered` with the owner on the server. Others still see the prompt. Rejection of a non-owner has
  not been tested with two players.
- **Documented** ([proximity prompts](https://create.roblox.com/docs/ui/proximity-prompts)): with a non-zero
  `HoldDuration` the action fires only after the hold. `Exclusivity` controls which of several nearby prompts show.
- **Tested:** a client script can drive a prompt with `InputHoldBegin` and `InputHoldEnd`; the hold must last longer
  than `HoldDuration`. Prompts did not respond while the client was not rendering.

## Drag detectors

- **Documented** ([`DragDetector`](https://create.roblox.com/docs/reference/engine/classes/DragDetector)): the default
  permission policy lets everyone drag. To restrict it, set `PermissionPolicy` to `Scriptable` and register a function
  with `SetPermissionPolicyFunction` that returns whether the player may drag.

```lua
detector.PermissionPolicy = Enum.DragDetectorPermissionPolicy.Scriptable
detector:SetPermissionPolicyFunction(function(player: Player)
    return player == owner
end)
```

**Unverified:** this was applied, but dragging as owner and non-owner was never checked.
