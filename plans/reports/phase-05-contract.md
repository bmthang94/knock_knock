# Phase 5 contract: Contact-card invitation (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 5. Không chạm game, không đổi luồng Ben, không sửa `app.py`/`config.py`/`setting_flyout.py`, không sửa kế hoạch.

## API công khai: `knock_knock_mac/quest/invite.py`

Chỉ nhận `QuestPorts` + callback `in_knock_knock(frame) -> bool` (adapter Phase 8 nối `app._in_knock_knock(screen)`). Không import `app`, không gọi `Transport`, không đọc/chặn bộ đếm lời mời, không phụ thuộc `录像店` (Video store) (test vệ sinh nguồn khóa điều này). Mọi click đi qua `guard.gated_click` (test: không có `ports.click` trực tiếp).

### Kiểu dữ liệu
- `RowState(str, Enum)`: `PENDING`, `DONE`, `OTHER`.
- `ContactRow(name, preview, state, title, x, y)` (frozen); `x,y` là tâm chữ tên (để click).
- `CardInfo(title, has_start_button, partner_selected, header_name=None, start_xy=None, right_texts=())`. **`partner_selected` chỉ có nghĩa "thẻ có nhãn `赴约对象` (Date partner)"**, không nhận diện chân dung.
- `ConfirmAction(str, Enum)`: `CONFIRM`, `CANCEL`, `STOP`; `ConfirmDecision(action, reason=None)`. `CANCEL` chỉ giữ chỗ: v1 không bao giờ trả `CANCEL`, không click `取消` (Cancel).
- `ResumeKind`: `PROCEED`, `SKIP_INVITE`, `STOP`; `ResumeDecision(kind, profile=None, reason=None, lock=None, free_walk=False)`.
- `RowOutcome(row, profile, reason)`, `ContactScan(rows, outcomes, truncated, closed, warnings, stop=None)`, `Selection(row, profile, reason, stop=False)`.
- `InviteOutcome`: `INVITED`, `RESUMED`, `NO_QUEST`, `STOPPED`; `InviteResult(outcome, reason, profile, signals, clicks, scan=None)`; `clicks` là `(nhãn, x, y)`.

