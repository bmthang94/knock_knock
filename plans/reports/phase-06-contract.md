# Phase 6 contract: Quest runner core (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 6. Không chạm game, không đổi luồng Ben, không sửa `app.py`/`config.py`/`setting_flyout.py`, không sửa kế hoạch.

## API công khai

### `knock_knock_mac/quest/dialogue_runner.py`
- `DialogueConfig(max_clicks=80, max_steps=320, max_ack_reads=16, ack_interval_s=0.5, poll_s=0.5, unknown_tolerance=3, world_stable_frames=2, loading_timeout_s=90.0, toast_timeout_s=10.0)` (frozen). Giới hạn áp cho **mỗi lần gọi** `run_dialogue`.
- `DialogueStatus(str, Enum)`: `ENDED`, `STOPPED`. `DialogueResult(status, reason, screen, steps, clicks, completed_steps, trust_seen, signals)` (frozen).
- `required_step_ids(profile) -> frozenset[str]` (mọi bước kind ≠ ADVANCE), `main_done(profile, completed) -> bool`.
- `run_dialogue(ports, profile, progress: DialogueProgress, *, owner_known: bool, config=None, on_step: Callable[[str], None] | None = None, on_trust: Callable[[], None] | None = None, now=None) -> DialogueResult`. Thiếu cổng `screenshot/ocr/click/sleep/is_stopped` ⇒ `ValueError`.
  - Vòng observe → classify → `decide_dialogue` → một click qua `gated_click` → chờ ack (chữ ký vùng đối thoại/lựa chọn đổi, hoặc đổi màn; với `CLICK_OPTION` còn yêu cầu đáp án biến mất). Hết `max_ack_reads` mà không đổi ⇒ `unacknowledged_click`, không click lại.
  - `on_step(step_id)` gọi sau ack của `CLICK_OPTION`; callback ném `ProgressUnreadable`/`LockConflict` ⇒ dừng `progress_unreadable`/`possible_prior_invite`.
  - `owner_known=False`: khung DIALOGUE/CHOICE đầu phải có tên người nói (`invite.SPEAKER_ZONE`) bằng một `contact_names`, hoặc là CHOICE khớp bước; INTERTITLE đầu phải khớp `arrival_intertitles`; không thì `dialogue_owner_unknown`, 0 click.
  - World (COMPANION/FREE/PLAIN) ổn định 2 khung ⇒ `ENDED(screen)`. LOADING chờ ≤90 s ảo (`wait_loading` → `timeout_loading`). UNKNOWN dung sai 3 lần đọc liên tiếp rồi `unexpected_screen`; UNKNOWN có toast: chờ ≤10 s một lần (`wait_toast`) rồi phân loại lại (lần sau không chờ nữa, tránh treo). Màn danh bạ/thẻ/hộp mời/panel thoát/hộp thoát ⇒ `unexpected_screen`. Vượt `max_steps` hoặc sắp vượt `max_clicks` ⇒ `max_steps`.

