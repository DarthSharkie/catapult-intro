# Physics

See also [network ownership](network-ownership.md).

## Wake any resting body that a mechanism acts on

**Advice**, drawn from one tested mechanism. Launchers, lifts, doors, traps and conveyors that push on a loose,
resting body should wake it explicitly when they act.

**Tested:** a hinge arm driven by a spring did not move at all when its motor was released with a ball resting on it.
The spring force was far larger than the weight involved, no script errored, and the constraints reported `Active`.
With arm and ball under the same owner and the ball rested for seconds, the arm stayed put in 3 of 3 trials (server)
and 2 of 3 (player; in the third it swung without throwing the ball). It swung normally with no ball, or when released
within 0.15 s of the ball spawning. With the arm server-owned and the ball player-owned, it swung (one trial). A
later server-side test failed all 8 launches with the wake-up disabled and passed all 8 with it.

**Inferred:** the constraint property change wakes the mechanism, but the loose body is a separate assembly. A sleeping
body is only woken by a collision faster than 1 stud/s, and a mechanism starting from rest against it never reaches
that speed.

## Ways to wake a body

**Tested** on a ball resting on a mechanism, applied at the moment of release:

| Action | Server-owned body | Player-owned body |
| --- | --- | --- |
| Small `ApplyImpulse` on the body, from the server | Worked (12 of 12) | Failed (0 of 3) |
| Change `CustomPhysicalProperties`, from the server | Worked (3 of 3) | Worked (3 of 3) |
| Small `ApplyImpulse` on the body, from the owning client | Not applicable | Worked (3 of 3) |
| Change `RootPriority`, from the server | Failed (0 of 12) | Not tried |
| Large angular impulse on the mechanism instead | Failed | Not tried |
| Toggle a spring, or toggle or reverse a motor | Failed | Not tried |

An impulse of mass × 2 (a 2 studs/s change in speed) was enough:

```lua
body:ApplyImpulse(Vector3.yAxis * body.AssemblyMass * 2)
```

Wake the loose body, not only the mechanism.

## Documented wake conditions

**Documented** ([sleep system](https://create.roblox.com/docs/physics/sleep-system)). A sleeping assembly wakes when:

- an assembly moving faster than 1 stud/s collides with it;
- a physics property of one of its parts changes: `Anchored`, assembly velocities, `CanCollide`, `CanTouch`,
  `CustomPhysicalProperties`, `EnableFluidForces`, `Massless`, `RootPriority`;
- a non-zero impulse is applied to it;
- a constraint attached to it is created or has a property changed;
- relevant `Workspace` physics properties change, such as `Gravity` or `AirDensity`;
- a connected `Motor`'s `CurrentAngle` changes, a character is seated in a `VehicleSeat` in it, or it is within an
  explosion's blast radius.

Check behaviour rather than relying on the list: `RootPriority` did not wake the body in the tests above.

## Carrying a loose body

**Advice**, drawn from one tested mechanism. Weld a body to the part carrying it, and destroy the weld when it should
come free. Grouping or parenting parts only organises them; welds and joints are what make them move as one
(**documented**: [assemblies](https://create.roblox.com/docs/physics/assemblies)).

**Tested** (server-owned, 29 November 2026): a ball resting on an arm whose anchored base was rotated by setting its
`CFrame` was left behind in 3 of 3 trials. Applying the wake-up impulse on each `CFrame` change kept it aboard for a
60 degree turn in 2 s (2 of 2), but not for a 90 degree turn in 0.4 s (1 trial). With a `WeldConstraint` it stayed in
place in all three. The `CFrame` rotation stood in for a drag detector, which was not driven by these tests.

To throw the body, destroy the weld in the same step that releases the mechanism and wake the body. **Tested:** 8 of 8
launches, with both parts server-owned. Mind [ownership when welding](network-ownership.md#welding-and-ownership).

## Air resistance is off by default

**Documented** ([Workspace.FluidForces](https://create.roblox.com/docs/reference/engine/classes/Workspace)): parts
with `EnableFluidForces` feel aerodynamic force only when `Workspace.FluidForces` is `Experimental`, which is set in
Studio. The default disables it, whatever `AirDensity` is.

**Tested** (29 November 2026): in a place with the default setting, balls thrown at 150 and 300 studs/s landed in the
same places with `EnableFluidForces` on and off, within 0.4% horizontally of a parabola after 2 s.

## Engine updates can break working mechanisms

**Tested** that a mechanism which worked in November 2024 failed in November 2026. **Inferred** cause: Roblox
[replaced the sleep system](https://devforum.roblox.com/t/improved-sleep-system-enhancing-accuracy-consistency-and-performance/3587885)
in 2025, with no opt-out from about 29 July 2025 (**documented**). The announcement does not describe contact between
assemblies, so the link is unproven.

Re-test every physics mechanism after a long gap.

## Diagnosing a mechanism that will not move

**Advice.** Log over the first second or two: joint angle or position, assembly velocity, motor force or torque,
constraint `Active`, and network owner of each part involved. A body under a large unbalanced force with exactly zero
velocity is probably not being simulated, so suspect sleep. Studio's physics visualisation options include an
awake-parts view (**documented**).

Then remove one participant at a time: run without the loose body, with collisions disabled between the two, and
immediately after spawning it.

## Removing loose objects

Pattern (**tested** with launched balls): remove an object once it has been nearly still for a while, with a lifetime
cap as a fallback. This works wherever it comes to rest, including on platforms and structures, which a ground-contact
rule would miss.

```lua
local age, rest = 0, 0
-- Parent is lost if the part falls below Workspace.FallenPartsDestroyHeight
while part.Parent and age < MAX_LIFETIME and rest < REST_TIME do
    local elapsed = task.wait(POLL_INTERVAL)
    age += elapsed
    rest = if part.AssemblyLinearVelocity.Magnitude < REST_SPEED then rest + elapsed else 0
end
part:Destroy()
```

Starting values: 2 studs/s, 1.5 s rest, 30 s cap, 0.25 s polling. Limits: speed is sampled, so movement between
samples is missed, and spinning in place counts as still. A ground or surface contact rule can shorten the wait, but
should not replace this check.
