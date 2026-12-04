---
title: "Phase 8: App integration"
status: todo
priority: P1
effort: 6h
dependencies: [7]
---

# Phase 8: App integration

## Goal

Nối runner thuần Phase 6/7 vào `knock_knock_mac` ở mức an toàn: tạo hai node quest mới, cờ cấu hình, adapter `QuestPorts`, test chuỗi node trong điều kiện giả, và chừa seam rõ ràng cho việc ghép nối thật với luồng legacy sau khi luồng mời được sửa/merge main.

## Context

- Phương án đã chốt là **A — một lượt liền**: khi `quest_runner_enabled` bật và seam đã được nối thật, luồng legacy chạy nguyên trạng `传送到录像店` (Teleport to Video store) → `清理过期邀约` (Clear expired invitations) → mời; luồng legacy vẫn `Transport` và đọc `剩余邀约` (Remaining invitations). Sau đó mới sang quest.
- Quyết định “không `Transport`, không đọc bộ đếm” chỉ áp dụng cho gói `quest/` và nhánh quest-only.
- Việc ghép nối thật vào cạnh `结束` (End) của luồng legacy **không làm trong phase này**. Luồng mời hiện thiếu click xác nhận chọn nhân vật (`挑选代理人` (Pick agent) → `点击邀约` (Click invite)); chủ dự án sẽ sửa ở nhánh main trước.
- Phase này có effort 6h vì phải tạo seam, node xác nhận, điểm vào quest-only tạm thời và test chuỗi node giả; log legacy đã chuyển sang phase-11.

