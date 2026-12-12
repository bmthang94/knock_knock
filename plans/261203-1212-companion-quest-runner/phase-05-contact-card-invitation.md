---
title: "Phase 5: Contact-card invitation"
status: in-progress
priority: P1
effort: 10h
dependencies: [2]
---

# Phase 5: Contact-card invitation

## Goal

From any ordinary world, or from an already-open companion world, the quest
core opens Knock Knock, verifies the current tab, scans the contact cards from
top to bottom, selects the matching `[待办]` (To-do) card, reads the card,
clicks `开始邀约同行` (Start inviting companion), verifies the confirmation
dialogue, and returns the game to the companion world. The quest core does not
call `Transport` and does not read or gate on `剩余邀约` (Remaining
invitations).

## Current evidence and required boundary

- `knock_knock_mac/quest/invite.py` and `tests/test_quest_invite.py` already
  cover Type B contact-card selection, progress locks, gated clicks, and
  message-tab switching. Live evidence exists for part of the Type B path, but
  not for every initial popup, group tab, or obscured view.
- The current tab switch allows at most two clicks and requires two fresh
  positive message-card observations. A group or unknown view after a switch
  stops safely. An initial non-Contacts/non-Message view or a popup that leaves
  background rows visible must be classified before rows are trusted; an empty
  scan is not proof of `no_pending_card`.
- The legacy one-shot flow still owns its transport and remaining-invitation
  counter. Reworking or joining that flow is outside this phase.
- Scrolling is not verified on macOS. The implementation may scan the visible
  page only; if the target could be below the viewport it must report
  `list_truncated` or `list_scroll_unverified`, never infer that no card exists.
- A Done preview is positive evidence only when the person, full card title,
  and verified occurrence agree. A truncated, missing, or partially visible
  history preview is inconclusive and must retain the lock. Bounded history
  matching must use overlapping observations and a stable person/card identity;
  title, date change, or absence of a preview alone cannot create a new
  occurrence or close an old one.

## Design constraints

- Reuse `trust/chat_list.parse_chat_rows`, `TODO_MARKERS`/`DONE_MARKERS`,
  `trust/list_scan.scan_list`, `trust/textnorm`, and
  `decisions.verify_invite_target`. Do not reuse `_read_agent_rows`,
  `_back_to_contact_list`, `_scroll_list_to_top`, or `_read_remain`.
- `invite.py` receives `QuestPorts` and an `in_knock_knock` callback. The Phase
  8 adapter connects `app._in_knock_knock`; this phase does not edit `app.py`.
- Classify the tab before reading rows. Stop with a distinct guarded result
  for a group tab, an obscuring popup, an unknown tab, or ambiguous identity.
  Only retry a tab switch when fresh evidence still positively identifies the
  Contacts tab. Do not treat `GROUP`, `UNKNOWN`, popup, or `list_truncated` as
  an empty list.
- Every input goes through `gated_click`; one click is followed by bounded,
  fresh-frame acknowledgement. A missing acknowledgement is
  `unacknowledged_click`, and the click is not repeated.
- The lock lifecycle is durable: write `mark_pending` atomically before the
  invitation click, transition to `IN_PROGRESS` only after the correct
  companion world is observed, and leave completion/closure to the runner and
  confirmation pass. `LockConflict` is `possible_prior_invite`; an unreadable
  store is `progress_unreadable`.

## Context: read / do not read

Read the Phase 2/3 contracts; `knock_knock_mac/quest/invite.py`,
`chat_list.py`, `list_scan.py`, and `textnorm.py`; the measured Knock Knock
coordinates in `docs/gameplay/knock-knock.md`; contact-card fixtures; and the
phase-05 report. Do not use unrelated `.od-test/` captures or edit `app.py`.

## Files

- Create or revise: `knock_knock_mac/quest/invite.py`.
- Create or revise: `tests/test_quest_invite.py`.

## Tasks

1. Implement `read_contact_rows(frame, ocr) -> list[ContactRow]` and
   `is_pending(row)`. Require `[待办]` for pending; `[已办]` and `[图片]` are
   not pending. Preserve top-to-bottom order and a bounded scan result that
   records whether the visible page is complete.
