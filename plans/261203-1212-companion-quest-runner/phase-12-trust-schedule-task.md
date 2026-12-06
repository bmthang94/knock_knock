---
title: "Phase 12: Nhiệm vụ Trust trong lịch (Trust-rank schedule task)"
status: todo
priority: P2
effort: 14h
dependencies: [6, 8]
---

# Phase 12: Nhiệm vụ Trust trong lịch

## Goal

Sau khi nhiệm vụ mời (Type B) hoàn thành và vòng Trust của nhân vật đầy, plugin tự làm nhiệm vụ `[信赖]…` (Trust-rank task) xuất hiện trong lịch Inter-Knot (绳网 → tab `日程`): mở lịch, chọn đúng nhiệm vụ, `前往`, đi tới NPC, tương tác, bỏ qua/đi hết hội thoại, nhận thưởng `信赖奖励`, rồi kiểm chứng. Nhiệm vụ này **không tăng điểm Trust**; nó nâng bậc Trust (mặt cười). Không phải Type A (không có `加入日程`, chọn buổi, `查看日程`): nhiệm vụ tự xuất hiện trong lịch và tự được theo dõi (chủ dự án xác nhận 2026-12-06).

## Bằng chứng (đã quan sát, không suy đoán)

Nguồn: `plans/reports/observation-261206-remiel-trust-typeA-live.md`; hai lần ghi tay local `typeA_remiel_trust` (189 khung) và `typeA_nav_paths` (246 khung mới, chỉ đọc); fixture `tests/fixtures/quest/frames/T01..T06`.

| Bước | Màn hình | Bằng chứng | Vị trí bấm (1920×1080) |
|---|---|---|---|
| Mở lịch, đường 1 | Thế giới thường → menu tạm dừng → `绳网` | khung 12–22 | `≡` ≈ (130,71) (khớp `docs/game/screens/大世界.md` vùng 96,34–164,108); `绳网` (quả cầu, chữ INTER-KNOT) ≈ (1014,944) |
| Mở lịch, đường 2 | Thế giới thường → lịch | khung 68–72 (chỉ nút quả cầu sáng ở khung 69) | quả cầu HUD phải ≈ (1700,705) |
| Chọn nhiệm vụ | Lịch tab `日程`, mục hồng `[信赖]传奇的日常` / `[信赖]过去的过去`, pane trái có mô tả + nút `前往` và `停止追踪` | T01 | chưa đo; mục đang được theo dõi |
| Bản đồ | Bản đồ khu vực, pane phải tên nhiệm vụ, nút `前往` | T02 | chưa đo |
| Tải | `NOW LOADING` | khung 596–601 | không bấm |
| Tới NPC | Thế giới thường, HUD `和蕾米埃尔对话`, tên NPC + sao tím | khung 606–626 | joystick (navigator hiện có) |
| Hội thoại | Cảnh hội thoại, nút `菜单` góc trên phải | khung 636–643 | `菜单` ≈ (1706,125) |
| Bỏ qua | Hộp `是否跳过「<tên nhiệm vụ>」的剧情?`, `取消` / `确认` | T03; khung 644–648 | `确认` ≈ (1050,675) (biểu tượng xanh 992–1026 × 656–695, chữ nằm bên phải) |
| Trust banner | Banner xanh `信赖度等阶提升 / Good job!` | khung 656 | không bấm |
| Mở thưởng | Danh bạ → chọn nhân vật → biểu tượng tròn góc trên phải bảng (`信赖奖励`) | khung 144–160 | ≈ (1727,249), ước lượng, chưa kiểm ảnh phóng to |
| Nhận | Bảng `信赖奖励`, hàng `提升信赖至「友好」可领取`, nút `[领取]` | T04 | chưa đo |
| Xác nhận | Hộp `获得` + `确认` | T05 | chưa đo |
| Mở khóa | Màn `密友同行` (ngoài phạm vi) | T06 | không bấm |

Chủ dự án xác nhận: bỏ qua hội thoại không ảnh hưởng điểm Trust; chọn đáp án khi nói chuyện với NPC mới ảnh hưởng điểm. Nhiệm vụ Trust xuất hiện trong lịch Inter-Knot, không trong UI Knock Knock.

