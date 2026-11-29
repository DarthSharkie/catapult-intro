# Network ownership

The owner of an unanchored part is the machine that simulates its physics. See also [physics](physics.md).

## How ownership is assigned

**Documented** ([network ownership](https://create.roblox.com/docs/physics/network-ownership)):

- The server owns parts by default. The engine can automatically hand an unanchored part to a client, based on the
  client's hardware and how close its character is.
- The server always owns anchored parts, and this cannot be changed.
- In a mechanism with no anchored parts, setting one assembly's owner sets it for the whole mechanism. Do not assume
  this for a mechanism that includes anchored parts.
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
