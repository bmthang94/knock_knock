# Phase 8 contract: App integration (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 8. Không chạm game, không đổi luồng Ben (`trust/*`), không sửa kế hoạch. `app.py`/`config.py`/`setting_flyout.py` chỉ THÊM theo yêu cầu tường minh của phase. Không commit/push/bump version.

## API công khai

### `knock_knock_mac/quest/chain.py` (mới, thuần, không cần OD)
- Hằng node: `NODE_RUN='同行-运行'` (Companion-run), `NODE_CONFIRM='同行-确认'` (Companion-confirm), `NODE_STOP='同行-停止'` (Companion-stop), `NODE_END='结束'` (End), `NODE_TRANSPORT='传送到录像店'` (Teleport to Video store).
- Hằng status: `STATUS_COMPANION_MODE='同行模式'` (Companion mode), `STATUS_TO_COMPANION='转同行'` (To companion, seam), `STATUS_RUN_DONE='同行完成'`, `STATUS_CONFIRM_DONE='同行已确认'`, `STATUS_STOP='同行停止'`.
- `QUEST_ONLY_EDGES`: `(傳送→同行模式→运行)`, `(运行→同行完成→确认)`, `(确认→同行已确认→结束)`, và ba cạnh `同行停止 → 同行-停止` (từ Transport/运行/确认). `SEAM_STATUS`.
- `QuestSettings(enabled, character_ids, max_quests_per_run, allow_imported, dry_run, perception_probe)`, `read_settings(config)` (thiếu thuộc tính ⇒ mặc định tắt), `parse_character_ids`, `parse_max_quests` (clamp 1..3), `settings_conflict(settings, *, ben, learn, clock)`.
- `is_stop_code(code)` (mọi nhóm ≠ OUTCOME là dừng), `stop_code_of(summary)`, `run_status(summary) -> (status, stop_code|None)`, `next_node(node, status, *, seam=False)`, `entry_violations(edges)`, `guidance(code)` (+ `GUIDANCE`, `GUIDANCE_DEFAULT`).

### `knock_knock_mac/quest/adapter.py` (mới)
`make_quest_ports(*, screenshot, ocr, controller, is_stopped, sleep=time.sleep, now=time.monotonic, make_point, joy_center=None, pc_alt_for=None) -> QuestPorts`.
- `click`: `is_stopped()` ⇒ False; `controller.click(make_point(x,y), pc_alt=...)`; không chạy lại `deny_click` (cổng `gated_click` đã làm).
- `joystick`: `is_stopped()` ⇒ False; lấy khung mới + OCR + `classify`, không phải `WORLD_COMPANION` ⇒ False (runner ⇒ `input_failed`); gửi bằng `controller.touch_drag_hold(joy_center → (x2,y2), move, hold)`. Không bao giờ gọi `key_tap`/`btn_tap`.

### `knock_knock_mac/quest/probe.py` (mới)
`run_probe(ports, *, on_event, interval_s=1.0, max_seconds=300.0) -> ReasonCode`: mỗi 1 s chụp, phân loại màn, đo `shift.measure` với khung trước, `camera_heading`, `find_marker`; phát event `probe`; tối đa 300 s (đo bằng `ports.now` nếu có); `is_stopped` ⇒ `USER_STOP`, hết hạn ⇒ `DRY_RUN`. Chỉ dùng screenshot/ocr/sleep/is_stopped/now.

### Sửa trong `quest/` (tương thích ngược)
- `runner.py`: `dry_run` đọc đúng một khung (chỉ đọc), tính `deny_click` giả định, phát event `intent` `{dry_run: True, label:'dry_run_first_input', screen, gate}`, trả `RunSummary(dry_run=True)` với `DRY_RUN`, không `click/joystick/sleep`, không `begin_real_run`. `perception_probe` gọi `run_probe`. `dry_run`+`perception_probe` ⇒ `CONFIG_CONFLICT`, không đọc màn. Constructor chỉ ép đủ cổng cho lượt thật; dry/probe thiếu cổng ⇒ fail-closed `dry_run`.
- `runlog.py`: `QuestRunLog.on_event` ghi `intent` `input='none'` kèm `result ack='dry_run'` ngay sau (để `plan_resume` không coi là intent chưa result) và dòng `probe`.

