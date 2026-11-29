# Data stores

## Unpublished places

**Tested:** in a place that has never been published, `DataStoreService:GetDataStore` fails, and Studio logs the error
even inside `pcall`. `game.GameId` is 0 there, so check it first and run with session-only data.

## Do not destroy data

**Advice:**

- Save a record only if it was loaded successfully. Substituting a blank default after a failed read, then saving it,
  wipes the player's data.
- Wrap every request in `pcall`.
- Loading yields. Handle gameplay events that arrive before it finishes.
- Before storing anything players would miss, add a schema version, `UpdateAsync`, retries with backoff, periodic
  saves, a `BindToClose` flush and session locking.

**Documented:** in a published place with Studio access to API services enabled, playtests use the live data stores.

## Limits

**Documented** as of November 2026
([error codes and limits](https://create.roblox.com/docs/cloud-services/data-stores/error-codes-and-limits)):

| Limit | Value |
| --- | --- |
| Data per key | 4 MB |
| Total storage | 500 MB + 1 MB per lifetime user |
| Reads per minute, per experience | 300 + 40 per concurrent user |
| Writes per minute, per experience | 300 + 20 per concurrent user |

`UpdateAsync` counts against both read and write budgets. A failed write does not guarantee that nothing was written.
