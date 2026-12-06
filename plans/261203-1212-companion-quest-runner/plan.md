---
title: "Companion Quest Runner cho Knock Knock (Nangong Yu, Lucia)"
description: "Plugin tự chạy các thẻ companion `[待办]` (To-do): điều hướng tới NPC, hội thoại, nhận Trust, thoát đồng hành và xác nhận kết quả."
status: pending
priority: P1
effort: 53h
branch: knock-trust-ben
tags: [feature, gameplay, navigation]
blockedBy: []
blocks: []
created: 2026-12-03
---

# Companion Quest Runner cho Knock Knock

## Overview

Plugin `knock_knock_mac` hiện có luồng mời cũ bắt đầu từ `日程` (Schedule) nhưng chưa tự thực hiện các thẻ companion đã mời. Ngày 2026-12-03 đã thu live hai thẻ: `卢西娅` (Lucia) `特供食谱` (Special-supply recipe) và `南宫羽` (Nangong Yu) `大富翁南宫羽` (Tycoon Nangong Yu). Kế hoạch này thêm gói `quest/` để đọc thẻ `[待办]` (To-do), bấm `开始邀约同行` (Start inviting companion), đi tới NPC bằng minimap, hội thoại fail-closed, thoát đồng hành và đối chiếu `[已办]` (Done).

Nguồn dữ liệu:

- `plans/reports/prototype-261203-minimap-navigator.md`
- `plans/reports/observation-261203-nangong-yu-companion-flow.md`
- `plans/reports/observation-261203-lucia-trust-flow.md`
- ảnh/log đã che UID trong `.od-test/nav_proto/`
- audits r1–r4 trong `plans/reports/audit-261203-companion-quest-runner-design*.md`

## Quyết định thiết kế đã chốt

1. **Code mới trong `knock_knock_mac/quest/`**; `app.py` chỉ có node mỏng. Không đổi luồng Ben. `quest_runner_enabled` mặc định tắt.
2. **Ports**: logic thuần Python, mọi thao tác chạm game đi qua `QuestPorts`; test offline dùng giả lập.
3. **Camera drag tồn tại nhưng mặc định tắt** trong quest navigator (`nav_camera_face`); đường `drag_to` chưa kiểm live. Quyết định với chủ dự án: giữ tắt, chỉ bật nếu một run dừng gần đích mà không tương tác được. Joystick tương đối camera; `phi = wrap180(b - h)`; có fallback `h_est` theo điều kiện Phase 4.
4. **Phản hồi thay bản đồ**: đo shift minimap sau mỗi xung; `d >= 3 px` là đi được; bị chặn thì thử lại một lần rồi quét góc.
5. **Hội thoại fail-closed**: chỉ bấm đáp án trong hồ sơ và là `preferred`/đã quan sát. Không chọn nút đầu tùy ý.
6. **Không dùng code Bagel**: chỉ dùng ý tưởng/tham số trong docs; không chép mã/docstring GPL.
7. **Không bọc `EncounterRunner`**: viết `quest/dialogue_runner.py` riêng; giới hạn `max_clicks=80`, `max_steps=320`, `max_ack_reads=16`.
8. **Hồ sơ là JSON**: `quest/profiles/*.json` có schema/version và loader validator stdlib. `QuestProfile` chỉ là dataclass trong bộ nhớ.
9. **Quest core không đọc/chặn `剩余邀约` (Remaining invitations)** và không gọi `Transport`. Quyết định này chỉ áp dụng cho gói `quest/` và nhánh quest-only; luồng mời legacy vẫn giữ hành vi hiện có.
10. **Quest core mở Knock Knock từ world bình thường bất kỳ**; không cần `录像店` (Video store). Điều này là của quest core/quest-only. Nguồn: chủ dự án + quan sát live 2026-12-03 ở Lumina Square/Chenghui Ping.
11. **Một lượt liền (phương án A)**: khi `quest_runner_enabled` bật và đã ghép nối, luồng legacy chạy nguyên trạng từ `传送到录像店` (Teleport to Video store) → `清理过期邀约` (Clear expired invitations) → mời (vẫn `Transport`, vẫn đọc `剩余邀约` (Remaining invitations)); sau đó đi sang quest rồi xác nhận.
12. **Ghép nối làm sau**: Phase 8 chỉ tạo node/cờ/ports/seam và test chuỗi node trong điều kiện giả. Việc nối thật vào cạnh `结束` (End) của luồng legacy tách thành bước riêng sau khi chủ dự án sửa luồng mời và merge main.
13. **Thoát free-walk**: hội thoại đã kết thúc (`main_done=true`) + tracker `自由同行` (Free companion) ổn định 2 frame ⇒ có thể thoát. `trust_seen` chỉ là bằng chứng phụ; không phải điều kiện thoát.
14. **Nhiều nhiệm vụ một lượt**: tối đa `max_quests_per_run=3`, mỗi nhiệm vụ một vòng; thẻ không có hồ sơ hợp lệ ⇒ `skipped_no_profile`.
15. **Runlog ghi-trước**: `quest_runs/<run_id>.jsonl` flush+fsync trước input và chỉ chứa `flow=quest`; legacy dùng writer riêng best-effort ở `legacy_runs/`.
16. **Lucia `level_mismatch`**: v1 chấp nhận dừng ở chân cầu thang; người chơi tự lên rồi chạy lại.
17. **Quyết định mặc định đề xuất, chờ chủ dự án xác nhận**: `awaiting_done` theo `run_seq - set_seq ≤ 1` rồi dừng từ `≥ 2`; dry-run/perception không tính lượt; sau dừng C/D plugin kết thúc nhưng không đóng Knock Knock; Phase 9 quest-only live chạy trước phase-11.
18. **Không làm UI reset tiến trình** và không làm chế độ khám phá nhánh Trust trong v1.

