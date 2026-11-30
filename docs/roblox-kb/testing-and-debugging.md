# Testing and debugging

## Seeing errors

- If the debugger is set not to break on exceptions, watch the Output window or the logs.
- **Tested** on Windows: Studio logs are in `%LOCALAPPDATA%\Roblox\logs`. Lines tagged `FLog::CreatorOutput`,
  `FLog::CreatorWarning` and `FLog::CreatorError` are developer-facing output.
- An absence of errors is not evidence that physics or events behaved. Log the state you care about.

## Experiments

**Advice**, learned from several fixes that failed because they rested on theory:

1. Reproduce the fault from a script, so trials do not depend on manual play.
2. Change one variable per trial. Check what else the change affects: moving one part to a different network owner also
   changes its relationship with every part it touches.
3. Repeat trials. Single results mislead.
4. Include a control that reproduces the original failure.
5. State what each outcome would mean before running.
6. Accept a fix when disabling it brings the failure back.
7. Check that the measurement itself worked. A script that never triggered the action looks like a failed fix.
8. Start controls from untouched state. A control run on a rig that an earlier trial altered, for example in
   [network ownership](network-ownership.md#welding-and-ownership), is not a control.
9. When early trials pass and later ones fail, look for state that changes late or carries over between trials, before
   theorising about timing.

## Test design for physics

- Let bodies rest for several seconds before acting on them. Acting immediately after spawning can pass while the
  mechanism is broken (see [physics](physics.md)).
- Cover each variant that differs physically, such as materials and power levels.
- Log the network owner of every participating part in every trial, and assert it in smoke tests. Outcomes alone can
  pass by luck before ownership changes.
- Measure a throw's direction soon after release. Measured at the farthest point, bounces off the ground looked like
  aiming error.
- Place test rigs over terrain or a floor, or objects fall out of the world.
- Keep a smoke test for each important mechanism in the repository.

## Layers

| Layer | Tool | Catches |
| --- | --- | --- |
| Static | StyLua, Selene, luau-lsp analysis | Style, lint, types, deprecations |
| Build | `rojo build`, Lune inspection | Missing instances, wrong properties |
| Logic | Lune with mocked services | State handling, event lifetimes |
| Engine, server | Playtest scripts | Physics, gameplay code |
| Engine, client | Manual or driven play | Input, prompts, interface, feel |
