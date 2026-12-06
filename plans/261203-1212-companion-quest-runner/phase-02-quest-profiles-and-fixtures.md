---
title: "Phase 2: Quest profiles and contracts"
status: todo
priority: P1
effort: 4h
dependencies: [1]
---

# Phase 2: Quest profiles and contracts

## Goal

Tạo gói `knock_knock_mac/quest/` với hồ sơ nhiệm vụ dạng dữ liệu JSON, schema/loader an toàn, hợp đồng quan sát/phân loại màn, tiến trình pending, và bảng lỗi dừng an toàn. Chưa có logic điều hướng hay chạm game.

## Context

- Mẫu để theo: `knock_knock_mac/trust/profiles.py`, `trust/ports.py`, `trust/decisions.py`. Quy ước plugin: import tương đối, kiểu đầy đủ, comment/docstring tiếng Trung như file hiện có, chữ Trung kèm nghĩa khi viết tài liệu. Theo quy ước plugin (`app.py` hiện có), không theo `AGENTS.md` của repo OD.
- Không sửa `trust/*` (Ben). Chỉ import từ `trust/` khi cần (`ContactName`, `OcrItem`); `QuestSource` định nghĩa trong `quest/profiles.py`.
- Bảng phân loại lỗi/dừng an toàn trong `plan.md` là hợp đồng bắt buộc; `quest/errors.py` phải là nơi định nghĩa enum + bảng duy nhất.

## Context: đọc / không đọc
Đọc: `plan.md` mục lỗi/khóa/context; `plans/reports/verification-261203-2323-quest-phase1.md` + `tests/fixtures/quest/MANIFEST.md` (Phase 1 không có file contract); `trust/profiles.py`, `trust/ports.py`, `trust/decisions.py`, `trust/lumina.py` quanh dòng 206.
Không đọc: audit r1–r7; `app.py`; ảnh `.od-test/`; test trust lớn.
Ước tính context: 110–150k token (bảng trong `plan.md`).

## Files to Create / Modify

- Create: `knock_knock_mac/quest/__init__.py` (rỗng), `quest/profiles/nangong_yu.json`, `quest/profiles/lucia.json`, `quest/profile_schema.py` hoặc schema JSON tương đương, `quest/profile_loader.py`, `quest/profiles.py` (dataclass trong bộ nhớ), `quest/ports.py`, `quest/screens.py`, `quest/observer.py`, `quest/dialogue.py`, `quest/errors.py`, `quest/guard.py`, `quest/runlog.py` (chỉ kiểu `RunResult`/`RunSummary`), `quest/progress.py`, `tests/test_quest_profiles.py`, `tests/test_quest_profile_loader.py`, `tests/test_quest_decisions.py`, `tests/test_quest_errors.py`, `tests/test_quest_progress.py`, `tests/test_quest_guard.py`.

## Tasks & Steps