## Cờ cấu hình

`quest_runner_enabled` là công tắc mới trong `config.py`, hiển thị trong `setting_flyout.py` bằng một `SwitchSettingCard`, mặc định tắt. v1 chỉ cờ này hiện trong UI. Trước khi phase-11 nối seam, `quest_runner_enabled=True` nghĩa là quest-only; sau phase-11 cờ này chuyển nghĩa thành một-lượt-đủ, cần test/ghi chú ngăn hiểu nhầm; nếu `quest_allow_imported` được bật trong file cấu hình thì UI hiển thị cảnh báo ngắn. Các cờ còn lại chỉ trong file cấu hình: `quest_character_ids` (danh sách nhân vật được phép), `quest_allow_imported` (cho phép hồ sơ nhập), `quest_dry_run` (không gửi input), `quest_perception_probe` (chỉ chụp/đo), `max_quests_per_run`.

## Tiêu chí xong của lượt chạy

Bình thường một lượt đầy đủ xong khi đã gửi thành công tối đa 3 lời mời trong ngày và các thẻ tương ứng thành `[已办]` (Done), tức đã dọn sạch nhiệm vụ Trust còn trong lịch. Thứ tự đầy đủ sau khi ghép nối:

1. luồng legacy dọn lời mời hết hạn;
2. luồng legacy gửi lời mời (tối đa 3/ngày, tạo thẻ `[待办]` (To-do));
3. quest runner làm các thẻ `[待办]` (To-do);
4. node `同行-确认` (Companion-confirm) mở danh bạ, chỉ đọc, đối chiếu `[已办]` (Done);
5. thẻ còn `[待办]` (To-do) không có hồ sơ ⇒ `skipped_no_profile` và báo tổng kết.