Quan sát thêm 2026-12-06: sau nhiệm vụ `[信赖]传奇的日常` của Remiel, lịch có nhiệm vụ Trust tiếp theo `[信赖]过去的过去` (`蕾米埃尔准时来到了录像店。和她一起观看录像带吧。`), HUD `和蕾米埃尔一起观看录像带`, nằm ở `录像店`. Đây là ca chạy thử live đầu tiên.

## Chưa biết (phải xử lý như giả thuyết, không hard-code)

1. Tab `日程` là mặc định hay chỉ vì lần trước đã mở tab đó.
2. Lịch có thể có nhiều mục `[信赖]` cùng lúc; cách chọn khi nhiều hơn một.
3. Nhiệm vụ có giới hạn giờ/ngày không; cách nó biến mất khi qua ngày.
4. Hộp bỏ qua có hiện ở mọi cảnh hay không; ở cảnh có lựa chọn bắt buộc thì nút bỏ qua cư xử thế nào.
5. Nhiệm vụ Trust của nhân vật khác (Nangong, Lucia) có cùng bố cục hay cần bước đi/tương tác khác.
6. Vị trí các nút chưa đo (`前往` pane trái, `前往` bản đồ, `[领取]`, `确认` ở hộp `获得`, biểu tượng `信赖奖励`) và độ lệch giữa ảnh ghi (1920×1080) với tọa độ click của plugin.
7. Đường 2 (quả cầu HUD) chỉ là suy luận từ ảnh; cần chủ dự án xác nhận đã bấm đúng nút đó.

## Thiết kế

Giữ nguyên nguyên tắc cũ: fail-closed, mọi chạm game qua `QuestPorts`, mọi click qua `gated_click`, một click một lần, không đoán khi màn lạ.

- **Module mới `quest/trust_task.py`** (`TrustTaskRunner`), tách khỏi `QuestRunner`, dùng chung `QuestPorts`, `guard`, `runlog`, `Navigator`, `dialogue_runner`. Không sửa luồng Type B hiện có. Cờ mới `trust_task_enabled` mặc định tắt (file cấu hình; UI chưa hiện) và có `quest_dry_run` như cũ.
- **Điểm vào**: chạy sau khi `QuestRunner` chốt một nhiệm vụ mời `COMPLETED`, hoặc độc lập khi vào ở thế giới thường và `trust_task_enabled` bật. Không tự mời, không đọc `剩余邀约`, không gọi `Transport`.
- **Màn hình mới** (mở rộng `QuestScreen`, chỉ khi cờ bật; không đổi phân loại hiện có): `PAUSE_MENU`, `SCHEDULE_LIST`, `MAP_GOTO`, `STORY_MENU_SKIP` (hộp `是否跳过`), `TRUST_REWARDS`, `REWARD_POPUP`. Dùng thêm màn đã có: thế giới thường, `LOADING`, `DIALOGUE`, `CHOICE`, `INTERTITLE`.
- **Nhận diện bằng cấu trúc**, không bằng một dòng OCR: ví dụ `SCHEDULE_LIST` cần tab `日程` đang sáng + nút `停止追踪`/`前往` + ít nhất một mục `[信赖]`; `STORY_MENU_SKIP` cần chữ `是否跳过` + `取消` + `确认` và tên nhiệm vụ trong hộp; không dựa riêng một màu hay một chữ.
- **Luồng**:
  1. `ENTER_SCHEDULE`: từ thế giới thường bấm quả cầu HUD (đường 2); nếu sau chờ có hạn không ra lịch thì thử đường 1 (`≡` → `绳网`); không ra thì dừng `UNEXPECTED_SCREEN`.
  2. `FIND_TASK`: OCR danh sách; tìm đúng một mục `[信赖]` khớp `trust_task` của hồ sơ nhân vật (xem dưới). Không có thì kết thúc "không có việc" (không phải lỗi). Nhiều hơn một mục khớp hoặc không khớp tên → dừng, không đoán. Nếu mục đã chọn là mục khớp thì không bấm lại.
  3. `GOTO`: `前往` (pane trái) → bản đồ → `前往` → chờ `LOADING` → thế giới thường (dùng `WAIT_LOADING` đã có, kể cả khung đen hoàn toàn).
  4. `ARRIVE`: dùng `Navigator` + `focus` hiện có tới NPC trong hồ sơ; các nhiệm vụ khác nhau có bước đi khác nhau (ví dụ `[信赖]过去的过去` có thể tương tác ngay tại chỗ), nên bước này theo từng hồ sơ `trust_task.stages`.
  5. `DIALOGUE`: dùng `dialogue_runner`; khi gặp `STORY_MENU_SKIP` hợp lệ thì bỏ qua, ngược lại đi từng câu theo hồ sơ. Khi hộp bỏ qua chưa hiện mà đang `DIALOGUE`: bấm `菜单` ≈ (1706,125) tối đa một lần để mở hộp; chỉ bấm `确认` khi hộp đã xác nhận đúng tên nhiệm vụ; không bấm `取消`. Gặp `CHOICE` thì dùng logic đáp án hiện có (fail-closed).
  6. `REWARDS`: sau banner `信赖度等阶提升` hoặc thế giới thường: mở Knock Knock → danh bạ → thẻ nhân vật → biểu tượng `信赖奖励` → nếu có hàng `[领取]` cho bậc mới thì bấm một lần → hộp `获得` → `确认`. Không bấm `[领取]` ở hàng chưa hoàn thành.
  7. `VERIFY`: nhiệm vụ không còn hoặc đã hoàn thành trong lịch, và/hoặc hàng thưởng chuyển `已领取`; chỉ ghi `COMPLETED` khi có ít nhất một bằng chứng trực tiếp, nếu không `PENDING_VERIFY`.
