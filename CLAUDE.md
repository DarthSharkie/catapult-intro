# Catapult

A Roblox multiplayer catapult game, managed with Rokit, Rojo, Selene, StyLua and Lune. Files are the source of truth.

Read [docs/engineering-notes.md](docs/engineering-notes.md) before changing physics, network ownership, data stores,
or testing through Studio.

## Checks

```sh
stylua --check src lune tests
selene src tests
rojo build -o catapult.rbxl
```

For changes to launching, also run `tests/launch_smoke.luau` in a Studio playtest (Server datamodel).

## Conventions

- The server owns physics for the catapult arm, projectiles and targets.
- Anything that pushes a resting part must wake it (`Projectile:Wake`).
- Script errors do not pause the debugger; check the Studio output or logs.
- Keep formatting-only changes in their own commits.