### `knock_knock_mac/quest/runner.py`
- Hằng: `INTERACT_CLICK=(1577,803)`, `EXIT_HUD_XY=(362,71)`, `EXIT_ACK_READS=6`, `EXIT_ACK_INTERVAL_S=0.5`.
- `QuestState(str, Enum)`: `INVITE, ARRIVAL, APPROACH_1, OPENING, APPROACH_2, MAIN, FREE_WALK, EXIT, DONE`.
- `format_stage(state, completed) -> str` = `"<state>|<id1>,<id2>"` và `parse_stage(stage|None) -> (QuestState|None, frozenset[str])`: dùng làm chuỗi `stage` của `QuestProgressStore.checkpoint` để lưu cả bước đã xong (store nhận chuỗi tùy ý). `opening_step_ids(profile)` = bước có `step_id` bắt đầu `opening_`.
- `QuestConfig(max_quests_per_run=3, dry_run=False, perception_probe=False, nav=None, nav_max_pulses=80, nav_max_seconds=1500.0, loading_timeout_s=90.0, tracker_timeout_s=15.0, toast_timeout_s=10.0, run_timeout_s=2700.0, max_dialogue_sessions=3, max_focus_attempts=3, dialogue=None, interact_ack_reads=12, poll_s=0.5)`.
- `decide_exit_confirm(text, profile) -> ConfirmDecision` (thuần, tái dùng `invite.ConfirmDecision/ConfirmAction`): consume ⇒ `consume_text`; không có dòng `同行邀约` ⇒ `unexpected_screen`; không khớp mẫu `exit_confirm_patterns` hoặc tên ∉ `full_names` (so bằng nguyên chuỗi) ⇒ `exit_name_mismatch`; còn lại `CONFIRM`. Không bao giờ `CANCEL`; khi STOP không click gì, kể cả `取消` (Cancel).
- `ConfirmSummary(closed, outcomes, warnings, stop, clicks)` và `confirm_contacts(ports, store, profiles, in_knock_knock=None) -> ConfirmSummary`: chỉ đọc danh bạ (có thể click `...` mở danh bạ nếu đang ở world thường), đóng khóa theo `[已办]`, không click thẻ/mời, không `begin_real_run`, không đóng Knock Knock. `clicks` luôn `()` (click mở danh bạ nằm trong `_Session`; xem độ lệch 1).
- `QuestRunner(ports, profiles, store, *, run_id, config=None, in_knock_knock=None, navigate=None, on_event=None).run() -> RunSummary` (`RunSummary`/`RunResult` có sẵn ở `runlog.py`).
  - `navigate: Callable[[QuestProfile, NavConfig], NavResult]`; mặc định `Navigator(ports, cfg).navigate`. Ngân sách điều hướng là tổng cả lượt (80 xung/1500 s): mỗi lần gọi dùng `replace(cfg, max_pulses=còn lại, max_seconds=còn lại)`; cạn ⇒ `timeout_nav`.
  - `on_event(kind, data)`: `intent` (trước mỗi click của runner: `label,x,y`), `state`, `checkpoint`, `stop`, `result`; luôn có `run_id`. Chưa ghi file (Phase 7).
  - Thiếu cổng ⇒ `ValueError` (`joystick` chỉ bắt buộc khi không truyền `navigate`).
  - Kết quả không gắn hồ sơ dùng `character_id=''`, `event_id=''` (`no_pending_card`, `max_quests_reached`, `skipped_no_profile`, dừng trước khi biết hồ sơ).
  - Luồng: entry riêng cho LOADING/DIALOGUE/CHOICE/INTERTITLE/EXIT_PANEL/EXIT_CONFIRM/WORLD_PLAIN-đã-ở-EXIT (xem dưới), còn lại `run_invite(..., on_list_read=_begin_once)` rồi `_play(profile)` theo máy trạng thái; lặp tới `max_quests_per_run`.
  - `begin_real_run(run_id)` đúng một lần cho cả lượt, gọi từ hook `on_list_read` ngay sau lần đọc danh bạ đầu và trước `scan_contacts`. Không gọi khi `dry_run`/`perception_probe`/xung đột cờ.

### Sửa nhỏ tương thích ngược ở `knock_knock_mac/quest/invite.py`
- `run_invite(..., on_list_read: Callable[[], None] | None = None)`; hook gọi sau khi đọc được hàng, trước `scan_contacts` (vì `lock_gate` đọc `run_seq`).
- `read_contact_scan(ports, profiles, store, in_knock_knock=None, on_list_read=None) -> tuple[ContactScan | None, ReasonCode | None]` (chỉ nhận WORLD_PLAIN/CONTACT_LIST/CARD; không click thẻ).
- Công khai `tracker_owner(observation, profiles)` và `intertitle_matches(observation, profile)` (giữ tên private cũ).

## Mã lý do

- Phase 6 phát (đã xóa khỏi `PENDING_EMITTERS`, 12 mã): `wait_tracker`, `wait_toast`, `interact_no_effect`, `dialogue_owner_unknown`, `timeout_tracker`, `timeout_run`, `max_steps`, `completed`, `pending_verify`, `trust_not_observed`, `config_conflict`, `dry_run`.
- Còn trong `PENDING_EMITTERS`: chỉ `runlog_unwritable` (nhãn đổi 6→7, Phase 7 sở hữu runlog). Reserved: `closed_expired`, `imported_profile`.
- Test mới: `test_phase_six_emitters_present` và test AST cấm `ports.click(`/`self.ports.click(` trong `quest/*.py` ngoài `guard.py`, ở `tests/test_quest_errors.py`.

## Quyết định/độ lệch so với kế hoạch