- **Hồ sơ**: mỗi `quest/profiles/*.json` thêm khóa tùy chọn `trust_task` `{title_texts, objective_name_texts, stages}`. Validator phải cho phép khóa tùy chọn mà không làm yếu kiểm tra hiện có. Hồ sơ đầu tiên: Remiel `[信赖]传奇的日常` (đã quan sát) và `[信赖]过去的过去`.
- **Tiến độ/resume**: khóa mới `trust_task|<character_id>|<tên nhiệm vụ>` trong `quest_progress.json` (trạng thái tách khỏi Type B), có `run_seq`/`stage`. Resume theo màn hiện tại; không bấm lại `[领取]` nếu đã có `获得`/`已领取`.
- **Log**: dùng `runlog`, thêm `kind` cho các bước mới; ghi toạ độ click và màn hình trước/sau để hiệu chỉnh vị trí bấm.

## Rủi ro và cách giảm

- Vị trí bấm chưa đo: hiệu chỉnh từ fixture trước, chạy `quest_dry_run` trên từng màn, rồi mới chạy thật với chủ dự án đứng cạnh.
- Bấm `确认` sai hộp: bắt buộc hộp xác nhận đúng chữ `是否跳过` và đúng tên nhiệm vụ.
- Lịch thay đổi giữa các phiên bản game: nhận diện cấu trúc, không bấm khi thiếu một yếu tố bắt buộc.
- Nhận thưởng nhầm hàng: chỉ bấm `[领取]` ở hàng khớp bậc vừa nâng và đang `可领取`.

