# Text chat

## Use TextChatService

**Documented:** Roblox
[announced](https://devforum.roblox.com/t/migrate-to-textchatservice-removing-support-for-legacy-chat-and-custom-chat-systems/3237100)
removal of legacy chat support, with migration to `TextChatService` required by 30 April 2025. Migration includes
setting `TextChatService.ChatVersion` to `Enum.ChatVersion.TextChatService`
([in-experience chat](https://create.roblox.com/docs/chat/in-experience-text-chat)).

## Old places may still be set to legacy chat

**Tested:**

- An older place, and a Rojo build that did not set the property, both had `ChatVersion` of `LegacyChatService`.
- The visible symptom was `GetCore: PlayerBlockedEvent has not been registered by the CoreScripts`, raised from
  `PlayerScripts.ChatScript.ChatMain`.
- Set `ChatVersion` in the Rojo project's `$properties` for builds. Live sync did not apply it to an open place, so
  also set it in Studio.

```json
"TextChatService": {
  "$className": "TextChatService",
  "$properties": { "ChatVersion": "TextChatService" }
}
```