Quest-only là kiểu chạy khác: vào thẳng quest khi đã có thẻ `[待办]` (To-do), không phụ thuộc luồng legacy, không gọi `Transport`, không đọc bộ đếm. Trong giai đoạn chưa ghép nối seam, quest-only bắt đầu ở dòng đầu `transport_to_video_store`: sau kiểm xung đột, trả status `同行模式` (Companion mode), rồi `同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), theo Phase 8 bước 5, không qua `Transport`. Khi phase-11 nối seam, nhánh tạm này phải bị xóa trong cùng thay đổi.

## Điều kiện tiên quyết từ luồng mời có sẵn (nhánh main)

Chủ dự án đã dùng luồng mời của plugin nhánh main ngày 2026-12-03 để mời 3 lượt, nhưng luồng đó còn thiếu click xác nhận chọn nhân vật (`挑选代理人` (Pick agent) → `点击邀约` (Click invite)); chủ dự án sẽ sửa sau. Vì vậy Phase 8 chỉ chừa seam và không hoàn tất ghép nối thật cho tới khi luồng đó được sửa/merge.

## Luồng dọn lời mời hết hạn và ghi log legacy

Đã đọc mã: `_has_expired_invite` nhận dấu hết hạn qua chấm đỏ/badge tab; `_clear_one_expired` click từng dấu và chờ dấu biến mất; `_clear_expired_invites` dọn tuần tự; node `清理过期邀约` (Clear expired invitations) chạy sau `唤出 knock knock` (Open Knock Knock). Luồng này hiện gắn với chuỗi legacy có `Transport` và giả định tab Windows; việc tách/chỉnh thuộc về chủ dự án/merge main, không phải quest core.

Yêu cầu log cho luồng cũ: phase-11 sẽ ghi nhật ký từng bước quanh `挑选代理人` (Pick agent) → `点击邀约` (Click invite) → xác nhận, gồm màn nhận dạng, hàng/thẻ được chọn, click đã gửi, ack. Dùng cùng định dạng dòng `intent`/`result` nhưng writer riêng `legacy_runs/<run_id>.jsonl`, best-effort: lỗi I/O chỉ `log.warning`, không fsync, không đổi status/retry legacy. Resume quest không đọc writer này.

## Khóa pending và hết hạn

Nói đơn giản: khóa là một bản ghi trên đĩa cho từng nhiệm vụ (nhân vật + sự kiện). Nó giúp plugin không bắt đầu lại cùng một nhiệm vụ khi bị tắt giữa chừng hoặc khởi động lại. Khi bản ghi đã đóng, một thẻ cùng tiêu đề xuất hiện sau đó được coi là lượt mới.

Máy trạng thái khóa:

`INVITE_UNCONFIRMED → IN_PROGRESS → COMPLETED | PENDING_VERIFY → CLOSED_DONE | CLOSED_EXPIRED`

- `event_id` là hằng trong hồ sơ; hàng danh bạ → hồ sơ bằng `card_title` sau chuẩn hóa.
- Không khóa theo ngày, vì cùng một thẻ có thể xuất hiện lại ngày khác; trạng thái phải đi theo vòng đời của thẻ, không theo ngày.
- Khóa mở được gỡ khi thấy `[已办]` (Done) đúng tiêu đề. `closed_expired`/`CLOSED_EXPIRED` là `reserved` trong v1: chỉ có ở store/test đơn vị, chưa tự đóng vì chưa có fixture `已过期` (Expired); khi có fixture, chỉ được ghi nếu quest đọc được thẻ hết hạn kèm tên/tiêu đề trước khi dọn.
- Nếu luồng dọn legacy xóa hết hạn nhưng không biết thẻ nào, khóa vẫn mở; người chơi xử lý theo hướng dẫn `possible_prior_invite`.
- Nếu thẻ cùng tiêu đề lại `[待办]` (To-do) mà khóa cũ còn `INVITE_UNCONFIRMED`/`IN_PROGRESS` ⇒ dừng `possible_prior_invite`. Nếu khóa đã `COMPLETED`/`PENDING_VERIFY` nhưng chưa `CLOSED_*`: `run_seq - set_seq ≤ 1` ⇒ bỏ qua thẻ với `awaiting_done`; `run_seq - set_seq ≥ 2` ⇒ `possible_prior_invite` kèm hướng dẫn người chơi kiểm tra/xóa tay bản ghi khóa cũ sau khi xác nhận lượt trước đã kết thúc. Nếu đã `CLOSED_*` ⇒ đây là lượt mới, được làm.
- Xóa tay mục trong `quest_progress.json` chỉ là lối thoát cuối cùng; không UI v1.

## Phân loại lỗi và trạng thái dừng an toàn

`quest/errors.py` là nơi định nghĩa enum + bảng duy nhất. Nhóm A chỉ áp dụng cho xung joystick/lần đo, không bao giờ áp dụng cho click. `pulse_blocked` và `focus_plain` là tín hiệu nội bộ, không phải mã dừng.

| Nhóm | Hành vi | Mã | Phát ra ở (điều kiện) |
|---|---|---|---|
| A. THỬ LẠI MỘT LẦN | gửi/đo lại đúng một lần rồi leo thang | `pulse_not_moved`, `shift_ambiguous` | phase-04 bước 4 |
| A′. LEO THANG NỘI BỘ | quét góc/lùi/lấy nét trong giới hạn | `pulse_blocked`, `focus_plain` | phase-04 bước 5/6 |
| B. CHỜ RỒI ĐO LẠI | có hạn, không input; hết hạn ⇒ mã C tương ứng (riêng `wait_toast`: bỏ cờ overlay rồi phân loại lại) | `wait_loading` 90 s, `wait_toast` 10 s, `wait_tracker` 15 s, `wait_npc_scripted` 10 s × tối đa 3, `wait_heading` | phase-04 bước 3/7; phase-05 bước 7; phase-06 bước 8/9 |
| C. DỪNG VÀ CHỜ NGƯỜI | không input; ghi `RunResult` + checkpoint + ảnh | `unknown_choice`, `unknown_single_option`, `unverified_step`, `unexpected_screen`, `unsafe_screen`, `card_mismatch`, `intertitle_mismatch`, `level_mismatch`, `blocked`, `no_net_progress`, `lost_target`, `focus_exhausted`, `heading_unreadable`, `interact_no_effect`, `unacknowledged_click`, `other_companion_active`, `companion_unknown`, `dialogue_owner_unknown`, `possible_prior_invite`, `progress_unreadable`, `runlog_unwritable`, `list_scroll_unverified`, `input_failed`, `config_conflict`, `user_stop`, `dry_run`, `timeout_loading`, `timeout_tracker`, `timeout_nav`, `timeout_run`, `max_steps` | phase-02 bước 9 (`unverified_step`); phase-04; phase-05 bước 5/7/8; phase-06 bước 2/5/9 |
| D. CẤM CLICK | chặn ở cổng click trước mọi click | `consume_text`, `confirm_name_mismatch`, `exit_name_mismatch`, `forbidden_screen` | `quest/guard.py` + phase-05 bước 5, phase-06 bước 5 |
| Kết quả/cảnh báo | không phải lỗi dừng | `completed`, `pending_verify`, `already_completed`, `awaiting_done`, `closed_expired` (`reserved`), `skipped_no_profile`, `trust_not_observed`, `no_pending_card`, `max_quests_reached`, `profile_invalid`, `imported_profile`, `list_truncated` | phase-05/06/07/09 |

Bảng ánh xạ tối thiểu mã ↔ điều kiện:

| Mã | Phát ra ở (điều kiện) |
|---|---|
| `pulse_not_moved`, `shift_ambiguous` | phase-04 bước 4 |
| `focus_plain` | phase-04 bước 6 |
| `wait_npc_scripted` | phase-04 bước 7 |
| `wait_heading` | phase-04 bước 3 |
| `wait_loading`, `timeout_loading` | phase-05 bước 7; phase-06 bước 9 |
| `intertitle_mismatch` | phase-05 bước 7: sau loading là `INTERTITLE` không khớp hồ sơ |
| `other_companion_active` | phase-05 bước 8: HUD đồng hành thuộc nhân vật khác |
| `confirm_name_mismatch` | phase-05 bước 5 |
| `wait_tracker`, `timeout_tracker` | phase-06 bước 9: chờ tracker 15 s |
| `wait_toast` | phase-06 bước 8 |
| `max_steps` | phase-06 bước 2: vượt `max_steps=320`/`max_clicks=80` |
| `exit_name_mismatch` | phase-06 bước 5 |
| `unverified_step` | phase-02 bước 9: bước có nguồn `unknown` |
| `forbidden_screen`, `consume_text` | `quest/guard.py` |

Mỗi dừng C/D phải ghi `RunResult` + checkpoint + ảnh đã che UID, để game nguyên chỗ, không tự điều hướng/thoát thêm, và thông báo bước người chơi cần làm.

## Làm khi triển khai (không chặn thiết kế)

- N13 còn lại: bổ sung đầy đủ hướng dẫn người chơi cho từng mã lỗi trong tài liệu người dùng.
- N30: giữ tối đa 30 lượt `quest_runs/` gần nhất, xóa file cũ khi bắt đầu lượt mới.
- N32: nếu chưa có cách cuộn đã kiểm chứng thì chỉ đọc hàng đang thấy, ghi `list_truncated`; nếu thẻ đang cần nằm ngoài màn thì `list_scroll_unverified`.
- Fixture: 58 MB theo báo cáo Phase 1 (khoảng 48 MB ảnh toàn khung) — cân nhắc JPEG/thu nhỏ khi commit, kiểm OCR còn đọc được.
- R6-9: effort Phase 2 hiện 4h có thể thấp vì đã gồm guard/progress/runlog types; giữ 4h theo quyết định hiện tại, theo dõi khi triển khai.
- R5-8: log legacy khi làm ở phase-11 phải là một dòng `self._legacy_log(kind, **fields)` mỗi điểm, không đổi cấu trúc node, để giảm xung đột merge.

## Không làm (v1)

Không ghi/phát lại route theo tọa độ và không đọc tường từ biên minimap. Minimap vẫn được dùng cho route dots (`nav_route_dots`) và marker. Camera drag mặc định tắt (`nav_camera_face`), chỉ bật theo điều kiện ở quyết định 3. Không nhân vật `丽娜` (Rina)/`苍角` (Soukaku), không đổi luồng Ben ngoài log mỏng đã nêu, không làm observe-only học nhân vật mới, không làm khám phá nhánh Trust cao, không UI reset tiến trình, không commit/push/bump version.

## Lộ trình v2

Khám phá nhánh Trust cao: mỗi lần chạy chọn đáp án chưa thử cho bước chưa chắc, đọc mức toast `信赖度提升` (Trust increased) vs `信赖度大幅提升` (Trust greatly increased), ghi lịch sử và xuất JSON chia sẻ; tái dùng `trust/route_history.py`. Ràng buộc: mỗi thẻ chỉ chạy một lần và tối đa 3 lời mời/ngày.

## Ngân sách context

Coding agent không được vượt 400k token context. Ước tính dưới đây là ước tính của lead, chưa đo trên worker thật. Nguyên tắc:

1. Mỗi phase giao một worker mới; brief liệt kê rõ “file được đọc” và “file CẤM đọc”.
2. Cấm đọc báo cáo audit r1–r7, toàn bộ `app.py` (chỉ đọc khoảng dòng phase chỉ định), ảnh `.od-test/` trừ khi phase yêu cầu, các `tests/test_trust_*.py` lớn.
3. Chạy test bằng `pytest -q ... | tail`; không in toàn bộ log.
4. Khi đã dùng quá khoảng 300k token: dừng, dùng skill `ak-handoff` để viết handoff vào `plans/handoffs/`; handoff nêu đã làm gì, bước tiếp theo, lệnh kiểm tra để resume, file đã tạo/sửa, rủi ro; sau đó dừng để điều phối viên giao worker mới.
5. Cuối phase worker ghi `plans/reports/phase-NN-contract.md`: API công khai, file/hàm đã tạo, mã lý do đã phát/chưa phát, TODO.
6. Ngân sách của một phase = cận trên ước tính ở bảng. Quá cận trên nhưng dưới 300k: ghi cảnh báo trong contract và tiếp tục. Tới 300k: dừng, dùng `ak-handoff` viết handoff như trên và đề xuất tách. 400k là giới hạn cứng.

| Phase | Ước tính (nghìn token) | Rủi ro | Cách giảm |
|---|---:|---|---|
| 1 | 120–250 | nhiều ảnh | không xem từng ảnh; script đo điểm ảnh + ảnh ghép; tối đa ~40 ảnh lẻ |
| 2 | 110–150 | nhiều hợp đồng | chỉ đọc báo cáo Phase 1 và file trust cần tái dùng |
| 3 | 100–140 | fixture ảnh | đọc MANIFEST và test fixture, không duyệt ảnh thừa |
| 4 | 150–220 | cao | giữ một phase; tới 300k thì handoff, cân nhắc tách 4a/4b |
| 5 | 120–170 | app.py lớn | không đọc `app.py`; đọc `docs/gameplay/knock-knock.md` |
| 6 | 100–150 | runner/hội thoại | đã tách khỏi runlog/resume |
| 7 | 60–100 | runlog/resume dễ lỗi | phạm vi hẹp, chỉ đọc contract Phase 6 |
| 8 | 120–180 | app.py lớn | cấm đọc cả `app.py`; chỉ khoảng dòng + `tests/test_trust_baseline_equiv.py` |
| 9 | 100–200 | live log/ảnh | chỉ đọc contract và log tóm tắt |
| 10 | 40–70 | thấp | chỉ đọc contract Phase 2/8 |
| 11 | 80–120 | merge main | chỉ đọc diff merge và khoảng `app.py` liên quan |

Số đo làm cơ sở: `plan.md` ~19 KB; mỗi phase 5–11 KB; `app.py` 213 KB (~70–80k token); `trust/` lõi ~100 KB (~30k token); báo cáo prototype 64 KB; ảnh khoảng 1.5–3k token mỗi ảnh.

## Phases

| # | Phase | Status |
|---|-------|--------|
| 1 | [Baseline and evidence](./phase-01-baseline-and-evidence.md) | Đã làm offline; chưa kiểm live. Còn thiếu ảnh hộp mời Nangong Yu và ảnh toast Lucia. Ảnh đã che từ lần chạy live 2026-12-05 (Remiel) nằm trong tests/fixtures/quest. |
| 2 | [Quest profiles and contracts](./phase-02-quest-profiles-and-fixtures.md) | Đã làm offline. Hồ sơ Remiel (remiel_until_sea_blue) đã chạy thật qua plugin 2026-12-05; neo hội thoại của Remiel tạm bằng chữ đáp án (chưa có lời NPC thật). Hồ sơ Nangong Yu `nangong_tycoon` đã chạy thật qua plugin 2026-12-06 với các step `opening_depart`, `opening_plan`, `partner_answer`, `exchange_answer`, `often_answer`; Lucia chưa chạy thật qua plugin. |
| 3 | [Vision primitives](./phase-03-vision-primitives.md) | Đã làm offline; đã sửa trên ảnh live 2026-12-05: OCR tách mảnh dòng lựa chọn, bố cục 2 và 3 lựa chọn, dòng ellipsis trống, chữ phồn thể, dấu mục tiêu mờ, hướng camera lật 180°, nhận HUD, nhận bảng thoát. `player_facing` bằng template mũi tên minimap đã implement offline trong `bde97f0`; khi đứng yên không flicker trên capture 422 khung, nhưng khi đang di chuyển từng nhảy 20°↔350° nên chưa được tin làm tín hiệu điều khiển live. |
| 4 | [Navigator state machine](./phase-04-navigator-state-machine.md) | Chạy thật qua plugin cho một tuyến (cầu cảng, Remiel): tới NPC sau 64 xung (khoảng 581 s). nav_route_dots bật 4 lần cuối; nav_camera_face và nav_blocked_memory chưa bật live; bước quay mặt trước khi tương tác (bật sẵn) chạy 1 lần, ở xung 35. Với Nangong `ee4b6701`, `approach_2` dừng `focused` sau 2 xung (1 `face` moved, 1 `focus_a`). `d28d5a3` sửa lỗi ARROWS x2 bị veto bởi facing error marker; `bde97f0` thêm close alignment PLAIN-only nhưng dấu servo chưa kiểm live. |
| 5 | [Contact-card invitation](./phase-05-contact-card-invitation.md) | Chạy thật cho thẻ Type B Remiel: mở Knock Knock, chọn thẻ, bấm 开始邀约同行 và 确认, qua màn đen, tiếp tục từ màn đen. Type A chưa làm. Plugin không tự chọn tab MESSAGE. |
| 6 | [Quest runner core](./phase-06-quest-runner-core.md) | Chạy thật cho Remiel: đủ 7 lựa chọn, tự bấm tương tác một lần, vào 自由同行, thoát đồng hành, ghi pending_verify ([已办] đã đọc trực tiếp ở tab tin nhắn 2026-12-05). Với Nangong `ee4b6701`: interact một lần tại `(1577,803)`, hội thoại đầy đủ, vào 自由同行, exit HUD/panel/确认 đều bấm được; Trust toast đã thấy trong OCR log. Run kết thúc `unexpected_screen` chỉ vì khung đen sau xác nhận; `96f5ce1` đã sửa offline, chưa rerun live sau sửa. |
| 7 | [Runlog and resume](./phase-07-runlog-and-resume.md) | Tiếp tục được tình cờ nhiều lần (từ màn đen, từ lựa chọn, từ bảng thoát/finalize); chưa có bài kiểm ngắt có chủ đích. |
| 8 | [App integration](./phase-08-app-integration.md) | Chạy thật trong OD (nút Run) cho Remiel. Mỗi lần sửa mã phải khởi động lại OD (khoảng 13 lần ngày 2026-12-05). |
| 9 | [Live verification](./phase-09-live-verification.md) | Một thẻ Type B (Remiel) xong qua plugin; Nangong `nangong_tycoon` đã xong main quest qua plugin và được owner xác nhận `[已办]大富翁南宫羽` / `委托已完成` ở MESSAGE tab sau reset. Type A Trust-rank của Remiel (`[信赖]传奇的日常`) đã được owner chạy tay và capture một lần 2026-12-06, nhưng plugin chưa implement. Còn thiếu: finalize progress Nangong trong plugin, Lucia live, Trust-rank/smiley trong plugin, Type A trong plugin, ngắt có chủ đích, servo sign, nav_blocked_memory. |
| 10 | [Profile import/export (optional)](./phase-10-profile-import-export.md) | Deferred (optional) |
| 11 | [Legacy seam wiring](./phase-11-legacy-seam.md) | Blocked (needs legacy invite click fix merged on main; re-check if it is a misunderstanding of the type-B contact card) |
| 12 | [Nhiệm vụ Trust trong lịch](./phase-12-trust-schedule-task.md) | 12a/12b offline done (screens, helpers, `TrustTaskRunner`, tests); 12c schema/profiles done offline; 12d app wiring + dry-run and 12e live NOT done; live test target: Remiel `[信赖]过去的过去` |

Phase 2b (Nangong Yu feather-sun profile) done offline; see plans/reports/phase-02b-feather-sun-profile.md

Thứ tự lõi: 1 → 2 → (3 ‖ 5) → 4 (cần 3) → 6 (cần 3,4,5) → 7 (cần 6) → 8 (cần 7) → 9 (cần 8). Phase 10 là tuỳ chọn, cần 2 và 8. Phase 11 cần 8 nhưng bị chặn tới khi main sửa/merge luồng mời; phase này không chặn quest-only. Phase 9 phần quest-only phải chạy trước phase-11; sau phase-11 quest chỉ chạy qua một-lượt-đủ. Lõi v1 = 53h; Phase 10 thêm 4h tuỳ chọn; Phase 11 thêm 4h cho bước ghép nối. Phase 6 cũ 6h được tách thành Phase 6 = 4h (máy trạng thái/hội thoại/vòng nhiều nhiệm vụ) và Phase 7 = 2h (runlog/resume) vì phần đầu chiếm khối lượng chính còn runlog/resume hẹp nhưng cần test đóng ngang riêng. Handoff cũ trong `plans/handoffs/` nếu có thể dùng số phase trước r7; ở đó Phase 7/8/9/10 cũ tương ứng Phase 8/9/10/11 hiện tại.

**Ghi chú Phase 1:** Dev đã xong Phase 1 theo `plans/reports/verification-261203-2323-quest-phase1.md` (591 passed, fixture 58 MB). Điểm chưa xác nhận: Nangong Yu thiếu ảnh hộp mời/hai lựa chọn mở đầu; toast Lucia chỉ có OCR; mục 6 phase-01 còn mơ hồ. Không tự đổi trạng thái phase bằng tay.

## Bằng chứng live 2026-12-06

Xem chi tiết trong `plans/reports/observation-261206-nangong-plugin-live.md` và `plans/reports/observation-261206-remiel-trust-typeA-live.md`.


- `ee4b6701` là run Nangong đầu tiên đi qua approach/dialogue/free-walk/exit bằng plugin. Approach thứ hai dừng `focused` sau 2 xung; plugin bấm interact đúng một lần tại `(1577,803)`.
- Run vẫn kết thúc `unexpected_screen` vì sau `确认` game có một khung hoàn toàn đen trong lúc teleport/transition. `96f5ce1` xử lý khung đen này offline trong post-confirm wait loop; chưa có run live sau sửa.
- `c06cb436` chứng minh lỗi cũ: ARROWS ổn định hai lần và `can_click` đã đúng nhưng bị veto bởi facing error lấy từ marker (17.4° > 12°). `d28d5a3` làm ARROWS x2 + can_click thành ground truth và không gửi face/servo khi ARROWS đang hiện.
- `bde97f0` thêm `player_facing` và close alignment PLAIN-only. Servo sign chưa được kiểm live; visual facing chỉ đáng tin khi đứng yên, chưa đáng tin khi đang di chuyển.
- Trust toast live lần đầu thấy trong OCR log: `信赖度提升` lúc 10:10:37 trong dialogue và `信赖度大幅提升` lúc 10:11:16 khi vào `自由同行`; `trust_seen=True` được checkpoint ở free_walk.
- Owner screenshot sau reset ngày 2026-12-06 xác nhận MESSAGE tab có `[已办]大富翁南宫羽` và `委托已完成`. CONTACTS tab có `剩余邀约 3/3`, tức lượt mời reset theo ngày. Plugin progress của Nangong vẫn chưa finalize; theo code reading lần chạy sau ở plain world sẽ `_finalize` thành `COMPLETED` rồi tiếp tục vòng nhiều nhiệm vụ, không mời lại Nangong.

## Bằng chứng live 2026-12-05

- Minimap là north-up. Camera heading đọc từ cone vàng bị hai trạng thái lệch khoảng 180° trên nền nâu/vàng; sửa bằng kênh strict-hue trong `562991d`. Với xung có di chuyển, heading thật dùng để đối chiếu là `wrap360(theta_deg - phi_deg)`.
- `find_marker` từng chọn một vòng mờ làm mồi nhử; sửa `00a7bb1`. Chữ biển hiệu cầu cảng từng bị tính là dialogue trong HUD; sửa `38a2cb7`. HUD layout từng ra UNKNOWN do chữ biển hiệu/mảng nâu trong minimap; sửa `00a7bb1` và `1c4f06a`.
- Hàng đáp án live có cả bố cục hai và ba hàng (`y≈466/564/662`), OCR tách mảnh trong từng hàng, có hàng không đọc được `…`, và có biến thể chữ phồn thể.
- Bảng thoát chỉ được nhận là `EXIT_PANEL` khi có bằng chứng cấu trúc (`ACCOMPANYLOG` / `代理人是否跟随`); nút `退出同行` phải nằm trong `EXIT_BUTTON_ZONE` và ổn định qua hai lần nhìn. Sau khi bấm xác nhận, panel vẫn có thể linger một thời gian ngắn; sửa `171c6ae`.
- Remiel là NPC có kịch bản: khi người chơi tới gần, NPC đi tới chỗ mới; khoảng cách quan sát live tăng 7.6→21.7 m. Ở một số encounter, dialogue tự mở khi đủ gần.
- Pulse labelling và outcome logging đã có trong `7a7eb1a`, `dd00bfb`.
- Lúc ~16:45 ngày 2026-12-05, tab MESSAGE của Knock Knock OCR trực tiếp có `蕾米埃尔` / `[已办]直到海水变蓝`, `南宫羽` / `[已办]羽毛和太阳一起`, `卢西娅` / `[已办]特供食谱`. Tab CONTACTS hiện `忙碌`/`在线`; đó là hai tab khác nhau, không phải chữ `[已办]` tự đổi.
- Type A schedule-trust và Phase 11 vẫn chưa làm.

## Extension trace

Ranh giới chung là `QuestProfile` + `QuestPorts`. Một nhân vật thứ ba chỉ cần thêm JSON hồ sơ và fixture; ports/navigator/runner/toast/exit giữ nguyên. Test hồ sơ giả thứ ba chứng minh không cần sửa logic.

## Tuyên bố đã chứng minh / suy đoán

- Knock Knock mở được từ world bình thường bất kỳ cho quest-only: chủ dự án + quan sát live 2026-12-03.
- Luồng mời legacy chạy được trên PlayCover nhưng thiếu click xác nhận chọn nhân vật: chủ dự án, 2026-12-03.
- `自由同行` (Free companion) chỉ hiện sau khi nhiệm vụ chính xong: quan sát 3/3 ca đã ghi nhận, thêm ca Remiel 2026-12-05.
- Ảnh hưởng của đáp án tới mức Trust: chưa biết.

## Success Criteria

- [ ] Toàn bộ test mới và cũ xanh; `python scripts/validate_plugin.py --repo . --strict` đạt.
- [ ] Replay 44 xung thật trong 6 CSV có số đo chạy được và ghi rõ khác biệt.
- [ ] Replay offline Lucia và Nangong Yu tới `信赖度提升` (Trust increased)/`信赖度大幅提升` (Trust greatly increased) và thoát đồng hành.
- [ ] Replay hai nhiệm vụ liên tiếp và ca không còn `[待办]` (To-do) ⇒ kết thúc.
- [ ] Test ngắt giữa `intent`/`result` ở mọi bước cho `resume_decision` đúng.
- [ ] Test trạng thái khóa `pending_verify → CLOSED_DONE`, `CLOSED_EXPIRED`, `awaiting_done`, `no_pending_card`, `max_quests_reached`.
- [ ] Không có đường input nào ở nhóm C/D.
- [x] Live quest-only hoàn thành ít nhất một thẻ hoặc báo rõ blocker. Đã xong một thẻ Type B Remiel qua plugin (2026-12-05).
- [ ] Sau khi ghép nối xong, live một lượt đầy đủ theo tiêu chí dọn → mời → quest → xác nhận; trước khi ghép nối thì tiêu chí này báo rõ là chưa kiểm chứng.
- [ ] Mọi chữ Trung trong tài liệu và báo cáo có chú thích tiếng Anh trong ngoặc.

## Điều kiện chạy thật

Chạy plugin thật phải dùng computer-use (`orca computer`) điều khiển GUI OD ở trang OneDragon, nút Run cạnh app, vì MCP `zzz_od` không nạp plugin bên thứ ba. `zzz_od` MCP dùng để chụp ảnh, OCR, đối chiếu khung hình mốc và quan sát độc lập; `click_game`/`touch_drag` chỉ dùng khi MCP có quyền virtual input sau khi khởi động lại theo `AGENTS.local.md`. Mỗi thao tác game cần chủ dự án đồng ý; dừng khi ngoài danh sách cho phép; lưu ảnh/log đã che UID theo quy ước trong TODO live.

## TODO cho lượt chạy thật sau

Xem checklist `TODO-next-live-session.md`; file này liệt kê fixture/kiểm chứng còn thiếu cho Nangong Yu, `已过期` (Expired), bộ đếm, cuộn danh bạ, `already_completed`, resume đóng ngang và phase-11.

## Open questions

- Danh sách Knock Knock có dài hơn một màn không: chưa biết; cuộn chưa kiểm chứng trên macOS.
- Mặc định chờ xác nhận r7: `awaiting_done` theo `run_seq - set_seq ≤ 1`, dừng từ `≥ 2`.
- Mặc định chờ xác nhận r7: dry-run/perception không tính lượt.
- Mặc định chờ xác nhận r7: sau dừng C/D không đóng Knock Knock.
- Mặc định chờ xác nhận r7: Phase 9 quest-only chạy trước phase-11.

Toast Trust chỉ là bằng chứng ghi log, không còn là câu hỏi hay điều kiện thoát.

## Audit log

- r1 `GO_WITH_CHANGES`, đã áp dụng F1–F27 ngày 2026-12-03.
- r2 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-03.
- r3 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-03.
- r4 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-03.
- r5 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-03.
- r6 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-03.
- r7 `GO_WITH_CHANGES`, đã áp dụng ngày 2026-12-04.
