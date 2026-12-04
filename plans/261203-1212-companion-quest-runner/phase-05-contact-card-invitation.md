---
title: "Phase 5: Contact-card invitation"
status: todo
priority: P1
effort: 10h
dependencies: [2]
---

# Phase 5: Contact-card invitation

## Goal

Trong quest core, từ world bình thường bất kỳ hoặc trạng thái đồng hành đã mở, mở Knock Knock, duyệt danh bạ từ trên xuống, chọn đúng thẻ `[待办]` (To-do), đọc thẻ, bấm `开始邀约同行` (Start inviting companion), kiểm hộp xác nhận và đưa game về world đồng hành. Quest core không gọi `Transport` và không đọc/chặn `剩余邀约` (Remaining invitations).

## Context

- Quest-only: Knock Knock mở được từ world bình thường bất kỳ; nguồn chủ dự án + quan sát live 2026-12-03. Docstring `app.py:932-933` về `录像店` (Video store) là luồng Windows/Ben cũ.
- Nhánh một-lượt-đủ dùng luồng legacy để dọn/mời; luồng legacy vẫn có `Transport` và đọc `剩余邀约` (Remaining invitations). Việc ghép nối và sửa luồng legacy không thuộc phase này.
- Cuộn danh sách chưa kiểm chứng trên macOS. v1 duyệt màn đầu từ trên xuống; chỉ cuộn nếu helper cuộn đã được kiểm chứng.
- Tái dùng thuật toán: `trust/chat_list.parse_chat_rows`, `TODO_MARKERS`/`DONE_MARKERS`, `trust/list_scan.scan_list`, `trust/textnorm`, `decisions.verify_invite_target`. Không dùng `_read_agent_rows`, `_back_to_contact_list`, `_scroll_list_to_top`, `_read_remain`.
- `invite.py` chỉ nhận `QuestPorts` + callback `in_knock_knock`; adapter Phase 8 nối `app._in_knock_knock`. Không sửa `app.py` ở phase này.

## Context: đọc / không đọc
Đọc: contract Phase 2/3; `trust/chat_list.py`, `list_scan.py`, `textnorm.py`; `docs/gameplay/knock-knock.md` (tọa độ đã đo); fixture danh bạ.
Không đọc: toàn bộ `app.py`, audit, ảnh `.od-test/` không liên quan.
Ước tính context: 120–170k token.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/invite.py`.
- Create: `tests/test_quest_invite.py`.

## Tasks & Steps

1. `read_contact_rows(frame, ocr) -> list[ContactRow]`; `is_pending(row)` đúng khi trạng thái chứa `[待办]` (To-do). Duyệt hàng từ trên xuống. Chỉ đọc hàng trên màn đầu; nếu cần cuộn mà chưa có helper đã kiểm chứng ⇒ ghi `list_truncated`; nếu thẻ của nhiệm vụ đang chạy nằm ngoài màn ⇒ `STOP('list_scroll_unverified')`.
2. Khi quét thấy `[已办]` (Done) đúng `card_title` ⇒ `close_done(card_title)`; chỉ đọc, không click. `[已办]` (Done) hoặc `[图片]` (Picture) không tính là pending. Khớp tên đầy đủ qua `ContactName`, không khớp một phần.
3. `open_contacts()/select_row()` dùng click qua `gated_click` + xác nhận chuyển màn bounded/fresh-frame. Sai màn kỳ vọng ⇒ `unexpected_screen`; không dừng chỉ vì đang ngoài `录像店` (Video store).
4. `read_card(frame, ocr) -> CardInfo(title, has_start_button, partner_selected)`; tiêu đề khác hồ sơ hoặc không có nút ⇒ `card_mismatch`.
5. `decide_confirm(text) -> CONFIRM | CANCEL | STOP`: chỉ xác nhận khi chữ khớp `是否向<tên hợp lệ>发出邀约同行？` (Send a companion invitation to <valid name>?) và tên khớp `full_names`. Chữ tiêu hao trong hộp được kiểm bằng `CONSUME_KEYWORDS` của `quest/guard.py` ⇒ `consume_text`; tên hộp không khớp ⇒ `confirm_name_mismatch`; không bấm.
6. Trước click `开始邀约同行` (Start inviting companion), ghi `mark_pending` nguyên tử; `LockConflict` ⇒ `possible_prior_invite`. Mọi click trong phase này chỉ đi qua `gated_click`. Nếu bản ghi cùng `(character_id,event_id)` đang `INVITE_UNCONFIRMED`/`IN_PROGRESS` hoặc file hỏng ⇒ `possible_prior_invite`/`progress_unreadable`.
7. Sau `确认` (Confirm): `wait_loading`, chờ loading tối đa 90 s. Nếu có `INTERTITLE` khớp `arrival_intertitles`, click `》` (continue arrow) định vị bằng OCR/template đúng một lần. Sau loading là `INTERTITLE` không khớp hồ sơ ⇒ `intertitle_mismatch`; loading quá 90 s ⇒ `timeout_loading`. Sau đó yêu cầu `WORLD_COMPANION` ổn định 2 frame và gọi `mark_in_progress`.
8. Resume: nếu đầu vào đã là `WORLD_COMPANION`/`DIALOGUE` đúng nhân vật thì bỏ qua mời. HUD đồng hành thuộc nhân vật khác ⇒ `other_companion_active`. Nếu tracker `自由同行` (Free companion) hoặc không đọc được thì danh tính chưa biết ⇒ không mời/điều hướng/thoát. Chỉ cho thoát khi checkpoint đúng `(character_id,event_id)` đang sau hội thoại/free-walk và hộp thoát khớp tên; nếu không ⇒ `companion_unknown`.
9. Một click một lần, mỗi click có ack; click không đổi màn ⇒ `unacknowledged_click`, không bấm lại.

## Verification

- `pytest -q tests/test_quest_invite.py`: replay fixture Nangong Yu/Lucia tới world; ca âm `[已办]` (Done), sai tên, thẻ không nút, hộp có `次数` (count), tên lệch, loading quá 90 s, click không ack, file progress hỏng, cần cuộn chưa kiểm chứng.
- Nangong Yu nếu thiếu ảnh hộp mời: replay bằng chuỗi văn bản trong báo cáo, origin `chỉ văn bản`, ghi rõ giới hạn.
- `pytest -q tests`; `python scripts/validate_plugin.py --repo . --strict`.

## Success Criteria

- [ ] Replay hai nhân vật tới world đồng hành, không click thừa.
- [ ] Mọi ca âm dừng đúng mã và không gửi `确认` (Confirm).
- [ ] Quest core không dùng `Transport`, không phụ thuộc `录像店` (Video store), không đọc bộ đếm.
