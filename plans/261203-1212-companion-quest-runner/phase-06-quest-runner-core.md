---
title: "Phase 6: Quest runner core"
status: todo
priority: P1
effort: 4h
dependencies: [3, 4, 5]
---

# Phase 6: Quest runner core

## Goal

Ghép mời → arrival → tiếp cận → hội thoại → free-walk → thoát thành runner thuần logic qua `QuestPorts`, không chạm `app.py`. Phase này sở hữu máy trạng thái nhiệm vụ, vòng hội thoại, vòng nhiều nhiệm vụ, replay offline và `confirm_contacts`; writer/resume chi tiết nằm ở Phase 7.

## Context

- Chuỗi quan sát: Nangong Yu/Lucia đều đi từ thẻ danh bạ tới world đồng hành, hội thoại, toast Trust, `自由同行` (Free companion), rồi thoát.
- Không bọc `EncounterRunner`; `quest/dialogue_runner.py` theo observe → decide → act → ack. `QuestConfig` đặt trong `quest/runner.py`.
- Quy tắc thoát: hội thoại đã kết thúc (`main_done=true`) + tracker `自由同行` (Free companion) ổn định 2 frame ⇒ có thể thoát; `trust_seen` chỉ là bằng chứng phụ.
- Phase này là runner thuần; phần app/adapter/seam ở Phase 8.
- Effort 4h trong tổng 6h của Phase 6 cũ vì phần máy trạng thái/hội thoại/vòng nhiều nhiệm vụ chiếm khối lượng chính; 2h còn lại chuyển sang Phase 7 runlog/resume.