## Context: đọc / không đọc
Đọc: contract Phase 6/7; `app.py:782-800`, `:920-975`, `:1358-1400`, `:1973-1977` và các dòng tìm được bằng `rg -n 'touch_drag_hold\|def _click' knock_knock_mac/app.py`; `tests/conftest.py`; `config.py`, `setting_flyout.py`; `tests/test_trust_baseline_equiv.py`.
Không đọc: toàn bộ `app.py`, audit, node Ben không liên quan.
Ước tính context: 120–180k token.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/adapter.py`.
- Modify: `knock_knock_mac/config.py`, `knock_knock_mac/setting_flyout.py`, `knock_knock_mac/app.py`, `docs/gameplay/knock-knock.md`.
- Create/modify: `tests/test_quest_app_gate.py`, `tests/test_quest_node_chain.py`, `tests/test_trust_baseline_equiv.py` (allow-list nếu cần).

## Tasks & Steps

1. Adapter cổng: joystick qua `touch_drag_hold`, click qua controller, chụp/OCR qua app hiện có. Trước mỗi xung lấy frame mới và kiểm còn `WORLD_COMPANION`; input trả `False` ⇒ `input_failed`. Không gọi `key_tap`.
2. Adapter không chạy lại `deny_click`; chỉ nối `controller.click`. Mọi đường tới click trong quest đã đi qua `gated_click`; nếu `gated_click` trả mã D thì runner dừng ngay, không gửi input nào nữa. Chữ ký logic: `deny_click(observation, expect: ClickExpectation(screen, target_text, full_names)) -> reason | None`; từ khóa tiêu hao chỉ xét trong vùng hộp xác nhận/thẻ, không xét chữ thoại. Có fixture `次数` (count)/`¥`/tên lệch/cửa hàng/thanh toán/mini-game/chiến đấu/`UNKNOWN` ⇒ không gọi `controller.click`.
3. Cấu hình: `quest_runner_enabled=False` mặc định; `quest_character_ids`; `max_quests_per_run=3`; `quest_allow_imported=False`; `quest_dry_run=False`; `quest_perception_probe=False`. UI v1 chỉ hiện `quest_runner_enabled` bằng `SwitchSettingCard`; nếu `quest_allow_imported` bật trong file thì UI hiển thị cảnh báo ngắn, phần còn lại chỉ trong file cấu hình.
4. `quest_dry_run`: runner kiểm trước khi gọi cổng input, ghi `intent` với `dry_run=true` rồi trả `RunResult('stopped','dry_run')`, không gọi adapter. `quest_perception_probe`: chỉ chụp/đo shift/heading/marker mỗi 1 s, tối đa 5 phút. Bật hai cờ cùng nhau ⇒ `config_conflict`.
5. Tạo hai node mỏng:
   - `同行-运行` (Companion-run): chạy quest runner core.
   - `同行-确认` (Companion-confirm): mở danh bạ, chỉ đọc, đối chiếu `[已办]` (Done), đóng `COMPLETED`/`PENDING_VERIFY` thành `CLOSED_DONE`, ghi `awaiting_done`/`skipped_no_profile`, không click nhiệm vụ.
   Quest-only định tuyến theo status: `同行-运行` (Companion-run) kết thúc bình thường (`no_pending_card`, `max_quests_reached`, hết vòng) ⇒ `同行-确认` (Companion-confirm) → `结束` (End). Mọi mã nhóm C/D, kể cả khi `同行-确认` tự dừng C/D ⇒ node `同行-停止` (Companion-stop): không click, không joystick, không gọi `结束` (End), chỉ ghi `RunResult` và trả `round_fail(<mã>)`. Trước phase-11, `quest_runner_enabled=True` nghĩa là quest-only; điểm vào cụ thể nằm ở bước 7. Sau phase-11 cờ này chuyển nghĩa thành một-lượt-đủ.
6. Chừa seam ghép nối một-lượt-đủ: định nghĩa status `转同行` (To companion). Thiết kế đích sau merge là: mọi status hiện đi vào `结束` (End) của luồng legacy, chỉ khi `quest_runner_enabled` bật, được thay bằng `转同行` → `同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), theo bước 5; không xóa cạnh cũ. Trong phase này chỉ test seam bằng chuỗi node giả/mocked statuses; không sửa thật các cạnh của luồng legacy vì luồng mời chưa hoàn thiện.
7. Dòng đầu `transport_to_video_store`: kiểm `config_conflict` trước `_clock_mode()`; bật cùng Ben/học/đồng hồ ⇒ dừng `config_conflict`. **Trước khi seam được nối thật**, `quest_runner_enabled=True` nghĩa là quest-only: ngay sau kiểm xung đột, trả status `同行模式` (Companion mode), rồi định tuyến `同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), không qua `Transport`. Khi phase-11 nối seam, xóa nhánh này trong cùng thay đổi. Thêm test `test_quest_only_entry_removed_when_seam_wired`: nếu đồ thị thật có cạnh `转同行` (To companion) từ node legacy thì cạnh `传送到录像店` (Teleport to Video store) → `同行-运行` (Companion-run) phải không còn.
8. Không thêm log legacy ở phase này để tránh xung đột với bản sửa `挑选代理人` (Pick agent)/`点击邀约` (Click invite) trên main; phần log legacy thuộc phase-11.
9. Frame saver/novelty của quest che đúng vùng (1380,1010)–(1920,1080).
10. Tài liệu người dùng: cách đọc trạng thái khóa và lối thoát cuối cùng là xóa tay mục trong `quest_progress.json`; không UI reset v1.
11. Allow-list node/test baseline chỉ cập nhật tối thiểu để nhận `同行-` (Companion-); khi cờ tắt chuỗi hành động app cũ không đổi.

## Verification

- `pytest -q tests/test_quest_app_gate.py tests/test_quest_node_chain.py tests/test_quest_runner.py tests/test_quest_replay.py`
- Test cờ tắt: chuỗi node/app cũ không đổi.
- Test cờ bật trong điều kiện giả: seam `转同行` (To companion) → `同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), theo bước 5 đúng thứ tự, không xóa cạnh cũ.
- Test `quest_dry_run`/`quest_perception_probe` không gọi `controller.click/touch_drag_hold`; bật đồng thời ⇒ `config_conflict`.
- Test `deny_click` có fixture nhóm D ở Phase 2; ở phase này test `test_quest_stop_chain_sends_no_input`: với mỗi mã C/D, FakeController ghi 0 click/0 joystick sau khi `同行-运行` trả status.
- `pytest -q tests`; `python scripts/validate_plugin.py --repo . --strict`; `git diff --check`.

## Success Criteria

- [ ] Hai node quest mới chạy được trong chế độ giả/quest-only.
- [ ] Seam một-lượt-đủ được định nghĩa và test bằng mock, nhưng chưa nối thật vào legacy.
- [ ] Cờ tắt thì luồng cũ không đổi.
- [ ] Không có đường input nào vượt lớp chặn D.