2. Before row parsing, identify Contacts, Message, group, popup, and unknown
   states. Refuse to read or act on group/unknown/obscured views. When the
   target may be outside the visible page, return `list_truncated` or
   `STOP('list_scroll_unverified')` rather than `no_pending_card`.
3. For Done rows, match the full normalized contact name and card title. Close
   only a verified occurrence with its own completion marker. A partial or
   missing history preview remains pending/inconclusive; it is not a negative
   result. Keep `observed_done`, `closed`, `already_closed`, `no_record`, and
   `close_conflict` distinct in the outcome and log.
4. `open_contacts()` and `select_row()` use `gated_click` and bounded fresh
   screen confirmation. A mismatch is `unexpected_screen`; being outside the
   legacy Video store is not itself a stop condition.
5. Implement `read_card(frame, ocr) -> CardInfo(title, has_start_button,
   partner_selected)`. Require the full profile title and the start button;
   otherwise return `card_mismatch`.
6. Implement `decide_confirm(text) -> CONFIRM | CANCEL | STOP`. Confirm only
   when the text matches `是否向<valid name>发出邀约同行？` and the name is in
   `full_names`. Text in the confirmation region matching `CONSUME_KEYWORDS`
   is `consume_text`; a name mismatch is `confirm_name_mismatch`; neither is
   clicked.
7. Before `开始邀约同行`, atomically write `mark_pending`. If a matching
   `(character_id, event_id)` is `INVITE_UNCONFIRMED`/`IN_PROGRESS`, or the
   progress file is unreadable, stop with `possible_prior_invite` or
   `progress_unreadable` and send no input.
8. After `确认`, wait for loading for at most 90 seconds. If a matching
   `arrival_intertitles` screen appears, click `》` exactly once using the
   gated OCR/template target. A wrong intertitle is `intertitle_mismatch`; a
   timeout is `timeout_loading`. Require `WORLD_COMPANION` for two stable
   frames before `mark_in_progress`.
9. On resume, an already-correct `WORLD_COMPANION`/`DIALOGUE` skips invitation.
   Another companion is `other_companion_active`. An unreadable or free-walk
   tracker has unknown identity and must not invite, navigate, or exit. Exit
   is allowed only with a matching `(character_id, event_id)` checkpoint and a
   name-matching exit dialog; otherwise return `companion_unknown`.
10. Keep intent logging at the Phase 7 wrapper boundary. Invitation, confirm,
    tab-switch navigation, and exit inputs must remain distinguishable so a
    restart cannot mistake navigation for a repeated invitation.

## Verification

Implemented/offline evidence is in `tests/test_quest_invite.py`, including
Nangong Yu/Lucia fixtures, Done without a record, closed locks, name/title
mismatch, progress errors, gated clicks, and Type B transitions. Retain the
existing text-only Nangong invitation replay when the invitation-box capture
is unavailable, and label its origin as text-only.

Required additions before this phase can be accepted:

- group tab on entry, group tab after a switch, popup obscuring rows, unknown
  tab, and stale background rows; each must produce zero input;
- partial, truncated, absent, repeated, and overlapping history previews;
  only a full person/title/occurrence match may close a lock;
- bounded scroll stall and incomplete coverage, with `list_truncated` distinct
  from `no_pending_card`;
- restart/crash around `mark_pending`, invitation click, loading, and
  `mark_in_progress`, with no duplicate invitation;
- `pytest -q tests/test_quest_invite.py`, then `pytest -q tests`, and
  `python scripts/validate_plugin.py --repo . --strict`.

## Acceptance

- [ ] Offline replay covers both characters to companion world without an
  extra click; live acceptance remains open for the missing invitation-box and
  popup/group cases.
- [ ] All negative and incomplete observations stop with the correct reason
  and never send confirmation.
- [ ] Quest core has no `Transport`, Video-store dependency, or remaining-
  invitation counter dependency.
- [ ] The lock lifecycle and occurrence-bound history rules are covered by
  tracked fixtures and restart tests.
