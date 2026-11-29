# Catapult

A Roblox multiplayer catapult game, managed with Rokit, Rojo, Selene, StyLua and Lune. Files are the source of truth.

## Knowledge

- [docs/roblox-kb/](docs/roblox-kb/README.md): general Roblox principles by subject, reusable in other projects. Read
  the relevant file before working on that subject, and add new general learnings there.
- [docs/catapult-debug-20261129.md](docs/catapult-debug-20261129.md): findings and known gaps specific to this game.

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