## Context: đọc / không đọc
Đọc: `observation-261206-remiel-trust-typeA-live.md`; fixture T01–T06; `quest/screens.py`, `quest/guard.py`, `quest/runner.py` (`_look`, `_click`, `_entry`), `quest/dialogue_runner.py`, `quest/progress.py`, `quest/profile_schema.py`.
Không đọc: `navigator.py` toàn bộ, `app.py`, audit.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/trust_task.py`, `tests/test_quest_trust_task.py`, `tests/test_quest_trust_screens.py`, thêm fixture mới đã che UID trong `tests/fixtures/quest/frames/` (menu tạm dừng, lịch đường 2, biểu tượng `信赖奖励`, các nút chưa đo).
- Modify: `knock_knock_mac/quest/screens.py` (màn hình mới, sau cờ), `knock_knock_mac/quest/profile_schema.py` (+ loader), `knock_knock_mac/quest/progress.py` (khóa mới), `knock_knock_mac/quest/runlog.py` (kind mới), `knock_knock_mac/config.py` (cờ `trust_task_enabled`), `quest/profiles/remiel_until_sea_blue.json` hoặc hồ sơ trust riêng.

## Tasks & Steps

1. **12a – Fixture và phân loại ngoại tuyến**: đo vị trí các nút còn thiếu từ khung ghi; thêm fixture; viết bộ phân loại 6 màn hình mới; test từng màn bằng fixture thật + test chống nhận nhầm (màn Knock Knock, hội thoại thường, màn bản đồ khác không bị nhận là các màn mới).
2. **12b – Runner với port giả**: `TrustTaskRunner` theo luồng trên; test: lịch không có `[信赖]` → không bấm gì; nhiều mục → dừng; `前往` rồi `LOADING` rồi thế giới; hộp bỏ qua đúng/sai tên; bấm `菜单` tối đa một lần; không bấm `[领取]` hàng chưa xong; resume sau khi dừng giữa chừng không bấm lại.
3. **12c – Hồ sơ và tiến độ**: schema `trust_task`, khóa tiến độ mới, hồ sơ Remiel; test validator với khóa lạ.
4. **12d – Cờ và dry-run**: `trust_task_enabled` (tắt mặc định), `quest_dry_run`; chạy khô trên từng màn live (chủ dự án đưa game tới màn; ghi bằng `~/.orca/bots/ceo/tools/rec.sh`).
5. **12e – Live**: chạy `[信赖]过去的过去` của Remiel với chủ dự án có mặt; ghi ảnh/log; hiệu chỉnh vị trí bấm theo log; sau đó thử Nangong/Lucia khi vòng Trust của họ đầy.
6. Cập nhật `plan.md`, `TODO-next-live-session.md`, báo cáo verification chỉ bằng bằng chứng đo được.

## Verification

- Test offline: `pytest -q tests/test_quest_trust_screens.py tests/test_quest_trust_task.py`, sau đó toàn bộ `pytest -q tests`; `python3 scripts/validate_plugin.py --repo . --strict`; `git diff --check`.
- Live: `trust_task_enabled=True`, `quest_dry_run=False`, chủ dự án đứng cạnh, chạy qua GUI OD (sudo trong vài phút trước khi bấm `Start`). Ghi `run_id`, JSONL, ảnh dừng, và `[领取]`/`获得` trước-sau.

## Success Criteria

- [ ] Sáu màn hình mới nhận diện đúng trên fixture thật và không nhận nhầm các màn hình hiện có.
- [ ] Bộ chạy offline không bấm khi màn lạ, không bấm hai lần, không nhận thưởng nhầm.
- [ ] Remiel `[信赖]过去的过去` chạy trọn qua plugin trên game thật, có bằng chứng `获得` và trạng thái nhiệm vụ.
- [ ] Phân biệt rõ trong tài liệu: đã kiểm live / chỉ ngoại tuyến / chưa biết.


## 2026-12-06 video observation (Remiel 过去的过去) — facts

- VERIFIED: 跳过剧情 is press-and-HOLD on the top-right pill; while held it reads 跳过 (yellow-green, centre ~(1746,77)); at rest it reads 菜单. STORY_MENU_BUTTON single tap is UNVERIFIED.
- VERIFIED: after the skip a notice popup 蕾米埃尔已经可以为录像店进行宣传了 appears with a single 确认 (candidate centre (982,665) ±15, unverified). Runner currently treats it as unexpected → must be handled before rewards.
- VERIFIED: run 599edc8c stopped no_net_progress/marker_distance_not_dropping — marker_distance_px 18.7-49.2 px / marker_distance_m 3.5-9.3 m — target 3.5-9.3 m away in the next room; correct path is out the dark room's LEFT door into the green room. See plans/reports/observation-261206-remiel-trust-past-of-past-video.md.
