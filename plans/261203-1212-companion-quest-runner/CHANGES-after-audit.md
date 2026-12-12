# Thay đổi sau audit 2026-12-03

Nguồn: `plans/reports/audit-261203-companion-quest-runner-design.md`, phán quyết `GO_WITH_CHANGES`. Đã áp dụng F1–F27 ngày 2026-12-03 (chờ review lại).

| F | Nơi đã sửa |
|---|---|
| F1 | `plan.md` Quyết định 7; `phase-06` Context + bước 3/9 + Verification |
| F2 | `plan.md` Quyết định 8; `phase-05` bước 5; `phase-06` bước 7 + ca âm |
| F3 | `plan.md` Quyết định 11; `phase-06` bước 5/8 + ca âm |
| F4 | `phase-04` Context đầu |
| F5 | `phase-02` bước 3; `phase-05` bước 6 |
| F6 | `phase-04` bước 7; `phase-06` bước 14 |
| F7 | `phase-04` bước 4 |
| F8 | `phase-04` Context gạch đầu dòng heading |
| F9 | `plan.md` Quyết định 9; `phase-05` Context + bước 5; `phase-08` bước 1 |
| F10 | `phase-04` bước 11/12 + Verification; `plan.md` Success Criteria |
| F11 | `phase-02` bước 6; `phase-06` Context + bước 8 |
| F12 | `phase-02` bước 6 + Verification |
| F13 | `phase-06` bước 1 |
| F14 | `phase-01` Context/Tasks 4; `phase-02` bước 4 |
| F15 | `phase-06` Files + bước 10 |
| F16 | `phase-06` bước 2 |
| F17 | `phase-05` bước 7 |
| F18 | `phase-04` bước 6 |
| F19 | `phase-03` Verification; `phase-04` bước 4 |
| F20 | `phase-06` bước 11 |
| F21 | `phase-01` Verification |
| F22 | `phase-06` bước 8/9 |
| F23 | `phase-08` bước 0 + Verification/Success Criteria |
| F24 | `plan.md` Quyết định 6; `phase-03` Context |
| F25 | `phase-03` Verification |
| F26 | `phase-02` Context |
| F27 | `phase-02` bước 5; `phase-03` bước 1 |

Các quyết định Q1–Q7 đã đưa vào `plan.md` mục Quyết định thiết kế và/hoặc `phase-08`; mục Open questions chỉ giữ điều còn chưa biết.

Bổ sung cấu trúc mới: `plan.md` có mục “Phân loại lỗi và trạng thái dừng an toàn”; `phase-02`, `phase-04`, `phase-05`, `phase-06` tham chiếu/dùng bảng này qua `quest/errors.py`.

## Bổ sung sau review r2 (2026-12-03)

Nguồn: `plans/reports/audit-261203-companion-quest-runner-design-r2.md`, phán quyết `GO_WITH_CHANGES`. Đã áp dụng r2 ngày 2026-12-03 (chờ review r3). Một số nội dung r2 bị quyết định mới của chủ dự án thay thế (đặc biệt quy tắc `trust_seen`/`自由同行` (Free companion), JSON profiles, nhiều nhiệm vụ, runlog ghi-trước, Knock Knock mở mọi nơi).