## Context: đọc / không đọc
Đọc: contract Phase 2–5; `trust/encounter_runner.py:99-212`; fixture replay; file `quest/` mới; MANIFEST.
Không đọc: audit, `app.py`, test trust lớn, ảnh thừa.
Ước tính context: 100–150k token.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/runner.py`, `quest/dialogue_runner.py`.
- Create: `tests/test_quest_runner.py`, `tests/test_quest_replay.py`.

## Tasks & Steps

1. Máy trạng thái một nhiệm vụ: `INVITE → ARRIVAL → APPROACH_1 → OPENING → APPROACH_2 → MAIN → FREE_WALK → EXIT → DONE`. Mỗi trạng thái xác định bằng `QuestScreen` + tracker/overlays.
2. `OPENING/MAIN`: `quest/dialogue_runner.py`; chỉ bấm đáp án trong hồ sơ; mọi click của runner/dialogue/invite/thoát đi qua `gated_click`, không gọi `ports.click` trực tiếp; giới hạn `max_clicks=80`, `max_steps=320`, vượt `max_steps` ⇒ `max_steps`; màn lạ ⇒ dừng + novelty; một click rồi chờ ack. Test replay chuỗi Nangong Yu tổng hợp theo `dialogue_log.jsonl` và ghi rõ là tổng hợp.
3. Lấy nét/tương tác: click `(1577,803)` đúng một lần khi `ARROWS` ổn định; không vào thoại sau click ⇒ `interact_no_effect`.
4. `FREE_WALK`: “hội thoại đã kết thúc” = checkpoint có `main_done=true` (mọi bước bắt buộc của MAIN đã có `result`) **và** `WORLD_FREE` ổn định 2 frame. Thiếu checkpoint/danh tính ⇒ `companion_unknown`.
5. Thoát đồng hành: ba click, mỗi click xác nhận OCR màn tiếp theo; chỉ bấm `确认` (Confirm) khi chữ khớp `是否结束与<tên>的同行邀约？` (End the companion invitation with <name>?) với `full_names` và không có chữ tiêu hao; không khớp tên ⇒ `STOP('exit_name_mismatch')`, không bấm `取消` (Cancel), để nguyên hộp. `WORLD_FREE` khi resume: kiểm checkpoint **và** tên trong hộp thoát rồi mới thoát.
6. Tiến trình sau `EXIT`: thấy toast Trust ⇒ `mark_completed`; không thấy ⇒ `mark_pending_verify` + cảnh báo `trust_not_observed`. Ghi `completed` hoặc `pending_verify` đúng một lần. Lần đọc danh bạ sau thấy `[已办]` (Done) đúng tiêu đề ⇒ `close_done` từ `COMPLETED` hoặc `PENDING_VERIFY`. `close_expired`/`closed_expired` chỉ là `reserved` trong v1: có ở store/test đơn vị, chưa tự đóng vì chưa có fixture `已过期` (Expired).
7. Vòng nhiều nhiệm vụ: sau khi thoát về world, đọc danh bạ từ trên xuống. Runner gọi `begin_real_run(run_id)` đúng một lần ngay sau lần đọc danh bạ đầu tiên của lượt, trừ khi `quest_dry_run`/`quest_perception_probe`; `invite.py` và `confirm_contacts` không gọi. Ánh xạ hàng → hồ sơ bằng `card_title` sau chuẩn hóa; luật từ chối trùng `card_title` thuộc loader Phase 2. Với mỗi hàng `[待办]` (To-do):
   - bản ghi đang `COMPLETED`/`PENDING_VERIFY` nhưng chưa `CLOSED_*`: `run_seq - set_seq ≤ 1` ⇒ `awaiting_done`; `run_seq - set_seq ≥ 2` ⇒ `possible_prior_invite` kèm hướng dẫn người chơi kiểm tra/xóa tay bản ghi khóa cũ sau khi xác nhận lượt trước đã kết thúc;
   - bản ghi đang `INVITE_UNCONFIRMED`/`IN_PROGRESS` ⇒ `possible_prior_invite` nhóm C, dừng lượt;
   - bản ghi đã `CLOSED_*` ⇒ đây là lượt mới, được làm;
   - không có hồ sơ hợp lệ ⇒ `skipped_no_profile`.
   Khi quét thấy `[已办]` (Done) đúng tiêu đề cho bản ghi đã `CLOSED_DONE`, chỉ ghi kết quả `already_completed` và không làm gì thêm. Tối đa `max_quests_per_run=3`. Kết thúc lượt: hết hàng hợp lệ ⇒ `no_pending_card`; đủ số nhiệm vụ ⇒ `max_quests_reached`.
8. Resume theo màn ở mức máy trạng thái: `LOADING` chờ có hạn; `WORLD_COMPANION` tiếp cận/tương tác; `DIALOGUE/CHOICE/INTERTITLE` chỉ tiếp tục khi checkpoint đang `OPENING/MAIN` hoặc OCR tên người nói khớp `contact_names`, nếu không ⇒ `dialogue_owner_unknown`; overlay toast dùng `wait_toast` tối đa 10 s rồi phân loại lại; `EXIT_PANEL/EXIT_CONFIRM` hoàn tất thoát; `UNKNOWN` dừng. Quyết định theo `intent` cuối thuộc Phase 7.
9. Giới hạn: điều hướng 80 xung/1500 s là tổng cho cả lượt; loading sau xác nhận mời/thoát 90 s; tracker sau thoại dùng `wait_tracker` tối đa 15 s, quá hạn ⇒ `timeout_tracker`; tổng runner 45 phút ⇒ `timeout_run`.
10. `confirm_contacts(ports, store, profiles) -> ConfirmSummary` thuần; node `同行-确认` (Companion-confirm) ở Phase 8 chỉ gọi hàm này; test đóng `COMPLETED`/`PENDING_VERIFY`, `awaiting_done`, `skipped_no_profile`.
11. Replay offline: Lucia/Nangong Yu; hai nhiệm vụ liên tiếp; ca không còn `[待办]` (To-do) ⇒ kết thúc.

## Verification

- `pytest -q tests/test_quest_runner.py tests/test_quest_replay.py`
- Test trạng thái khóa: `pending_verify → CLOSED_DONE`, `CLOSED_EXPIRED`, `awaiting_done`, `already_completed`, `no_pending_card`, `max_quests_reached`.
- Ca âm: lựa chọn lạ, companion khác, click không ack, tracker đổi giữa chừng, hộp thoại tiêu hao, file progress hỏng.
- Test bảng lỗi: C/D không gửi input; A tối đa một retry; B có hạn.
- Test AST: không có `ports.click(` trong `knock_knock_mac/quest/**` ngoài `guard.py`.
- `pytest -q tests`; `python scripts/validate_plugin.py --repo . --strict`.

## Success Criteria

- [ ] Replay offline hai nhân vật tới thoát đồng hành.
- [ ] Replay hai nhiệm vụ liên tiếp và ca hết thẻ đúng hành vi.
- [ ] `confirm_contacts` có test đơn vị và không click nhiệm vụ.
