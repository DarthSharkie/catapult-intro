# Scripting

## Where scripts run

**Documented** ([script locations](https://create.roblox.com/docs/scripting/locations)):

| Script | Runs in |
| --- | --- |
| `Script` with `RunContext` Legacy (default) | Server containers such as `ServerScriptService` and `Workspace` |
| `Script` with `RunContext` Server | Also `ReplicatedStorage`, which Roblox does not recommend |
| `Script` with `RunContext` Client | `ReplicatedStorage`, `StarterPlayerScripts`, `StarterCharacterScripts` |
| `LocalScript` | `StarterPlayerScripts`, `StarterCharacterScripts`, `StarterGui`, `StarterPack` |

A legacy `Script` in `ReplicatedStorage` therefore silently does nothing (**inferred** from those rules). Check the
placement of any script that appears never to run.

## Errors

- **Tested:** an error while a `ModuleScript` loads surfaces in each script that requires it as "Requested module
  experienced an error while loading". Find the first error; the rest are consequences.
- **Tested:** some engine errors are written to the output even when `pcall` catches them (`GetDataStore` in an
  unpublished place). If the noise matters, test the precondition instead of catching the failure.

## Lifecycle

**Advice:**

- Every event connection and delayed task needs an owner that releases it on reset, destroy and player exit. A new
  `Heartbeat` connection per reset accumulates quietly and fires actions several times.
- Store handles from `Connect` and `task.delay` so they can be disconnected or cancelled.
- A delayed task that calls the routine which cancels it should clear its own handle first.
- After any yield, check that the objects and players you were working with still exist.

## Deprecated APIs

| Deprecated | Replacement |
| --- | --- |
| `wait` | `task.wait` |
| `Player:LoadCharacter` | `Player:LoadCharacterAsync` |

**Tested:** luau-lsp analysis with current Roblox definitions reports these. Run it after any long gap (see
[tooling](tooling.md)).
