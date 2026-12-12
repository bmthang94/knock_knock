---
title: "Phase 10: Profile import/export (optional)"
status: deferred
priority: P2
effort: 4h
dependencies: [2, 8]
---

# Phase 10: Profile import/export (optional)

## Status

Deferred and optional. This phase does not block the v1 runner or live
verification. The runner uses the bundled JSON profiles and the validator owned by
`profile_loader.py` (historical reference unavailable on this branch). The
existing `quest_allow_imported` setting is a guarded seam, not evidence that an
import/export workflow exists; the app still has an import TODO.

Do not turn this phase into a prerequisite for Phase 9 or Phase 12. Re-open it
only when the owner explicitly chooses user-managed profiles as scope.

## Intended outcome when resumed

Provide a safe, user-data-directory import/export route without weakening the
Phase 2 schema or allowing an imported profile to run accidentally. The profile
schema and loader remain the executable owners; this phase records only the
security and product constraints that a future implementation must preserve.

## Constraints

- Validate before writing; use the existing standard-library validator and
  preserve the bundled-profile boundary.
- Derive the destination name from the validated `character_id` and `event_id`;
  reject path traversal, symlinks, oversized/deep input, duplicate keys,
  non-finite numbers, hidden/bidi control characters, URLs, commands, and
  unknown keys.
- Never overwrite a bundled profile. Writes must be atomic and failures must
  leave the previous file and evidence intact.
- An imported profile can run only when its character is allowed by
  `quest_character_ids` and `quest_allow_imported=True`; every result must carry
  an `imported_profile` warning.
- No credentials, private user data, or unredacted game captures belong in a
  profile file or its documentation.

## Deferred work

When authorized, add the user-facing route, export/import tests, and validator
coverage for the constraints above. Keep test ownership in the existing test
suite and link to it from the eventual implementation; do not duplicate the
full case inventory in this plan. Until then, leave this phase deferred and do
not claim import/export support in a live report.

## Acceptance criteria when resumed

- [ ] A valid profile can be exported and imported through the approved user
      data route without weakening validation.
- [ ] Invalid, unsafe, symlinked, bundled, and disallowed profiles fail closed
      without changing existing files.
- [ ] Imported execution is opt-in, identifiable in `RunResult`, and covered by
      focused tests plus the repository validator.
- [ ] Core v1 completion remains independent of this phase.