### Hàm thuần/chỉ đọc
- `read_contact_rows(frame, ocr) -> list[ContactRow]` (tái dùng `trust.chat_list.parse_chat_rows` với `remain_keyword=''`, tức không đọc bộ đếm; `rows_from_observation(obs)` là bản nhận quan sát).
- `is_pending(row)`: preview bắt đầu bằng `TODO_MARKERS` (`[待办]`/`【待办】`). `[已办]` (Done), `[图片]` (Picture), preview khác không pending. Dùng `startswith` như `chat_list` (phase ghi "chứa"; giữ `startswith` để không nhận nhầm).
- `list_truncated(rows)`: đúng nếu hàng cuối + `ROW_PITCH` (122) vượt đáy vùng danh sách (870), tức không chứng minh được đã tới cuối. Fixture hiện có: không truncated.
- `match_profile(row, profiles)`: tên **bằng nguyên chuỗi** (`textnorm.equals`) một tên trong `contact_names`/`full_names` và tiêu đề bằng `card_title`; không khớp một phần, tiêu đề bị cắt thì không khớp.
- `lock_gate(store, profile) -> ReasonCode | None`: không khóa/`CLOSED_*` ⇒ `None`; `INVITE_UNCONFIRMED`/`IN_PROGRESS` ⇒ `possible_prior_invite`; `COMPLETED`/`PENDING_VERIFY`: `run_seq - set_seq ≤ 1` ⇒ `awaiting_done`, `≥ 2` hoặc `set_seq` rỗng ⇒ `possible_prior_invite`; file hỏng ⇒ `progress_unreadable`.
- `scan_contacts(rows, profiles, store, close_done=True) -> ContactScan`: từ trên xuống; `[已办]` đúng tên+`card_title` ⇒ `store.close_done(card_title)` (không khóa để đóng thì bỏ qua), outcome `already_completed`; `[待办]` không hồ sơ ⇒ `skipped_no_profile`; `[待办]` có hồ sơ ⇒ outcome = `lock_gate`. Chỉ đọc, không click. `warnings` có `list_truncated` khi cần.
- `choose_next(scan, done_count=0, max_quests=3) -> Selection`: thẻ đầu tiên (trên xuống) làm được; gặp `possible_prior_invite`/`progress_unreadable` thì dừng; `awaiting_done`/`skipped_no_profile` bỏ qua; hết thì `no_pending_card`; `done_count >= max_quests` ⇒ `max_quests_reached` (kết quả, không phải dừng).
- `locate_card(scan, profile) -> ContactRow | ReasonCode`: thẻ nhiệm vụ đang chạy không thấy: truncated ⇒ `list_scroll_unverified`, không ⇒ `no_pending_card`.
- `read_card(frame, ocr) -> CardInfo` (`card_from_observation`), `verify_card(card, row, profile, profiles) -> ReasonCode | None` (tái dùng `trust.decisions.verify_invite_target` qua lớp bọc tên; mọi sai ⇒ `card_mismatch`).
- `decide_confirm(text: str | Sequence[str], full_names) -> ConfirmDecision`: **thêm tham số `full_names`** (phase chỉ ghi `decide_confirm(text)`). Thứ tự: `CONSUME_KEYWORDS` ⇒ `consume_text`; không có dòng `邀约同行` ⇒ `unexpected_screen`; dòng không đúng `是否向<tên>发出邀约同行？` hoặc tên không bằng một `full_names` (bằng nguyên chuỗi, không `contains`) ⇒ `confirm_name_mismatch`; còn lại `CONFIRM`.
- `decide_resume(observation, profiles, store) -> ResumeDecision`: `WORLD_PLAIN`/danh bạ/thẻ ⇒ `PROCEED`; `WORLD_COMPANION` ⇒ chủ theo `meet_tracker_anchors` (`SKIP_INVITE`; tracker của hồ sơ khác/không hồ sơ ⇒ `other_companion_active`; không tracker ⇒ `companion_unknown`); `WORLD_FREE` ⇒ chỉ `SKIP_INVITE(free_walk=True)` khi đúng một khóa chưa đóng có `main_done`, còn lại `companion_unknown`; `DIALOGUE`/`CHOICE` theo tên người nói (vùng quanh (960,750)) bằng tên hồ sơ; `INTERTITLE` theo `arrival_intertitles`; khác ⇒ `unexpected_screen`; file hỏng ⇒ `progress_unreadable`.

### Chạy
`run_invite(ports, profiles: Mapping[str, QuestProfile], store, in_knock_knock=None, done_count=0, max_quests=3) -> InviteResult`. Thiếu một trong `screenshot, ocr, click, sleep, is_stopped` ⇒ `ValueError`. Luồng: nhìn khung ⇒ `decide_resume` ⇒ (nếu `WORLD_PLAIN`) click `KNOCK_ENTRY=(1417,901)` rồi xác nhận sang danh bạ/thẻ (nếu có `in_knock_knock` thì cả hai phải đồng ý) ⇒ `scan_contacts` + `choose_next` ⇒ `select_card` (không click nếu thẻ bên phải đã là thẻ đích) ⇒ `verify_card` + `lock_gate` ⇒ `deny_click` trước ⇒ **`mark_pending` ghi trước** ⇒ click `开始邀约同行` ⇒ hộp xác nhận ⇒ `decide_confirm` ⇒ click `确认` (định vị bằng OCR) ⇒ `await_world`: chờ ≤ 90 s (`wait_loading` là tín hiệu), tối đa một lần click `》` định vị bằng OCR (dự phòng template `continue_arrow`) khi `INTERTITLE` khớp hồ sơ, rồi `WORLD_COMPANION` đúng nhân vật ổn định 2 khung ⇒ `mark_in_progress`. Không gọi `begin_real_run` (runner Phase 6 gọi một lần). Sau khi dừng không còn click nào.

Hằng: `LOAD_TIMEOUT_S=90`, `POLL_S=1.0`, `ACK_READS=6`, `ACK_INTERVAL_S=0.5`, `PRE_LOAD_READS=10`, `WORLD_STABLE_FRAMES=2`. Đồng hồ dùng `ports.now` nếu có, nếu không dùng tổng thời gian `sleep`.

