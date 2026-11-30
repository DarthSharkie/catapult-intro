# Network ownership

The owner of an unanchored part is the machine that simulates its physics. See also [physics](physics.md).

## How ownership is assigned

**Documented** ([network ownership](https://create.roblox.com/docs/physics/network-ownership)):

- The server owns parts by default. The engine can automatically hand an unanchored part to a client, based on the
  client's hardware and how close its character is.
- The server always owns anchored parts, and this cannot be changed.
- In a mechanism with no anchored parts, setting one assembly's owner sets it for the whole mechanism. Do not assume
  this for a mechanism that includes anchored parts.
- Anchoring a part and then unanchoring it can discard an owner you set: a lone assembly returns to automatic
  ownership.
- Ownership belongs to an assembly, tracked through its root part
  ([assemblies](https://create.roblox.com/docs/physics/assemblies)). Welds change which parts form an assembly.
- `SetNetworkOwner(player)` and `SetNetworkOwner(nil)` (server) are called on the server. The page advises using them
  sparingly, as they can cause jittery interactions for clients.
- Studio has a network owner visualisation overlay.

**Tested:** using the ownership API on an anchored part raises an error: "Network Ownership API cannot be called on
Anchored parts or parts welded to Anchored parts".

## Security

**Documented:** Roblox cannot verify physics simulated by a client. An exploiter can move parts they own, and can send
`Touched` events for them that the server did not see. Validate such events on the server.

**Advice:** keep anything that determines score, currency or progression under server ownership, or verify it
independently.

## Choosing an owner

**Advice:**

| Owner | Suits | Cost |
| --- | --- | --- |
| Server | Scored objects, shared mechanisms, anything cheats would pay off on | Players see replicated motion; server physics load |
| Player | Things one player steers directly, such as their vehicle | Exploitable; behaviour depends on that client |

- Set the owner explicitly where it matters. Automatic ownership can change as characters move.
- Give bodies that interact closely the same owner, which Roblox also advises for loose parts on a vehicle
  (**documented**). Then handle waking them, because a same-owner resting body can block a mechanism (see
  [physics](physics.md)).
- Latency cost of server ownership was not measured here. Studio solo play has no real latency.

## Waking across ownership

**Tested:** a server-side `ApplyImpulse` did not wake a player-owned sleeping body. An impulse from the owning client
did, as did changing `CustomPhysicalProperties` from the server.

## Welding and ownership

An owner you set can be lost when assemblies are joined. Check both sides.

**Tested** (29 November 2026, server): a hinge arm on an anchored base, and a loose ball near a player's character,
joined with a `WeldConstraint` and later separated. One trial per row, three for the first.

| Before welding | While welded | After destroying the weld |
| --- | --- | --- |
| Both set to the server | Server | Both still set to the server |
| Arm set to the server, ball automatic | Both automatic; the player owned them within 3 s | Both still automatic, player-owned |
| Ball set to the server, arm automatic | Both automatic, player-owned | Both still automatic, player-owned |
| As the second row, then `SetNetworkOwner(nil)` on the arm while welded | Both set to the server | Both still set to the server |

So in these trials the joined assembly was automatic if either side was, and the separated parts kept the joined
assembly's setting. To keep a mechanism on the server, set the owner on both parts before welding, or on the assembly
straight after. A newly spawned loose part is automatic until you set it.

Not tried: other joint types, mechanisms without an anchored part, and which side wins between two different players.

## Checking ownership

- **Tested:** `GetNetworkOwner()` can still return `nil` (server) in the same step as a weld that has already made the
  assembly automatic. The handover to the player showed up later. `GetNetworkOwnershipAuto()` reported it at once.
- **Advice:** for a part which must stay on the server, assert that `GetNetworkOwnershipAuto()` is false and
  `GetNetworkOwner()` is `nil`.
- **Tested** symptom of an arm and its payload having different owners: the first few launches worked, then the arm
  passed through the ball or stopped against it. No script errored.

## What the player sees when a server-owned weld breaks

**Tested** (29 November 2026, Studio solo playtest, client at about 15 frames per second, one material, 4 trials each).
A ball welded to a server-owned swinging arm was unwelded as the arm was released. The server moved them together, but
the client showed the ball starting 0.13 to 0.2 s after the arm and falling up to 11 studs behind before catching up.

| Setup at release | Client view of the first part of the swing |
| --- | --- |
| Unwelded at release, server-owned | Ball lags, as above |
| Unwelded 0.25 or 1 s earlier, server-owned | Uneven; ball and arm drift 3 to 14 studs apart |
| Never welded, server-owned | Better; 1 to 5 studs apart |
| Arm and ball owned by that player | Together to within about 1 stud; throws about 25% shorter |

Measure both sides: a mechanism that is correct on the server can look wrong to the player. These figures have not been
repeated at a normal frame rate or with network latency.

## Responsive and server-decided: plan, then draw

**Advice**, for projectiles which must be cheat-resistant and look immediate. The server computes the launch from its
own settings and releases a real server-owned body onto that path. Each client hides that body and draws a stand-in:
from the shared numbers at first, then from states the server sends through an `UnreliableRemoteEvent`, a short time
behind the shared clock (`Workspace:GetServerTimeNow`).

**Tested** (29 and 30 November 2026, Studio solo, 60 frames per second):

- With aerodynamics off, the server body stayed within 0.6 studs of the computed parabola before any collision.
- A fast replicated body ran about 0.2 s behind the server clock, but resting blocks it struck started moving only 0.03
  to 0.12 s behind. **Inferred:** replication delay differs between bodies. A projectile drawn to match its own replica
  therefore arrives after the targets react.
- Remote events took 0.024 s. Drawing from them that long plus 0.07 s behind put the stand-in at the targets within
  0.05 s of their starting to move (8 throws). Handing over to the replica at impact was not needed.
- Not tested with network latency or packet loss.
