# Verification: Phase 7 (runlog + resume), 2026-12-04 02:58 ICT

Status: **DONE_WITH_CONCERNS**

## Lệnh và kết quả (nguyên văn đuôi)

Môi trường: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`, cwd là worktree `knock-trust-ben`.

1. `pytest -q tests/test_quest_runlog.py | tail -n 30` (worker, chạy lần đầu):
```
40 passed in 18.03s
```
2. `pytest -q tests/test_quest_errors.py tests/test_quest_runner.py tests/test_quest_replay.py tests/test_quest_invite.py | tail -n 15`:
```
122 passed in 23.57s
```
3. Chạy lại lúc xác nhận cuối, `pytest -q tests/test_quest_runlog.py tests/test_quest_errors.py`:
```
..................................................                       [100%]
50 passed in 18.41s
```
4. `pytest -q tests | tail -n 15` (toàn bộ, worker chạy sau khi code xong):
```
948 passed, 5 warnings in 174.88s (0:02:54)
```
(5 warning là PytestCollectionWarning có sẵn, không liên quan. Không test cũ nào đỏ.)
5. `python scripts/validate_plugin.py --repo . --strict` (exit 0), đuôi:
```
PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac
PASS file knock_knock_mac/__init__.py
```
6. `git diff --check` ⇒ exit 0, không output.

## File tạo/sửa

- Sửa: `knock_knock_mac/quest/runlog.py` (≈1038 dòng; thêm writer/reader/summarize/resume/`QuestRunLog`/`run_logged`; `RunResult`/`RunSummary` giữ nguyên).
- Tạo: `tests/test_quest_runlog.py` (40 test).
- Sửa: `tests/test_quest_errors.py` (`PENDING_EMITTERS` rỗng; `test_phase_seven_emitters_present`).
- Sửa: `tests/quest_harness.py` (patch `build_observation` cho `runlog_module`).
- Tạo: `plans/reports/phase-07-contract.md`, báo cáo này.
- Không sửa: `runner.py`, `invite.py`, `dialogue_runner.py`, `guard.py`, `progress.py`, `errors.py`, `app.py`/`config.py`/`setting_flyout.py`, `trust/*`, kế hoạch. Không commit/push/bump version. Không chạm game/OD.

## Đã kiểm chứng

- Ghi-trước: test kiểm ngay trong `game.click` rằng dòng intent đã nằm trong file; mọi intent của lượt Lucia sạch đều có `result`.
- Runlog không ghi được: từ đầu ⇒ 0 screenshot, 0 click, status `runlog_unwritable`; fsync chết giữa chừng ⇒ không click nào sau đó, status cuối `runlog_unwritable`.
- Bảng resume (1)–(6) từng dòng × (result bị đứt dở | không có result), kiểm cả mã dừng lẫn tác dụng lên store.
- Ca âm: progress hỏng, mâu thuẫn runlog↔store, dòng `flow=legacy`/`legacy_runs/` không ảnh hưởng.
- Crash matrix: 19 click của luồng Lucia × {before, after}, khởi động lại bằng store mới từ cùng file; không exception, không click lặp (chế độ after), mọi status cuối thuộc bảng mã; xuất hiện `possible_prior_invite` và `unacknowledged_click` như kỳ vọng.

## Điều chưa xác nhận / rủi ro

- Khung hình, OCR đều từ fixture; ack `screen_changed` dùng chữ ký thô crc32 của ảnh thưa. Trên game thật có hoạt ảnh, ack có thể đến sớm hơn ack ngữ nghĩa, nên crash trong khoảng "đã gửi click, chưa thấy ack ngữ nghĩa" nhưng sau screenshot kế tiếp có thể không được bảo vệ bằng bảng resume (khi đó dựa vào quan sát màn của runner). Cần Phase 9 (live) đo lại.
- Crash matrix dùng `BaseException` trong tiến trình, chưa kiểm tra bằng kill tiến trình thật; dòng đứt dở được mô phỏng bằng cách cắt dòng cuối.
- `runner.py` chưa tự dùng runlog; chỉ `run_logged` kết nối. Phase 8 phải gọi `run_logged` (không gọi `QuestRunner` trực tiếp), nếu không sẽ mất ghi-trước.
- `dry_run`/`perception_probe`: `run_logged` chỉ ghi `run_start`/`run_result`; hành vi đo mỗi 1 s tối đa 5 phút (Phase 8 bước 4) chưa làm.
- Ruff trên file mới còn vài cảnh báo kiểu RUF100/BLE001/I001, giống nhiễu có sẵn trong `tests/test_quest_replay.py`; không sửa theo convention repo.
- Review tay `runlog.py`: `run_logged` gọi `log._write_safe` (private) cho event `resume_decision`; chấp nhận được, có thể làm công khai khi refactor.
- Lượt Lucia replay sạch có kết quả thứ hai `unacknowledged_click` do harness, không phải do Phase 7.