| Mã | Nơi đã sửa/ghi |
|---|---|
| F2 phần còn lại | `phase-02` bước 1/4 (`event_id`, `QuestProgressStore` chuyển lên Phase 2); `phase-05` bước 5; `phase-06` bước 6 |
| F3 phần còn lại | `plan.md` Quyết định 11; `phase-05` bước 7; `phase-06` bước 4/8 (theo quyết định mới: `trust_seen` không còn là điều kiện thoát) |
| F6 phần còn lại | `phase-03` bước 4 (`focus.offscreen_indicator`); `phase-04` bước 7 và kịch bản NPC sau lưng camera |
| F8 phần còn lại | `phase-04` bước 3 |
| F10 phần còn lại | `phase-01` bước 3; `phase-04` Context/bước 11 |
| F17 phần còn lại | `phase-05` bước 7 |
| F19 phần còn lại | `phase-03` bước 3/Verification; `phase-04` bước 4 |
| F23 phần còn lại | `phase-08` bước 3/4; `phase-09` bước 1/3 |
| N1 | `phase-02` bước 1/4; `phase-05` bước 5; `phase-06` bước 6 |
| N2 | `phase-02` bước 6 (`QuestObservation`, `observer.py`, template có sẵn) |
| N3 | `phase-05` bước 7 (`companion_unknown`, không thoát khi chưa biết danh tính) |
| N4 | `phase-03` bước 4; `phase-04` bước 7/11 |
| N5 | `plan.md` bảng lỗi c2; `phase-02` bước 10; `phase-08` bước 2 |
| N6 | `phase-01` bước 3/4; `phase-03` Verification; `phase-04` Context; `phase-05` Verification |
| N7 | `phase-04` bước 4 |
| N8 | `phase-03` bước 3/Verification; `phase-04` bước 4 |
| N9 | `phase-04` bước 3/7 |
| N10 | `phase-02` bước 8 (CARD là màn con của danh bạ) |
| N11 | `plan.md` mục “Làm khi triển khai”; `phase-05` Context/Files |
| N12 | `phase-08` bước 3/4; `phase-09` bước 1/3 |
| N13 | `plan.md` bảng lỗi + mục “Làm khi triển khai”; `phase-05` bước 1 |
| N14 | `phase-06` bước 8 |
| N15 | `plan.md` mục “Làm khi triển khai”; `phase-06` bước 9 |
| N16 | `plan.md` mục “Làm khi triển khai”; `phase-08` bước 6 |
| N17 | `plan.md` mục “Làm khi triển khai”; `phase-02` bước 10; `phase-06` Verification |
| N18 | `plan.md` Extension trace + mục “Làm khi triển khai”; `phase-01` bước 2; `phase-05` bước 6; `phase-06` bước 2/11; `phase-08` bước 5/7 |
| N19 | Tách Phase 6/7: `phase-06-quest-runner-core.md` (runner thuần, 6h) + `phase-08-app-integration.md` (nối app, 4h); Live chuyển thành Phase 9 |
| Q1 mới | `plan.md` Quyết định 9/Open questions; `phase-09` bước 5 |
| JSON profiles | `plan.md` Quyết định 17; `phase-02` bước 1–3/11 + Verification |
| Thoát free-walk mới | `plan.md` Quyết định 11/bảng lỗi; `phase-06` bước 4/5/8 |
| Nhiều nhiệm vụ | `plan.md` Quyết định 18/Success Criteria; `phase-06` bước 7/12 |
| Runlog ghi-trước | `plan.md` Quyết định 19/Success Criteria; `phase-06` bước 10; `phase-09` bước 6 |
| Knock Knock mở mọi nơi | `plan.md` Quyết định 16/Tuyên bố; `phase-05` Goal/Context/bước 2; `phase-08` Context/bước 6; `phase-09` Context/bước 2 |

## Bổ sung sau review r3 (2026-12-03)

