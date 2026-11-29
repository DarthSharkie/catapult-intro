# Roblox knowledge base

General principles for building Roblox experiences, organised by subject or service. Nothing here depends on a
particular game, so the folder can be copied into another project.

| Topic | Covers |
| --- | --- |
| [Physics](physics.md) | Sleeping assemblies, waking them, mechanisms, removing loose objects |
| [Network ownership](network-ownership.md) | Who simulates a part, security, choosing an owner |
| [Scripting](scripting.md) | Script placement, errors, lifecycle, deprecated APIs |
| [Players and interaction](players-and-interaction.md) | Joining, spawning, proximity prompts, drag detectors |
| [Data stores](data-stores.md) | Safe loading and saving, unpublished places, limits |
| [Text chat](text-chat.md) | `TextChatService` and leftover legacy chat |
| [Lighting](lighting.md) | Replacement for `Lighting.Technology` |
| [Tooling](tooling.md) | Rokit, Rojo, Selene, StyLua, Lune, luau-lsp |
| [Studio MCP server](studio-mcp.md) | Setup and driving Studio from an assistant |
| [Testing and debugging](testing-and-debugging.md) | Reproducing faults, logs, trustworthy experiments |
| [Publishing](publishing.md) | Release requirements |
| [Architecture](architecture.md) | Decisions to make early in a new project |

## Evidence labels

Roblox changes underneath working code, so each claim says how far to trust it.

| Label | Meaning |
| --- | --- |
| **Tested** | Observed in Studio or with the tool named. Often one setup only |
| **Documented** | Stated by an official Roblox page or announcement |
| **Inferred** | The best explanation of observations or documents, not shown directly |
| **Advice** | Engineering judgment, not verified by experiment |
| **Unverified** | Applied or believed, behaviour never checked |

Unless noted otherwise, entries date from November 2026: Studio 0.748, Rojo 7.7.1, Selene 0.32.0, StyLua 2.6.0,
Lune 0.11.1.

## Adding to it

- Put each learning in the file for its subject. Add a file and a table row for a new subject.
- State the principle first, then the evidence and its limits.
- Label it, and date it if it differs from the baseline above.
- Keep game-specific detail in the project's own debugging records.
- Correct or delete entries that stop being true.
