# Verification: Quest Phase 4 (Navigator state machine)

Ngày: 2026-12-04 ICT. Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`, `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Không chạm game.

## Lệnh và kết quả (đuôi nguyên văn)

1. `pytest -q tests/test_quest_geometry.py tests/test_quest_navigator.py tests/test_quest_replay_nav_csv.py tests/test_quest_errors.py | tail -n 5`
```
....................................................                     [100%]
52 passed in 8.24s
```
2. `pytest -q tests | tail -n 3`
```
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
792 passed, 5 warnings in 138.82s (0:02:18)
```
(5 warnings là `PytestCollectionWarning` của `TestContext` trong test trust cũ, không phải Phase 4.)

3. `python scripts/validate_plugin.py --repo . --strict | tail -n 6` (không dòng FAIL nào; đếm `grep -ci fail` = 0)
```
PASS versionCode 9
PASS risk automation,ocr,process
PASS file knock_knock_mac/factory.py
PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac
PASS file knock_knock_mac/__init__.py
```
4. `git diff --check` -> không output, exit 0.
5. `ruff check` trên file Phase 4 tạo/sửa -> `All checks passed!`

## File
Tạo: `knock_knock_mac/quest/geometry.py`, `knock_knock_mac/quest/navigator.py`, `tests/sim_world.py`, `tests/test_quest_geometry.py`, `tests/test_quest_navigator.py`, `tests/test_quest_replay_nav_csv.py`, `plans/reports/phase-04-contract.md`, báo cáo này. Sửa: `tests/test_quest_errors.py` (xóa 15 mã khỏi `PENDING_EMITTERS` + test mới). Không đụng `trust/`, `app.py`, `config.py`, `setting_flyout.py`, kế hoạch.

## Phủ kiểm chứng
- 28 test Navigator trên simulator: đường thẳng, trượt tường chéo, hành lang L, kiosk/tượng (thoát bằng quét), tường kín (`blocked`), hai tầng (`level_mismatch`), NPC kịch bản, NPC sau lưng camera (`focused`, không `level_mismatch`), marker mất 10 s, marker mất vĩnh viễn (có/không nhãn), heading outlier tương quan, quán tính 20%, màn lạ giữa chừng (không xung nào sau đó), `user_stop`, `heading_unreadable`, thăm dò thành công, `timeout_nav` (xung/giây), `focus_exhausted` (10 mục), `input_failed`, thiếu cổng, `AMBIGUOUS` 1/2 lần, bỏ nhập, log đủ cột, `click`/`now` không bao giờ được gọi.
- Hình học khớp các hàng log thật (joystick_log pulse 3 `phi=128.768542`, x2=318.625449, y2=829.094066; `h_est` lucia/quest2).
- Replay CSV: 44 xung chấm, 18 match / 26 diverge có lý do trong tập đóng; kết thúc cả 6 CSV là `USER_STOP` (hết kịch bản), không `UNSAFE_SCREEN`/`INPUT_FAILED`/`HEADING_UNREADABLE`.
- `PLAYER_CENTER`: 15 mẫu, lỗi trung vị 13.35° so với 11.66° ở `CENTER`; đọc được 46/46 crop ở cả hai tâm.

## Điều chưa xác nhận
- Chưa chạy trên game: simulator là mô hình của tôi (camera trôi 25%/xung, NPC chặn), không phải ground truth. Chuỗi quét/lấy nét chưa từng chạy liền mạch trên game.
- `PLAYER_CENTER` chưa chứng minh tốt hơn `CENTER` bằng chứng ngoài; chỉ "không tệ hơn đáng kể".
- `label_zone_px=30`, `close_marker_px=14`, `settle=0.8` chưa được hiệu chỉnh live ngoài giá trị prototype.
- Replay dùng marker giả theo bearing `b` đã ghi; chưa kiểm marker thật + tâm PLAYER_CENTER trong replay.
- Màn không phải `WORLD_COMPANION` dừng ngay: nếu HUD/tracker chớp tắt khi đi, trên game thật có thể dừng sớm `unsafe_screen` (hành vi an toàn theo kế hoạch, chưa có dữ liệu tần suất).
- Replay thực chất cho thấy chuỗi `primary,retry,sweep,forward` chỉ khớp ở `block2_log`; ở `block_probe_log` sweep STILL nên Navigator thử sweep tiếp.

## Rủi ro
- Đồng hồ ảo chỉ đếm sleep + xung; thời gian xử lý ảnh/OCR không tính (Phase 6 phải áp `timeout_run` thật).
- Mỗi vòng 3 lần chụp+OCR; trên máy thật có thể chậm hơn mô hình (không ảnh hưởng đúng/sai, ảnh hưởng thời gian).
- `ReasonCode.USER_STOP`/`UNSAFE_SCREEN` đã chuyển sang emitter của Phase 4; phase 6/7 không được quên phát mã tương ứng ở các chỗ khác của runner.

## Ngân sách context
Dưới cận trên 220k (≈130–170k của điều phối viên); không cần handoff.

Status: DONE_WITH_CONCERNS
