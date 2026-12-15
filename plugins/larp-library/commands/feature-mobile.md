---
description: "Add a new feature to the Flutter mobile app."
---

Add a new feature to the Flutter mobile app.

$ARGUMENTS — brief description of what to add (e.g. "show character status badge on messages screen")

## Steps

### 1. Read context first

Read in parallel:
- `docs/arch/arch-mobile.md` — file structure, services, caching, Message model, navigation flow
- If touching the messages screen: also `docs/arch/arch-messages-screen.md` — `_buildItems`, chain grouping, counters

### 2. Locate the right file

| What to add | File |
|---|---|
| App-wide routing, FAB, entry point | `mobile/lib/main.dart` |
| Theme, colors, text styles | `mobile/lib/app_theme.dart` |
| App version constant | `mobile/lib/constants.dart` |
| Auth login/logout | `mobile/lib/services/auth_service.dart` |
| Message fetch, cache, read/pin | `mobile/lib/services/message_service.dart` |
| Push notifications | `mobile/lib/services/notification_service.dart` |
| Bug report | `mobile/lib/services/bug_report_service.dart` |
| Messages list UI | `mobile/lib/screens/messages_screen.dart` |
| Login screen | `mobile/lib/screens/login_screen.dart` |
| QR scan | `mobile/lib/screens/qr_scan_screen.dart` |
| Server config (base URL) | `mobile/lib/services/server_config.dart` |

### 3. Message model changes — mandatory triple update

If you add or change a field on the `Message` model:

**Update ALL THREE places** in `mobile/lib/models/message.dart`:
1. `fromJson()` — parse the field from API response
2. `toJson()` — serialize for local cache (missing this breaks cache restore on restart)
3. `copyWith()` — used for immutable state updates

Skipping `toJson()` is the most common mistake — the app starts fine but loses data after restart.

### 4. Caching rules

- Message cache: `SharedPreferences`, key `messages_cache`, serialized via `toJson()`
- Attachment cache: key = attachment ID (not URL). Presigned S3 URLs expire in 1h; local file is permanent.
- Profile cache: `character_name`, `player_name`, `character_status` stored separately in SharedPreferences.
- Token cache: `access_token` + `refresh_token` in SharedPreferences.
- Cache invalidation: call `MessageService.clearCache()` when forcing a fresh fetch.

### 5. New asset (image, markdown file, etc.)

If adding a bundled asset:
1. Put the file in `mobile/assets/`
2. Add it to `mobile/pubspec.yaml` under `flutter: assets:` section
3. Load at runtime: `DefaultAssetBundle.of(context).loadString('assets/filename')`

### 6. Write tests — mandatory, run `/write-tests`

After the feature compiles, invoke:

```
/write-tests mobile <feature description>
```

The skill will find the right test file and follow the existing patterns.
Include tests in the **same commit** as the implementation.

Skip only if all of the following are true: pure visual change, no logic extracted, no model field added.
If any logic is in a testable pure function — write the test.

### 7. Verify before committing

```bash
cd mobile
flutter analyze
flutter test
```

Both must exit 0. `flutter analyze` catches type errors that the IDE sometimes misses.

### 8. Update arch docs and version

Run `/arch-check` before committing. Required:
- New file, service, or screen → `docs/arch/arch-mobile.md` (update file structure table)
- Changes to messages_screen.dart → also `docs/arch/arch-messages-screen.md`
- New/changed Message field → `docs/arch/arch-mobile.md` (model section)

Bump version in **both** files (same X.Y.Z value):
- `mobile/pubspec.yaml` → `version: X.Y.Z+build` (bump Z for fix, Y for feature, build+1)
- `mobile/lib/constants.dart` → `kAppVersion = 'X.Y.Z'`

These must always match — `constants.dart` is what shows in the UI; `pubspec.yaml` drives the app store build number.

Update `VERSIONS.md` history entry.
