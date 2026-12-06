---
title: "Phase 7: Runlog and resume"
status: todo
priority: P1
effort: 2h
dependencies: [6]
---

# Phase 7: Runlog and resume

## Goal

Hoàn thiện `quest/runlog.py` writer/reader/resume cho runner Phase 6: ghi-trước mọi input, chịu được đóng ngang, quyết định tiếp tục đúng theo `intent` cuối và không click lặp.

## Context

Phase 2 đã định nghĩa kiểu `RunResult`/`RunSummary`; Phase 6 đã có máy trạng thái runner. Phase này tách riêng vì runlog/resume là phần hẹp nhưng dễ lỗi. Effort 2h trong tổng 6h của Phase 6 cũ.

## Context: đọc / không đọc
Đọc: contract Phase 2 và 6; `quest/runner.py`, `quest/runlog.py`; fixture runlog tổng hợp.
Không đọc: audit, `app.py`, ảnh không liên quan, test trust lớn.
Ước tính context: 60–100k token.

## Files to Create / Modify

- Modify: `knock_knock_mac/quest/runlog.py` (thêm writer/reader/resume).
- Create: `tests/test_quest_runlog.py`.

## Tasks & Steps

1. `quest_runs/<run_id>.jsonl` flush+fsync theo kiểu ghi-trước. `intent` trước mọi hành động có hậu quả, `result` sau ack, chuyển trạng thái, `resume_decision`, `RunResult`; trường `flow=quest`; writer legacy tách riêng ở phase-11. `summarize(path) -> RunSummary` chỉ đọc. Ghi `intent` thất bại ⇒ không gửi input, `STOP('runlog_unwritable')`; `summarize` chịu được dòng cuối hỏng. Nguồn sự thật khi resume: `QuestProgressStore` cho pending/completed, runlog cho `intent` cuối; mâu thuẫn ⇒ `progress_unreadable`. Resume chỉ đọc `quest_runs/`, file mới nhất chưa có `RunResult`, và chỉ các dòng `flow=quest`; không đọc `legacy_runs/`.
2. Bảng `resume_decision` theo loại `intent` cuối không có `result`:
   1. xung joystick ⇒ đo lại rồi tiếp tục;
   2. `ADVANCE` ⇒ quan sát lại và quyết định mới từ frame mới;
   3. `CLICK_OPTION` còn thấy đúng `CHOICE` ⇒ `unacknowledged_click`; nếu màn đã qua thì khớp theo neo;
   4. click mời/`确认` (Confirm) mời ⇒ đúng `WORLD_COMPANION` thì gọi `mark_in_progress` rồi tiếp tục, ngược lại `possible_prior_invite`;
   5. nút tương tác ⇒ `DIALOGUE` thì tiếp tục, còn world ⇒ `interact_no_effect`;
   6. `确认` (Confirm) thoát còn `EXIT_CONFIRM` ⇒ `unacknowledged_click`; loading/world thường ⇒ áp quy tắc sau `EXIT` của runner.
   Dòng cuối JSON hỏng coi như intent chưa có result. Test từng dòng (1)–(6).
3. Log/novelty: ảnh che vùng (1380,1010)–(1920,1080). Kết thúc luôn ghi `RunResult`.

## Verification

- `pytest -q tests/test_quest_runlog.py`
- Ca âm: resume không bấm đôi, file progress hỏng, runlog không ghi được, dòng cuối JSON hỏng.
- Test ngắt giữa `intent`/`result` ở mọi bước → không click lặp, dừng đúng mã.
- `pytest -q tests`; `python scripts/validate_plugin.py --repo . --strict`.

## Success Criteria

- [ ] Runlog đủ để chẩn đoán/tiếp tục sau đóng ngang.
- [ ] Resume chỉ đọc `flow=quest` trong `quest_runs/`.
- [ ] Không có click/input lặp sau đóng ngang trong các ca test.