## Mã lý do
- Phát ra bởi `invite.py` (đã xóa khỏi `PENDING_EMITTERS`, 17 mã): `wait_loading`, `timeout_loading`, `intertitle_mismatch`, `other_companion_active`, `card_mismatch`, `list_scroll_unverified`, `possible_prior_invite`, `already_completed`, `awaiting_done`, `skipped_no_profile`, `no_pending_card`, `max_quests_reached`, `list_truncated`, `unexpected_screen`, `unacknowledged_click`, `companion_unknown`, `progress_unreadable`. (Kế hoạch ghi 4 mã cuối do Phase 6, nhưng bước 3/6/8/9 của Phase 5 phát chúng.) Còn dùng lại: `user_stop`, `consume_text`, `confirm_name_mismatch`, `input_failed`/`forbidden_screen` (qua `gated_click`).
- Còn trong `PENDING_EMITTERS` (Phase 6/7): `wait_tracker`, `wait_toast`, `interact_no_effect`, `dialogue_owner_unknown`, `runlog_unwritable`, `timeout_tracker`, `timeout_run`, `max_steps`, `completed`, `pending_verify`, `trust_not_observed`, `config_conflict`, `dry_run`.
- Test mới: `test_phase_five_emitters_present` trong `tests/test_quest_errors.py`.

## Quyết định/độ lệch so với kế hoạch
1. `decide_confirm` nhận thêm `full_names`; `CANCEL` chỉ giữ chỗ.
2. `already_completed`, `max_quests_reached`, `skipped_no_profile` (kế hoạch ghi Phase 5) được phát ở mức hàng/lựa chọn (`scan_contacts`/`choose_next`); vòng nhiều nhiệm vụ vẫn thuộc runner Phase 6.
3. Danh bạ được đọc là danh sách hội thoại có preview `[待办]`/`[已办]` (đúng fixture `L02`/`N01`). Vì không đọc bộ đếm, `parse_chat_rows` được gọi với `remain_keyword=''`; tab "联系人" (có bộ đếm) sẽ không có hàng pending ⇒ `no_pending_card`, không bị chặn.
4. Cuộn: chưa có helper cuộn đã kiểm chứng ⇒ v1 chỉ đọc màn đầu; `list_truncated` là cảnh báo; thẻ cần mà không thấy và có thể bị cắt ⇒ `list_scroll_unverified`.
5. `mark_pending` ghi trước click `开始邀约同行`; nếu click bị từ chối/không ack sau đó, khóa vẫn `INVITE_UNCONFIRMED` (cố ý, fail-closed; người chơi xử lý theo hướng dẫn `possible_prior_invite`).
6. `partner_selected` = có nhãn `赴约对象`, không phải ảnh chân dung (xem trên).
7. Nangong Yu chưa có ảnh hộp mời/loading sau mời: replay dùng OCR chỉ văn bản trên khung `L03` và loading mượn từ loading sau thoát (`N14`); ghi rõ trong test. Hồ sơ Nangong không có `arrival_intertitles`, nên mọi `INTERTITLE` xuất hiện sau mời đều là `intertitle_mismatch`.
8. Toạ độ nút `...` lấy `(1417,901)` (tài liệu live); `AGENTS.local.md` ghi `(1425,892)`; chưa phân định, chỉnh ở `KNOCK_ENTRY` nếu live cần.

## TODO cho phase sau
- Phase 6: runner gọi `begin_real_run` một lần sau lần đọc danh bạ đầu; vòng `max_quests_per_run`; map `InviteResult.reason` sang `RunResult`; xử lý `RESUMED` (`lock`, `free_walk`); `dialogue_owner_unknown`, thoát free-walk phải kiểm hộp thoát khớp tên (`exit_name_mismatch`).
- Phase 8: adapter `in_knock_knock` = `app._in_knock_knock(screen)`; `click` adapter phải trả `False` khi thất bại.
- Phase 9 (live): kiểm `KNOCK_ENTRY`, khung hộp mời Nangong Yu, loading thật sau mời, cuộn danh bạ (`list_truncated` threshold `ROW_PITCH`=122 dựa trên 4 hàng liên tiếp), thời gian chờ `ACK_*`.

## Ngân sách context
Ước tính dùng ≈ 150–200k token ở điều phối viên (phần lớn viết test do sidekick); trong khoảng cận trên 170k ±, dưới 300k; không cần handoff.
