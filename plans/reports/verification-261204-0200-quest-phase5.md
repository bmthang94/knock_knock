# Verification: Companion Quest Runner, Phase 5 (Contact-card invitation)

Ngày: 2026-12-04 ICT. Status: **DONE_WITH_CONCERNS**

## Lệnh và kết quả (nguyên văn đuôi)

Môi trường: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`, Python `.venv/bin/python` của repo OD.

- `pytest -q tests/test_quest_invite.py tests/test_quest_errors.py | tail`: `74 passed in 8.05s` (67 test invite + 7 test errors).
- Toàn bộ `tests/test_quest_*.py`: `269 passed in 31.33s`.
- `pytest -q tests | tail`: `860 passed, 5 warnings in 145.64s (0:02:25)` (5 warning cũ `PytestCollectionWarning` của `zzz-od-test/test/conftest.py`, không liên quan; không test cũ nào đỏ).
- `python scripts/validate_plugin.py --repo . --strict`: thoát 0, các dòng `PASS` (đuôi: `PASS file knock_knock_mac/factory.py`, `PASS file knock_knock_mac/const.py`, `PASS APP_ID knock_knock_mac`, `PASS file knock_knock_mac/__init__.py`).
- `git diff --check`: sạch (exit 0). Hai file mới chưa được theo dõi nên không nằm trong `git diff`; đã kiểm thủ công không có khoảng trắng thừa/tab.
- Vệ sinh nguồn: `invite.py` không chứa `剩余邀约`, `录像店`, `Transport`/`transport`; không gọi `ports.click` trực tiếp (có test khóa).

## File tạo/sửa
- Tạo: `knock_knock_mac/quest/invite.py`, `tests/test_quest_invite.py`.
- Sửa: `tests/test_quest_errors.py` (xóa 17 mã khỏi `PENDING_EMITTERS`, thêm `test_phase_five_emitters_present`).
- Báo cáo: `plans/reports/phase-05-contract.md`, báo cáo này.
- Không sửa: `app.py`, `config.py`, `setting_flyout.py`, `trust/*`, file kế hoạch, repo OD/Bagel. Không commit/push/bump version.

## Phủ test
Replay Lucia (thế giới thường → mở Knock Knock → thẻ → hộp mời → loading → intertitle → `WORLD_COMPANION` ổn định 2 khung) và Nangong Yu (có/không cần chọn hàng), nhãn click chính xác `['open_knock_knock','start_invite','confirm_invite','intertitle_continue']` (Lucia), `mark_pending` ghi trước click, `run_seq` không đổi. Ca âm, đều không gửi `确认` và không click sau khi dừng: `[已办]`, sai tên/tên một phần, thẻ không nút/không `赴约对象`/header người khác, hộp có `次数`, tên hộp lệch, loading quá 90 s (`timeout_loading`, ≈ 91 s ảo), click mở/bắt đầu/xác nhận/intertitle không ack, intertitle không khớp, HUD nhân vật khác, file progress hỏng, khóa cũ `IN_PROGRESS`, `awaiting_done`, `max_quests_reached`, `user_stop`, màn lạ, thiếu cổng, cần cuộn chưa kiểm chứng (`list_scroll_unverified`, `list_truncated`).

## Điều chưa xác nhận
- Nangong Yu: hộp mời chỉ có văn bản (gắn trên khung `L03`, origin "chỉ văn bản"); loading sau mời mượn khung `N14` (loading sau thoát), Lucia cũng không có ảnh loading sau mời riêng.
- Toạ độ nút `...` `(1417,901)` vs `(1425,892)` chưa phân định; chưa có xác nhận live.
- Cuộn danh bạ chưa kiểm chứng; ngưỡng `list_truncated` (`ROW_PITCH=122`) rút từ một fixture 4 hàng.
- `partner_selected` chỉ kiểm nhãn `赴约对象`, không kiểm chân dung.
- Test `10(g)` (thẻ thiếu nút) dựng bằng cách nhân đôi mục OCR của nút, vì bỏ hẳn mục này khiến `classify` rơi từ `CARD` về `CONTACT_LIST`.
- Chưa chạy game, chưa kiểm live (đúng phạm vi).

## Rủi ro
- `invite.py` ghi khóa `INVITE_UNCONFIRMED` trước click: click bị từ chối hoặc không ack sẽ để lại khóa, lần chạy sau dừng `possible_prior_invite` (cố ý, fail-closed).
- `decide_confirm` thêm tham số `full_names` (lệch chữ ký phase); Phase 6/8 cần dùng đúng.
- Bốn mã Phase 6 theo kế hoạch (`unexpected_screen`, `unacknowledged_click`, `companion_unknown`, `progress_unreadable`) đã được Phase 5 phát và xóa khỏi `PENDING_EMITTERS`; Phase 6 vẫn có thể tham chiếu.
- Chất lượng mã do sidekick viết test, điều phối viên đã xem báo cáo và chạy lại các kiểm cuối; không có thay đổi `invite.py` sau test.
