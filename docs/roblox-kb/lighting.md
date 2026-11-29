# Lighting

## Lighting.Technology is deprecated

**Documented** ([`Lighting`](https://create.roblox.com/docs/reference/engine/classes/Lighting)): `Technology` is
superseded by two properties.

| Property | Meaning |
| --- | --- |
| `LightingStyle` | Artistic intent: `Soft` or `Realistic` |
| `PrioritizeLightingQuality` | Prefer lighting quality over view distance when scaling down |

**Inferred:** `Technology = Voxel` was replaced here with `LightingStyle = Soft` and
`PrioritizeLightingQuality = false`. The built place carried those values; the appearance was not compared.
