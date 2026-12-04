# Verification: Phase 6 Quest runner core

Ngày: 2026-12-04 ICT. Status: **DONE_WITH_CONCERNS**

## Lệnh và kết quả (Python venv OD, `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`)

- `pytest -q tests/test_quest_runner.py tests/test_quest_replay.py tests/test_quest_errors.py tests/test_quest_invite.py | tail`:
  `121 passed in 23.54s` (runner 40, replay 5, errors 9, invite 67).
- `pytest -q tests | tail`:
  `907 passed, 5 warnings in 156.96s (0:02:36)` (không test cũ nào đỏ; 5 warnings là `PytestCollectionWarning` có sẵn).
- `python scripts/validate_plugin.py --repo . --strict | tail`:
  `PASS risk automation,ocr,process` / `PASS file knock_knock_mac/factory.py` / `PASS file knock_knock_mac/const.py` / `PASS APP_ID knock_knock_mac` / `PASS file knock_knock_mac/__init__.py`.
- `git diff --check`: sạch (in `DIFF_CHECK_CLEAN`).
- `app.py`/`config.py`/`setting_flyout.py` vẫn là sửa đổi chưa commit có chủ đích từ trước; Phase 6 không chạm.

## File tạo/sửa

Tạo: `knock_knock_mac/quest/dialogue_runner.py`, `knock_knock_mac/quest/runner.py`, `tests/quest_harness.py`, `tests/test_quest_runner.py`, `tests/test_quest_replay.py`, `plans/reports/phase-06-contract.md`, báo cáo này.
Sửa: `knock_knock_mac/quest/invite.py` (hook `on_list_read`, `read_contact_scan`, `tracker_owner`/`intertitle_matches` công khai; `test_quest_invite` vẫn xanh nguyên), `tests/test_quest_errors.py` (xóa 12 mã khỏi `PENDING_EMITTERS`, `runlog_unwritable` đổi nhãn sang phase 7, thêm `test_phase_six_emitters_present` và test AST cấm `ports.click(` ngoài `guard.py`).
Rà soát lead: đã đọc đủ `dialogue_runner.py`, `runner.py` và phần thay đổi `invite.py`; sau rà soát sửa một điểm (UNKNOWN có toast chỉ chờ `wait_toast` một lần mỗi chuỗi UNKNOWN, tránh treo tới 320 bước × 10 s) và chạy lại nhóm test hẹp (121 passed) trước lượt kiểm cuối.

## Điều chưa xác nhận

- Toàn bộ là offline: chưa có live. `INTERACT_CLICK=(1577,803)`, `EXIT_HUD_XY=(362,71)`, thời gian ack, hộp mời/loading thật của Nangong Yu, toast Trust thật của Nangong Yu (replay ra `pending_verify` + `trust_not_observed`), phiên thoại thứ hai của Lucia (`APPROACH_2` chỉ được test bằng kịch bản giả) đều chưa kiểm trên game.
- Replay Nangong Yu dùng khung hội thoại tổng hợp và OCR từ văn bản cho hai bước mở đầu; focus của Nangong phải monkeypatch trong replay vì OCR `fp2_confirm.json` lệch với khung N03; navigate được giả `FOCUSED`.
- Quy ước `opening_*` để tách OPENING/MAIN là giả định dựa trên hai hồ sơ hiện có; hồ sơ nhập không theo quy ước sẽ không có `APPROACH_2`.
- `ConfirmSummary.clicks` luôn rỗng (xem contract, độ lệch 1).

## Rủi ro

- `intent` ghi-trước cho click bên trong `run_invite` chưa có; Phase 7 phải bọc `ports.click`.
- Resume ở `INVITE_UNCONFIRMED` + world đồng hành đang dừng `possible_prior_invite` (an toàn nhưng cần người xử lý) cho tới khi Phase 7 có `intent`.
- Hành vi dry-run/probe mới ở mức an toàn tối thiểu; Phase 8 mô tả đầy đủ hơn.
- Ước tính context vượt cận trên 150k (khoảng 160–200k) nhưng dưới 300k.