| Mã | Nơi đã sửa/ghi |
|---|---|
| N20 | `phase-06` bước 13: bảng `resume_decision` theo loại intent (1)–(6) |
| N21 | `phase-06` bước 14; `plan.md` bảng lỗi (`runlog_unwritable`) |
| N22 | `phase-06` bước 15; `plan.md` bảng kết quả (`no_pending_card`, `max_quests_reached`) |
| N23 | `phase-02` bước 3; phase tuỳ chọn `phase-10-profile-import-export.md`; `plan.md` mục làm khi triển khai |
| N24 | `phase-08` bước dry-run; `phase-09` bước 3 |
| N25 | `plan.md` bảng lỗi; `phase-04` status `NavResult`, `pulse_blocked`, `focus_exhausted` |
| N26 | `phase-06` bước 16; `plan.md` tiêu chí xong (`pending_verify` → `completed` khi `[已办]` (Done)) |
| N27 | `phase-02` `QuestSource` |
| N28 | `phase-08` chữ ký `deny_click(frame, expect)` |
| N13 còn lại, N29–N32 | `plan.md` mục “Làm khi triển khai”; N31 cũng ghi ở `phase-08` |
| r3(e)1 | `pending_verify`, chỉ `completed` khi thấy `[已办]` đúng tiêu đề |
| r3(e)2 | `quest_allow_imported=False` trong `phase-08`/Phase 10 |
| r3(e)3 | tách import/export sang `phase-10-profile-import-export.md`, 4h tuỳ chọn |
| Tiêu chí xong/khóa hết hạn | `plan.md` mục “Tiêu chí xong của lượt chạy” và “Khóa pending và hết hạn” |
| Luồng dọn hết hạn | `plan.md` mục “Luồng dọn lời mời hết hạn”; `phase-05` mục cùng tên |
| Cuộn danh sách | `plan.md` Open questions; `phase-05` Context; mã `list_scroll_unverified` |

## Bổ sung sau review r4 (2026-12-03)

| Mã | Nơi đã sửa/ghi |
|---|---|
| C1 | `plan.md` Quyết định 11/12 + Tiêu chí xong; `phase-08` Context/bước 5/6/7; `phase-05` Context; `phase-09` Goal/Context/bước 5 |
| C2 | `phase-02` API `QuestProgressStore`; `phase-06` bước 6/11 + Verification |
| C3 | `plan.md` mục Khóa; `phase-06` bước 6/7 |
| C4 | `plan.md` bảng lỗi (`awaiting_done`); `phase-06` bước 7 |
| C5 | `plan.md` bảng lỗi (`closed_expired`, `awaiting_done`, `list_truncated`); `phase-05` bước 1; `phase-04` status/cú pháp |
| C6 | `phase-02` Context import `ContactName`, `OcrItem`; `QuestSource` ở quest |
| C7 | `plan.md` bảng Phases/dòng thứ tự; `phase-10` dependencies `[2, 7]` |
| C8 | `phase-09` bước 5 + Success Criteria; `plan.md` Success Criteria |
| C9 | `plan.md` đã viết lại mục Làm khi triển khai/Open questions/Audit log |
| C10 | `phase-05`, `phase-06`, `phase-08` đã viết lại/gộp các đoạn vá thành bước liền mạch |
| C11 | `phase-08` bước 2; `phase-06` bước 5 |
| r4(e)2 | `plan.md` Điều kiện tiên quyết + bảng chứng minh/suy đoán |
| r4(e)3 | `plan.md` mục Khóa: chấp nhận khóa vẫn mở khi legacy dọn không biết thẻ nào |
| r4(e)4 | `plan.md` Open questions: bỏ `trust_candidate`; Trust chỉ là bằng chứng phụ |
| Cờ cấu hình | `plan.md` mục Cờ cấu hình; `phase-08` bước 3 |
| Log legacy | `plan.md` mục Luồng dọn/log legacy; `phase-08` bước 8 |
| Giải thích khóa | `plan.md` mục Khóa pending và hết hạn |

## Bổ sung sau review r5 (2026-12-03)