1. `ConfirmSummary.clicks` luôn rỗng: click mở danh bạ nằm trong `_Session` của `read_contact_scan`. Test kiểm hành vi qua log click của game giả (≤ 1 click, chỉ `...`). Nếu Phase 8 cần, cho `read_contact_scan` trả thêm click.
2. `InviteResult` không có `lock`/`free_walk` nên khi `RESUMED` runner tự đọc lại `store.get` và màn hiện tại: lock `None`/CLOSED ⇒ `companion_unknown`; `INVITE_UNCONFIRMED` ⇒ `possible_prior_invite` (Phase 7 sẽ tinh chỉnh bằng `intent` của runlog); `COMPLETED`/`PENDING_VERIFY` ⇒ `companion_unknown`; `WORLD_FREE` ⇒ vào thẳng FREE_WALK nếu `main_done`.
3. **Phân biệt OPENING/MAIN** dựa vào quy ước `step_id` bắt đầu `opening_` (hai hồ sơ hiện có tuân thủ); hồ sơ không có bước `opening_*` thì OPENING rỗng. `main_done` = mọi bước kind ≠ ADVANCE đã có kết quả (gồm cả opening). `APPROACH_2` chỉ vào khi hội thoại kết thúc ở world đồng hành mà bước chưa đủ; Nangong Yu (một phiên liền) không qua `APPROACH_2`. Quá `max_dialogue_sessions=3` ⇒ `unexpected_screen`.
4. Checkpoint lưu bước đã xong trong chuỗi `stage` (`format_stage`), không đổi schema `progress.py`.
5. Resume ở `WORLD_PLAIN` khi có đúng một khóa `IN_PROGRESS` có `main_done` và stage `EXIT`: runner chốt `completed`/`pending_verify` rồi tiếp vòng (tránh kẹt khóa nếu đóng ngang sau `确认`). Phase 7 sẽ dựa runlog để thay bằng quyết định theo `intent`.
6. Resume vào FREE_WALK: chờ `WORLD_FREE` ổn định 2 khung dùng `tracker_timeout_s`/`timeout_tracker` (kế hoạch không ghi mã hết hạn riêng).
7. `dry_run`/`perception_probe` chỉ ở mức an toàn tối thiểu (không đọc màn, không input, không `begin_real_run`; hai cờ ⇒ `config_conflict`; `perception_probe` đơn lẻ trả `dry_run` với `RunSummary.perception_probe=True`). Phase 8 bước 4 mô tả chi tiết (ghi `intent` `dry_run=true`, đo mỗi 1 s tối đa 5 phút) vẫn là việc của Phase 7/8.
8. `max_focus_attempts` đếm số lần kiểm tra lấy nét thất bại (mỗi lần kèm một `navigate`), hết ⇒ `focus_exhausted`.
9. Click interact chỉ đi khi hai khung liên tiếp `ARROWS` và `can_click_interact` đúng; đúng một lần; không vào hội thoại sau ≤12 lần đọc ⇒ `interact_no_effect`, không click lại.
10. `intent` mức input của invite (click bên trong `run_invite`) chưa có sự kiện riêng; Phase 7 nên bọc `ports.click` để ghi-trước mọi click (một điểm duy nhất).

## Replay/kiểm thử (ghi rõ phần tổng hợp)

- Lucia: khung thật L01–L05, L11–L15 ghép OCR thật; chuỗi hội thoại nén thành một phiên (bỏ đoạn đi bộ tới quán cà phê); navigate giả `FOCUSED` (Navigator có test riêng).
- Nangong Yu: chuỗi theo `dialogue_log_nangong.jsonl` với khung **tổng hợp** (ảnh đen + dán template mũi tên/icon lựa chọn); `opening_plan`/`opening_depart` chỉ có văn bản (không fixture); hộp xác nhận mời tổng hợp từ văn bản (như Phase 5). Kết quả Nangong là `pending_verify` + `trust_not_observed` vì không có toast khớp; Lucia là `completed`.
- Hai nhiệm vụ liên tiếp (`begin_real_run` đúng 1 lần, `no_pending_card` cuối), ca hết `[待办]`, `max_quests_reached` với `max_quests_per_run=1`.
- `tests/quest_harness.py` là `ScriptedGame` dùng chung và cache `build_observation`.

## TODO cho phase sau

- Phase 7: `runlog.py` writer ghi-trước; bọc `ports.click`/joystick để `intent` trước mọi input (kể cả trong `invite`); `resume_decision` theo `intent` cuối (thay mục 2 và 5 ở trên); `runlog_unwritable` ⇒ không gửi input; `summarize`.
- Phase 8: adapter `click/joystick/ocr/screenshot/now` theo quy ước các contract trước; dry-run/probe đầy đủ; node `同行-确认` gọi `confirm_contacts`; ánh xạ `RunSummary` sang trạng thái node.
- Phase 9 (live): kiểm `INTERACT_CLICK`, `EXIT_HUD_XY`, thời gian `ACK_*`, toast thật của Nangong Yu, hai phiên thoại của Lucia (APPROACH_2), hộp mời/loading Nangong Yu.

## Ngân sách context

Ước tính ≈ 160–200k token ở điều phối viên (phần lớn code/test do sidekick); vượt cận trên 150k nhưng dưới 300k; không cần handoff.
