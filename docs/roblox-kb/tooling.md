# Tooling

A file-based workflow: source files in Git are the truth, and Studio receives them.

| Task | Command |
| --- | --- |
| Install pinned tools | `rokit install` |
| Live sync | `rojo serve`, then connect the Studio plugin |
| Build a place | `rojo build -o game.rbxl` |
| Lint | `selene src` |
| Format check | `stylua --check src` |
| Editor types for Lune | `lune setup` |

## Rojo

- **Tested:** Git does not track empty directories. A folder that code expects will exist locally and be missing from
  a fresh clone. Add a placeholder such as an empty `.gitignore`.
- **Tested:** a misspelled property name in a model JSON file (`PaddingUp` for `PaddingTop`) built without any error.
  Inspect the built place if a property seems to have no effect.
- **Tested:** live sync could not apply every property (`ChatVersion`). Verify both the build and the open place.
- **Documented** ([changelog](https://github.com/rojo-rbx/rojo/blob/master/CHANGELOG.md)): 7.7 added
  `rojo syncback`, which writes a place file's contents back into the project. **Unverified** here.
- **Advice:** keep the CLI and Studio plugin versions matched.

## Inspecting places and models with Lune

**Tested.** `@lune/roblox` reads `.rbxl`, `.rbxm` and their XML forms without Studio, which is useful for checking
build output or binary assets.

```lua
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")

local game = roblox.deserializePlace(fs.readFile("game.rbxl"))
print(game:GetService("Lighting").LightingStyle)
```

Lune can also load a module with mocked services through `@lune/luau`, to test logic without the engine.

## Type checking and editor setup

- **Tested:** the luau-lsp VS Code extension includes a server binary with an `analyze` command. It needs the Roblox
  definitions file (the extension stores one), a Rojo sourcemap, and any `.luaurc`:

```sh
<server> analyze --definitions=@roblox=<globalTypes.d.luau> --sourcemap=sourcemap.json --base-luaurc=.luaurc src
```

- **Documented** (luau-lsp changelog, version 1.63): the `require.directoryAliases` editor setting was removed. Use
  `.luaurc` aliases, which `lune setup` writes for Lune's types.

## Formatting commits

**Advice:** commit formatting separately, with a checked-in `stylua.toml`. To confirm a commit is format-only, compare
the code tokens before and after. Comparing compiled bytecode is not reliable once lines move.