### `config.py` / `setting_flyout.py` / `app.py`
- `KnockKnockConfig`: `quest_runner_enabled=False`, `quest_character_ids=[]` (rỗng = mọi hồ sơ đóng gói sẵn), `max_quests_per_run=3` (clamp 1..3), `quest_allow_imported=False`, `quest_dry_run=False`, `quest_perception_probe=False`.
- Flyout: một `SwitchSettingCard` `quest_runner_enabled`; nếu `quest_allow_imported` bật trong file thì `setContent` thêm cảnh báo ngắn.
- `app.py`: helper `_quest_settings/_quest_ports/_quest_base_dir/_quest_store/_quest_profiles/_quest_stop`; ba node `同行-运行`, `同行-确认`, `同行-停止`; `transport_to_video_store` kiểm `config_conflict` TRƯỚC `_clock_mode()` rồi (cờ bật) trả `同行模式` không `Transport`; `结束` được thêm đúng một cạnh từ `同行-确认`/`同行已确认`. Cờ tắt: thân hàm cũ chạy nguyên.
  - `同行-运行` gọi `run_logged` (không gọi `QuestRunner` trực tiếp); `store.load_error` ⇒ `progress_unreadable`; không có hồ sơ ⇒ `profile_invalid` (đều zero input).
  - `同行-确认` bọc `QuestRunLog` (`<run_id>-confirm`) quanh `confirm_contacts`; lỗi mở log ⇒ `runlog_unwritable` trước khi chạm cổng.
  - `同行-停止`: chỉ `log.warning` (mã + hướng dẫn) rồi `round_fail(<mã>)`; không click/joystick, không vào `结束`.

## Mã lý do
- Phase 8 KHÔNG thêm mã mới; `PENDING_EMITTERS` vẫn RỖNG. Dùng lại: `config_conflict`, `dry_run`, `user_stop`, `progress_unreadable`, `profile_invalid`, `runlog_unwritable`.
- Reserved còn lại: `closed_expired`, `imported_profile`.

## Quyết định / độ lệch so với kế hoạch
1. Runner dry-run/probe nay có đọc màn (chỉ đọc) — thay đổi so với Phase 6 mục 7 (test cũ `screenshot_count == 0` được cập nhật; ca conflict vẫn 0 screenshot).
2. `quest_character_ids` rỗng = toàn bộ hồ sơ đóng gói (đề xuất của Dev; plan chỉ nói “danh sách nhân vật được phép”). Cần chủ dự án xác nhận.
3. `quest_allow_imported` chỉ là cờ + cảnh báo UI; chưa có loader hồ sơ nhập (TODO phase-10).
4. `DRY_RUN` thuộc nhóm C theo bảng ⇒ dry-run đi qua `同行-停止` và kết thúc `round_fail('dry_run')` (đúng bảng, nhưng người dùng thấy “fail”).
5. `pc_alt` chỉ bật cho nút “...” (quanh (1425,892), `WORLD_INFO_PC_ALT`); các click khác `pc_alt=False` — chưa kiểm chứng live.
6. Seam `转同行`: chỉ hằng + `chain.next_node(seam=True)` + `entry_violations`; không có cạnh thật từ node legacy. `test_quest_only_entry_removed_when_seam_wired` hiện kiểm đồ thị thật (chưa nối) và đồ thị giả (đã nối ⇒ phải xóa nhánh).
7. Mỗi lần chạy có `run_id` mới (uuid hex 8), log xác nhận ở `<run_id>-confirm` (cũng chiếm 1 slot N30 trong `quest_runs/`).
8. Frame saver quest dùng `runlog.mask_uid` (1380,1010)–(1920,1080) (Phase 7); đã có test; saver novelty của Ben (1500,1030) giữ nguyên.

## Test
`tests/test_quest_app_gate.py` (adapter, gate nhóm D không click, config/settings, mask UID), `tests/test_quest_node_chain.py` (cạnh thật khớp `QUEST_ONLY_EDGES`, cờ tắt/bật, `config_conflict` trước clock, walker nodes, `test_quest_stop_chain_sends_no_input` cho mọi mã C/D, dry-run/probe 0 input, `run_logged` bắt buộc, `同行-确认`, seam). Cập nhật: `test_quest_runner.py`, `test_quest_runlog.py`, `test_trust_flyout.py` (FakeConfig), `test_trust_baseline_equiv.py` (allow-list `同行-`).

## TODO cho phase sau
- Phase 9 (live quest-only): kiểm `pc_alt` cho “...”/interact/exit, tọa độ `INTERACT_CLICK`/`EXIT_HUD_XY`, joystick qua `touch_drag_hold` trên PlayCover, dry-run/probe trên khung thật, ack `screen_changed`.
- Phase 10: loader hồ sơ nhập cho `quest_allow_imported`.
- Phase 11: nối cạnh `转同行` từ node legacy; xóa nhánh quest-only ở `transport_to_video_store` cùng thay đổi; đổi nghĩa cờ sang một-lượt-đủ; log legacy.
- Cân nhắc: `dry_run` hiện báo `fail` ở node stop; có thể muốn hiển thị khác (cần quyết định chủ dự án).

## Ngân sách context
Ước tính phía điều phối viên ≈ 110–140k token (phần triển khai/test do sidekick); trong cận 120–180k; không cần handoff.
