# Architecture

All **advice**: decisions that are cheaper to make at the start of a project.

- **Authority:** keep game state and rewards on the server. Treat every client request as untrusted and check
  ownership in each handler.
- **Physics ownership:** decide per mechanism which machine simulates it (see
  [network ownership](network-ownership.md)).
- **Player data:** design the schema, versioning and save policy before storing currency or unlocks (see
  [data stores](data-stores.md)).
- **Content as data:** describe items, upgrades and levels in definition tables that unlocks can refer to, instead of
  constants spread through modules.
- **Lifecycle:** give each system one place that creates and releases its instances, connections and tasks.
- **Types and tests:** adopt `--!strict` from the start, and keep pure logic apart from engine calls so Lune can test
  it.
- **Reproducible builds:** pin tool versions with Rokit and confirm that a fresh clone builds and runs.
- **After a long gap:** update tools, run static analysis for deprecations, and re-test physics and platform services
  before adding features.