| Mã/quyết định | Nơi đã sửa |
|---|---|
| R5-1 | `phase-08` bước 5/7; `plan.md` cờ cấu hình |
| R5-2 | `plan.md` runlog/log legacy; `phase-06` bước 10; `phase-11` |
| R5-3 | `plan.md` bảng lỗi có cột phát ra; `phase-02` test hai chiều; `phase-05/06/07` các mã cụ thể |
| R5-4 | `phase-02` `quest/guard.py`; `phase-05/06/07` dùng guard chung |
| R5-5 | `phase-02` API khóa `state()`/checkpoint; `phase-05` `mark_in_progress`; `phase-08` confirm |
| R5-6 | `plan.md` khóa; `phase-06` vòng lặp; `closed_expired` reserved |
| R5-7 | `phase-11-legacy-seam.md`; `plan.md` bảng Phases/thứ tự/effort |
| R5-8 | `phase-11` bước 4 (không chặn) |
| R5-9 | `phase-02` loader trùng `card_title` + `RunResult`; `phase-06` `confirm_contacts` |
| r5(f)1 | bỏ log legacy khỏi Phase 8, chuyển phase-11 |
| r5(f)2 | `quest_runner_enabled=True` trước seam = quest-only; sau phase-11 = một-lượt-đủ |
| r5(f)3 | `awaiting_done` một lượt rồi `possible_prior_invite` |
| r5(f)4 | `closed_expired` reserved, chờ fixture `已过期` (Expired) |
| r5(f)5 | TODO ảnh hộp mời Nangong Yu trong `TODO-next-live-session.md` |

## Bổ sung sau review r6 (2026-12-03)

| Mã/quyết định | Nơi đã sửa |
|---|---|
| R6-1 | `phase-08` bước 5/Verification: node `同行-停止` (Companion-stop), định tuyến theo status, test không input sau C/D |
| R6-2 | `phase-02` bước errors: `PENDING_EMITTERS`, phạm vi `quest/**` + `app.py`, kiểm AST `close_expired` |
| R6-3 | `phase-02` `gated_click`; `phase-05/06` chỉ click qua nó; `phase-08` adapter không guard lần hai |
| R6-4 | `phase-02` `run_seq`/`set_seq`; `phase-06` quy tắc `≤1`/`≥2`; quyết định trong `plan.md` |
| R6-5 | `phase-02` thêm `tests/test_quest_progress.py`, `tests/test_quest_guard.py`, `LockConflict` |
| R6-6 | `plan.md` thứ tự Phase 9 quest-only trước Phase 11 |
| R6-7 | `phase-02/03` tên fixture theo MANIFEST |
| R6-8 | `phase-06` bước 13 `confirm_contacts`; `phase-11` Files/Verification; ngoại lệ `wait_toast` |
| R6-9 | ghi nhận effort Phase 2 thấp nhưng không đổi vì không chặn/chưa được chủ dự án chốt |
| Quyết định r6(f) | `plan.md` Quyết định: awaiting/dry-run/stop không đóng Knock Knock/quest-only trước phase-11 |
| Phase 1 xong | `plan.md` ghi chú report Dev, 591 passed, fixture 58 MB |
| Ngân sách context | `plan.md` mục Ngân sách context; mục Context đọc/không đọc trong phase-02…10; `ak-handoff` khi quá 300k |

## Bổ sung sau review r7 (2026-12-04)

| Mã/quyết định | Nơi đã sửa |
|---|---|
| R7-1 | `plan.md` quest-only chain; `phase-08` bước 5/7; `phase-11` seam + Verification: mọi C/D đi `同行-停止` (Companion-stop) |
| R7-2 | `phase-02` API `begin_real_run`; `phase-06` bước 7 nơi gọi; `plan.md` quy tắc `run_seq - set_seq` |
| R7-3 | `phase-03` fixture `ocr/nangong/owner_back.json` + quy tắc chép JSON bổ sung; `phase-02` dùng `ocr/lucia/contacts.json` |
| R7-4 | Context đọc/không đọc của phase-02/05/06/08 |
| R7-5 | `plan.md` ngân sách context: cận trên phase, cảnh báo dưới 300k, handoff ở 300k, cứng 400k |
| R7-6 | Open questions bốn mặc định; thống nhất fixture 58 MB; TODO thêm ảnh toast Lucia |
| R7-7 | `phase-06` Verification test AST `ports.click`; `phase-08` đổi thành không click/không joystick |
| Tách Phase 6 | `phase-06` runner core 4h + `phase-07` runlog/resume 2h; đánh lại Phase 8–11; cập nhật dependency/bảng/ngân sách |
| Điều kiện chạy thật | `plan.md` mục Điều kiện chạy thật; `phase-09` Context; `TODO-next-live-session.md` |