1. `QuestProfile` dataclass trong bộ nhớ: `character_id`, `event_id: str` (ổn định, ví dụ `lucia_special_recipe`, `nangong_tycoon`, không suy ra từ OCR), `contact_names`, `full_names`, `card_title`, `meet_tracker_anchors`, `arrival_intertitles`, `steps`, `exit_confirm_patterns`, `notes` (ví dụ: ảnh hưởng đáp án tới Trust chưa biết). Một bước `choice` có thể có nhiều đáp án được phép, mỗi đáp án có `preferred: bool` và `source`; v1 chỉ dùng `preferred`/đã quan sát.
2. Hồ sơ là JSON trong `quest/profiles/*.json`, có `schema_version`. JSON chỉ chứa quy tắc “ở bước có neo chữ này thì bấm nút có chữ kia”: neo OCR, đáp án, tên liên hệ, tiêu đề thẻ, neo tracker, loại bước, nguồn. CẤM mọi tọa độ, lệnh, đường dẫn, mã, URL, số xung. `additionalProperties: false`; giới hạn ≤64 KB, ≤100 bước, mỗi chuỗi ≤200 ký tự.
3. `quest/profile_loader.py` kiểm hợp lệ khi nạp bằng validator viết tay stdlib, KHÔNG dùng `jsonschema`: đọc tối đa 65537 byte, từ chối trước parse nếu vượt; từ chối khóa trùng/NaN/Infinity, độ sâu ≤6, số duy nhất là `schema_version`; chuỗi không ký tự điều khiển/ẩn/đảo chiều; `character_id`/`event_id` khớp `^[a-z0-9_]{1,40}$`; `exit_confirm_patterns` là chuỗi literal có đúng một `<name>`, không regex. Loader từ chối hai hồ sơ trùng `card_title` sau chuẩn hóa. Hồ sơ không hợp lệ ⇒ `profile_invalid`. Validator đầy đủ kiểm: khóa bắt buộc, kiểu, độ dài, danh sách đáp án không rỗng cho bước `choice`/`single`, không khóa lạ, không dữ liệu bị cấm. `QuestSource(str, Enum)` định nghĩa trong `quest/profiles.py`, không import `Source` của trust; nguồn mỗi đáp án ∈ `observed|guide|imported|unknown`. Nhập/xuất tách sang phase tuỳ chọn Phase 10; v1 lõi chỉ dùng hai hồ sơ JSON đi kèm. Quy tắc chốt cho Phase 10: tên đích `<character_id>__<event_id>.json`, ghi nguyên tử vào thư mục người dùng, từ chối symlink/ghi đè bundled; nguồn nhập luôn giữ `imported`; chỉ chạy khi có trong `quest_character_ids` **và** cờ riêng `quest_allow_imported=True` (mặc định False); `RunResult` có cảnh báo `imported_profile`.
4. `quest/progress.py` (`QuestProgressStore(path)`): `load_error`, `mark_pending()`, `mark_in_progress()`, `mark_completed()`, `mark_pending_verify()`, `close_done(card_title)`, `close_expired(character_id,event_id)` (`reserved` trong v1), `checkpoint(character_id,event_id,stage,main_done: bool,trust_seen: bool)`; `begin_real_run(run_id) -> int`: tăng và ghi nguyên tử `run_seq`, trả giá trị mới, gọi đúng một lần mỗi lượt; `LockState` enum; `state(character_id,event_id) -> LockState | None` (`load_error` ⇒ raise `ProgressUnreadable`); `mark_pending` chỉ hợp lệ khi `state` là `None` hoặc `CLOSED_*`, trạng thái khác ⇒ raise `LockConflict` và nơi gọi đổi thành `possible_prior_invite`; trạng thái `INVITE_UNCONFIRMED → IN_PROGRESS → COMPLETED | PENDING_VERIFY → CLOSED_DONE | CLOSED_EXPIRED`; `quest_progress.json` có `run_seq: int`, tăng 1 mỗi khi một lượt **thật** (không `quest_dry_run`, không `quest_perception_probe`) đọc xong danh bạ lần đầu; bản ghi lưu `set_seq` khi vào `COMPLETED`/`PENDING_VERIFY`; mọi ghi là nguyên tử bằng tệp tạm + `os.replace`; file `quest_progress.json` cạnh `trust_progress` qua `_trust_base_dir()`.
5. Hai hồ sơ mặc định:
   - Lucia (`卢西娅` (Lucia), thẻ `特供食谱` (Special-supply recipe), tracker `和卢西娅在澄辉坪雕塑处见面` (Meet Lucia at the Chenghui Ping sculpture)): đáp án đã quan sát gồm `我们大城市是这样的` (Our big city is like this), `是什么?` (What is it?), `还有「夜魔使者」专属饮品食谱！` (Still the Night Demon Envoy exclusive drink recipe!), `咖啡的奇特口味会非常新颖` (The coffee's unusual taste would be very novel). Ghi rõ lựa chọn cà phê là chọn đầu theo quy tắc khảo sát và ảnh hưởng Trust chưa biết. `arrival_intertitles=('和卢西娅在澄辉坪随便观门口见面了',)` (Met Lucia at the Suibianguan entrance in Chenghui Ping), nguồn `world_arrival_analyze.json`.
   - Nangong Yu (`南宫羽` (Nangong Yu), thẻ `大富翁南宫羽` (Tycoon Nangong Yu), tracker `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square)): mở đầu có hai lựa chọn `今天有什么计划？` (What's the plan today?) và `那就出发吧` (Then let's set off); nguồn hợp lệ hiện tại là báo cáo quan sát (`observed`, origin `chỉ văn bản, chưa có fixture`). Ba lượt: `合伙人?` (Partner?), `南宫想用这个换取协助?` (Does Nangong want to use this to obtain help?), `南宫经常做这种事？` (Does Nangong often do this kind of thing?).
6. `QuestObservation` (frozen dataclass): `items: tuple[OcrItem, ...]` (toàn khung, đã bỏ item có tâm trong (1380,1010)–(1920,1080)), `option_icon_rows: tuple[int, ...]` (y các hàng có template lựa chọn), `continue_arrow: tuple[int,int] | None`, `tracker_text: str | None` (vùng (65,145,455,330) như `lumina.py:206`), `toast_text: str | None` (vùng (840,54)–(1060,108)), `hud_accompany: bool`. Tạo `quest/observer.py: build_observation(frame, ocr) -> QuestObservation`. Template lấy từ `trust/assets/option-icon.png`, `dialogue-arrow*.png`, `narration-arrow.png` (đã có); test bằng fixture Phase 1.
7. `QuestPorts` (dataclass, giá trị mặc định `None` = năng lực vắng mặt, hành vi fail-closed): `screenshot()` trả BGR 1920×1080, `ocr(frame, rect=None)`, `click(x, y, wait=0.0) -> bool`, `joystick(dx, dy, move_time, hold_time) -> bool`, `sleep(sec)`, `is_stopped()`, `now()`. Ghi rõ đơn vị: toạ độ 1920×1080; test dùng `cv2.imread` (BGR).
8. `QuestScreen` enum và `classify(observation) -> (screen, overlays)`: `CONTACT_LIST, CARD, INVITE_CONFIRM, LOADING, WORLD_PLAIN, WORLD_COMPANION, WORLD_FREE, DIALOGUE, CHOICE, INTERTITLE, EXIT_PANEL, EXIT_CONFIRM, UNKNOWN`. `TRUST_TOAST` là cờ phủ `overlays.trust_toast(kind)`, không phải giá trị `QuestScreen`. `CARD` = `CONTACT_LIST` + neo thẻ (`赴约对象` (Date partner) + `开始邀约同行` (Start inviting companion)) ở pane phải; hai loại này không tính là mâu thuẫn. `CHOICE` chỉ nhận khi có template biểu tượng lựa chọn ở hàng y≈555/650 (±25) và đúng một dòng OCR trong (1420..1840, y±21); chữ ngoài các hàng đó bỏ qua. Fixture: `ocr/lucia/contacts.json`, `frames/L09_choice_two_options_coffee_or_sugar.png`/`frames/N07_choice_two_options_exchange_or_strategy.png`, fixture âm `ocr/lucia/dlg16.json`.
9. `decide_dialogue(profile, observation, progress) -> Decision` thuần: `CLICK_OPTION(text)`, `ADVANCE`, `WAIT`, `STOP(reason)`, `COMPLETE`. Chỉ bấm đáp án thuộc hồ sơ và là `preferred` trong v1; hai nút trở lên không khớp bước nào = `STOP('unknown_choice')`; một nút không có trong hồ sơ = `STOP('unknown_single_option')`; bước khớp neo nhưng đáp án có nguồn `unknown` = `STOP('unverified_step')`; toast Trust chỉ là bằng chứng phụ, không làm điều kiện thoát; không bao giờ bấm theo vị trí.
10. `quest/guard.py`: `CONSUME_KEYWORDS`, `ClickExpectation(screen,target_text,full_names)`, `deny_click(observation,expect) -> ReasonCode | None` thuần; `gated_click(ports,expect,x,y,wait=0.0) -> ReasonCode | None` chụp frame mới → `build_observation` → `deny_click` → `ports.click`, `False` ⇒ `input_failed`; danh sách từ khóa D cố định trong mã, hồ sơ không ghi đè. Guard trả `consume_text` khi thấy từ khóa tiêu hao trong vùng xác nhận/thẻ, `confirm_name_mismatch`/`exit_name_mismatch` khi tên không khớp đích kỳ vọng, `forbidden_screen` khi màn là cửa hàng/thanh toán/mini-game/chiến đấu/`UNKNOWN`. `RunResult`, `RunSummary` định nghĩa trong `quest/runlog.py`; `RunResult` có trường tùy chọn `legacy_run_id`.
11. `quest/errors.py`: enum mã lý do + bảng nhóm A/A′/B/C/D đúng `plan.md`. `tests/test_quest_errors.py` có `PENDING_EMITTERS: dict[ReasonCode,int]` (mã → phase sẽ phát ra). Test hai chiều: mọi mã dùng trong `knock_knock_mac/quest/**/*.py` và `knock_knock_mac/app.py` có trong enum/bảng; mọi mã trong bảng có nơi phát ra, nằm trong `PENDING_EMITTERS`, hoặc được đánh dấu `reserved`. Mỗi phase 4/5/6/7 xóa mã của mình khỏi dict khi viết chỗ phát ra; Phase 9 kiểm dict rỗng. `reserved` v1 chỉ gồm `closed_expired` và (nếu chưa làm Phase 10) `imported_profile`. Kiểm AST: `close_expired(` chỉ xuất hiện trong `quest/progress.py` và test. Phần “C/D không gửi input” kiểm ở Phase 6/7.
12. Hồ sơ giả thứ ba nạp bằng dữ liệu JSON trong test (không thêm vào `PROFILES`): chứng minh `decide_dialogue` chạy với hồ sơ mới mà không sửa code.

## Verification

- `pytest -q tests/test_quest_profiles.py tests/test_quest_profile_loader.py tests/test_quest_decisions.py tests/test_quest_errors.py`
- `pytest -q tests` (không tụt so với baseline Phase 1).
- Test tối thiểu: progress chuyển trạng thái đúng/sai, ghi nguyên tử, file hỏng ⇒ `ProgressUnreadable`, `run_seq`; guard `次数` (count)/`¥`/tên lệch/`UNKNOWN` ⇒ mã D, chữ thoại có từ khóa không bị chặn, `gated_click` không gọi `ports.click` khi bị từ chối; đúng chuỗi Trung; từ chối file có khóa/tọa độ lạ; từ chối file quá cỡ; `classify` trả `UNKNOWN` khi mâu thuẫn thật; CARD/CONTACT_LIST không mâu thuẫn; classify trả overlay toast riêng; CHOICE bỏ qua chữ bảng hiệu; `decide_dialogue` dừng ở lựa chọn lạ/đáp án rỗng/nút duy nhất lạ; hồ sơ giả chạy hết.
- `python scripts/validate_plugin.py --repo . --strict`

## Success Criteria

- [ ] Hai hồ sơ JSON + schema/loader + hợp đồng + bảng lỗi + test xanh; không file Ben nào đổi.
- [ ] Mọi đáp án trong hồ sơ có nguồn hợp lệ; bước chưa xác nhận là `unknown` và runner phải dừng.
- [ ] Hồ sơ giả thứ ba chạy chỉ bằng dữ liệu JSON.
