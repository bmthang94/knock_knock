# Review lần 5: kiểm tra cuối trước `ak-cook` (`plans/261203-1212-companion-quest-runner/`)

Ngày 2026-12-03, review độc lập, chỉ đọc. Tôi không chạm game và không sửa kế hoạch, mã hay các báo cáo trước. File duy nhất được ghi là báo cáo này.

Đã kiểm:

- `ak plan validate plans/261203-1212-companion-quest-runner` → `[OK] ... is a valid plan directory`.
- Effort trong frontmatter: 3+4+7+13+10+6+6+4 = **53h** lõi, cộng phase-09 4h = 57h. Khớp `plan.md:6`, `:132` và `phase-09:23`.
- Dependencies khớp dòng thứ tự `plan.md:132`: P3 `[1,2]`, P4 `[2,3]`, P5 `[2]`, P6 `[3,4,5]`, P7 `[6]`, P8 `[7]`, P9 `[2,7]`.
- Đối chiếu mã: `app.py:1358-1369` (11 cạnh đi vào `结束` (End)); `app.py:1369-1371` (node `结束` (End) đóng giao diện Knock Knock); `app.py:1973-1977` (`_trust_base_dir()` lùi về thư mục chứa file cấu hình); `tests/test_trust_baseline_equiv.py:64-80` (chỉ kiểm tập node/cạnh và tiền tố node mới).
- Tìm `已过期` (Expired) trong `.od-test/**/*.json` và `tests/fixtures/`: **không có**, tức chưa có fixture nào của thẻ hết hạn.
- Đếm, cho từng mã lý do, phase nào nhắc tới nó (`rg -l <mã> phase-0*.md`). Kết quả ở R5-3.
- `git status --short` không đổi trong lúc review. Không chạy lại `pytest` vì không có mã mới; baseline r3 là 591 passed.

## (a) Phán quyết

**`GO_WITH_CHANGES`**. Giao `ak-cook` **Phase 1 ngay**. Phase 2 trở đi cần sửa văn bản theo mục (d).

1. Tám trong 11 mục C đã sửa đúng. C1, C3 và C10 mới sửa một phần.
2. Phương án A (một lượt liền) được ghi nhất quán ở plan.md, phase-05, phase-07 và phase-08. Còn thiếu hai thứ: **cách vào** nhánh quest-only tạm thời, và một test để nhánh tạm không bị bỏ quên (R5-1).
3. Log luồng cũ dùng chung file và định dạng với runlog quest (ghi-trước, fail-closed, resume đọc "file mới nhất chưa có `RunResult`"). Một lượt chỉ có luồng cũ (cờ tắt) sẽ để lại file mà quest sẽ đọc nhầm khi resume. Câu "không ảnh hưởng hành vi" cũng mâu thuẫn với fail-closed (R5-2).
4. Lần viết lại để gộp các đoạn vá (C10) đã làm mất phần ghép "mã ↔ điều kiện". 9 mã C/D và mọi mã A/B không còn được phase nào nhắc tới. Đáng lo nhất là `deny_click` bây giờ chỉ "không gọi click" mà không dừng, và hộp thoát sai tên không còn mã (R5-3, an toàn).
5. API khóa chưa đủ cho ba nhánh `possible_prior_invite`/`awaiting_done`/lượt mới. `mark_in_progress` không có ai gọi. `close_expired` không có bộ phát hiện và không có fixture. `awaiting_done` có thể lặng lẽ bỏ qua một thẻ mãi mãi (R5-5, R5-6).
6. Việc ghép nối thật (seam) không có phase nào sở hữu (R5-7).

## (b) Trạng thái C1–C11 và các mục r4(b)

| Mục | Trạng thái | Vị trí | Ghi chú |
|---|---|---|---|
| C1 | SỬA MỘT PHẦN | plan.md:40-41, :54-62; phase-05:18; phase-07:17-19, :37-39; phase-08:13, :18, :34 | Đã chốt A và ghi nhất quán. Còn: điểm vào quest-only tạm thời chưa định nghĩa (R5-1); việc ghép nối không có phase sở hữu (R5-7) |
| C2 | ĐÃ SỬA ĐÚNG | phase-02:30; phase-06:34, :50; plan.md:149 | Còn chi tiết API ở R5-5 |
| C3 | SỬA MỘT PHẦN | plan.md:74-87; phase-02:27; phase-06:34-38 | Quy tắc thống nhất, `event_id` là hằng. Còn: `closed_expired` không phát hiện được; `awaiting_done` có thể bỏ qua mãi (R5-6) |
| C4 | ĐÃ SỬA ĐÚNG | plan.md:86, :98, :100; phase-06:36-37 | — |
| C5 | ĐÃ SỬA ĐÚNG | phase-05:30; phase-04:38, :41; plan.md:100 | Đã sửa đúng các điểm C5 nêu. Vấn đề mã mồ côi mới ở R5-3 |
| C6 | ĐÃ SỬA ĐÚNG | phase-02:18, :29 | — |
| C7 | ĐÃ SỬA ĐÚNG | plan.md:130, :132; phase-09:6 | — |
| C8 | ĐÃ SỬA ĐÚNG | phase-08:34, :53; plan.md:155 | — |
| C9 | ĐÃ SỬA ĐÚNG | plan.md:104-108, :158-170 | Open questions chỉ còn hai câu thật sự chưa chốt |
| C10 | SỬA MỘT PHẦN | phase-05, phase-06, phase-07 | Bước đã liền mạch, nhưng mất phần ghép "mã ↔ điều kiện" (R5-3) |
| C11 | ĐÃ SỬA ĐÚNG | phase-07:31; phase-06:33 | — |
| N22 | ĐÃ SỬA ĐÚNG | phase-06:35-40 | — |
| N25 | ĐÃ SỬA ĐÚNG | plan.md:98-100 | Xem R5-3 |
| N26 | ĐÃ SỬA ĐÚNG | phase-06:32, :34 | — |
| N27 | ĐÃ SỬA ĐÚNG | phase-02:18, :29 | — |
| N13 | SỬA MỘT PHẦN (chấp nhận) | plan.md:106 | Làm khi triển khai |

`CHANGES-after-audit.md:99-120` khớp vị trí thực tế, trừ dòng C10 ("đã viết lại/gộp") vì nó không nhắc tới phần mã bị mất.

## (c) Phát hiện mới

| # | Mức | Vị trí | Hai đoạn mâu thuẫn / bằng chứng | Hậu quả | Sửa đề xuất (áp dụng nguyên văn) |
|---|---|---|---|---|---|
| R5-1 | HIGH (Phase 7) | phase-07:37, :39; plan.md:62; phase-08:31 | phase-07:37: "`同行-运行` (Companion-run) là điểm vào quest-only tạm thời; nhánh tạm này được phép đi trước `Transport`". phase-07:39: "Đây chỉ là kiểm xung đột, không phải chuyển hướng sang quest ... ngoại lệ duy nhất là nhánh quest-only tạm thời ở bước 5". Không chỗ nào nói vào nhánh tạm ở node nào, bằng status nào, với điều kiện gì. Không có test nào ngăn nhánh tạm sống lâu | Agent phải tự chọn điểm vào, hoặc thêm một cờ UI thứ hai (trái plan.md:50). Phase 8 bước 2/4 không biết bật gì để chạy quest-only | Thay phase-07 bước 7 bằng: "Dòng đầu `transport_to_video_store`: kiểm `config_conflict` trước `_clock_mode()`. **Trước khi seam được nối thật**, `quest_runner_enabled=True` nghĩa là quest-only: ngay sau kiểm xung đột, trả status `同行模式` (Companion mode) → `同行-运行` (Companion-run) → `同行-确认` (Companion-confirm) → `结束` (End), không qua `Transport`. Khi nối seam (phase ghép nối), xóa nhánh này trong cùng thay đổi." Thêm test `test_quest_only_entry_removed_when_seam_wired`: nếu đồ thị thật có cạnh `转同行` (To companion) từ node legacy thì cạnh `传送到录像店` (Teleport to Video store) → `同行-运行` (Companion-run) phải không còn. Sửa phase-07:37 "Hai node đều kết thúc về `结束`" thành "quest-only chạy `同行-运行` → `同行-确认` → `结束` (Companion-run → Companion-confirm → End)" |
| R5-2 | HIGH (Phase 6–7) | plan.md:44, :72; phase-06:43; phase-07:40, :58; `app.py:1973-1977` | plan.md:44: runlog "flush+fsync trước input; dùng chung cho legacy/quest với trường `flow`". plan.md:72: log legacy "cùng một file nhật ký ... không ảnh hưởng hành vi". phase-06:43: "Ghi `intent` thất bại ⇒ không gửi input, `STOP('runlog_unwritable')` ... Resume đọc file mới nhất chưa có `RunResult`". phase-07:58: "Cờ tắt thì luồng cũ không đổi", trong khi log legacy "luôn ghi". `_trust_base_dir()` lùi về thư mục chứa file cấu hình khi test không đặt `trust_progress_path` | (1) Một lượt chỉ legacy (cờ tắt) tạo file `quest_runs/*.jsonl` không có `RunResult`. Lần chạy quest sau resume từ file này, mà bảng `resume_decision` không có loại `intent` nào của legacy, nên kết quả không xác định. (2) Writer dùng chung thì hoặc dừng luồng legacy khi ghi lỗi (đổi hành vi), hoặc nuốt lỗi (trái fail-closed). (3) Giới hạn 30 file (plan.md:107) đếm cả file legacy. (4) Các test chạy node legacy (`tests/test_contact_traversal.py`, `test_trust_app_target.py`) có thể ghi file ra ngoài `tmp_path` | Thay plan.md:44 + :72 + phase-06:43 + phase-07:40 bằng: "Hai writer tách biệt, cùng định dạng dòng `intent`/`result` và trường `flow`. Quest: `quest_runs/<run_id>.jsonl`, fail-closed (`runlog_unwritable`). Legacy: `legacy_runs/<run_id>.jsonl`, best-effort: mọi lỗi I/O bị nuốt và ghi `log.warning`, không fsync, không bao giờ đổi status/retry của node legacy. Resume chỉ đọc `quest_runs/` và chỉ các dòng `flow=quest`. Khi chạy một lượt liền, `RunResult` của quest ghi `legacy_run_id` để đối chiếu. Đường dẫn log được tiêm vào app (test dùng `tmp_path`); test cũ không được sinh file ngoài `tmp_path`." Thêm vào phase-07 Verification: "test ghi log legacy lỗi (thư mục chỉ đọc) ⇒ chuỗi node và action legacy không đổi" |
| R5-3 | HIGH (an toàn) | plan.md:93-100; phase-07:31; phase-06:33, :42; phase-05:36; phase-02:38 | Các mã trong bảng mà **không phase nào nhắc tới**: `unverified_step`, `intertitle_mismatch`, `other_companion_active`, `timeout_loading`, `timeout_tracker`, `max_steps`, `confirm_name_mismatch`, `exit_name_mismatch`, `forbidden_screen`, `pulse_not_moved`, `shift_ambiguous`, `focus_plain`, `wait_*`. phase-07:31 nay chỉ còn "⇒ không gọi `controller.click`"; bản r3 có "dừng mã D tương ứng". phase-06:33 không còn nói hộp thoát sai tên thì làm gì. Test AST (phase-02:38) chỉ kiểm "mã được dùng ⊆ enum", không kiểm chiều ngược lại | Sau khi bị từ chối click, runner có thể tiếp tục gửi input khác. Hộp thoát sai tên không có hành vi xác định. Agent phải tự ghép điều kiện với mã | Thêm cột "Phát ra ở (điều kiện)" vào bảng plan.md:93-100. Tối thiểu: `pulse_not_moved`/`shift_ambiguous` ↔ phase-04 bước 4; `focus_plain` ↔ phase-04 bước 6; `wait_npc_scripted` ↔ phase-04 bước 7; `wait_heading` ↔ phase-04 bước 3; `wait_loading`/`timeout_loading` ↔ phase-05 bước 7, phase-06 bước 9 (90 s); `intertitle_mismatch` ↔ phase-05 bước 7 (sau loading là `INTERTITLE` không khớp hồ sơ); `other_companion_active` ↔ phase-05 bước 8 (HUD đồng hành của nhân vật khác); `confirm_name_mismatch` ↔ phase-05 bước 5; `wait_tracker`/`timeout_tracker` ↔ phase-06 bước 9 (15 s); `wait_toast` ↔ phase-06 bước 8; `max_steps` ↔ phase-06 bước 2 (`max_steps=320`/`max_clicks=80`); `exit_name_mismatch` ↔ phase-06 bước 5; `unverified_step` ↔ phase-02 bước 9 (bước có nguồn `unknown`); `forbidden_screen` ↔ guard (R5-4). Sửa phase-07:31: "... ⇒ không gọi `controller.click`, trả mã D tương ứng, runner dừng ngay, không gửi input nào nữa". Sửa phase-06:33: "không khớp tên ⇒ `STOP('exit_name_mismatch')`, không bấm `取消` (Cancel), để nguyên hộp". Thêm vào phase-02 bước 10: "test chiều ngược: mọi mã trong enum có ít nhất một chỗ phát ra trong `quest/*.py`, hoặc được đánh dấu `reserved`" |
| R5-4 | MEDIUM | phase-02:29; phase-05:34; phase-07:31; phase-06:61 | phase-02:29: "Danh sách từ khóa nhóm D cố định trong mã" (không nói module nào). phase-05:34 có danh sách từ khóa riêng. `deny_click`/`ClickExpectation` chỉ có ở adapter Phase 7. Nhưng phase-06:61 yêu cầu test "C/D không gửi input" từ trước khi có Phase 7 | Hai danh sách từ khóa dễ lệch nhau; Phase 6 không có guard D để test offline | Thêm vào phase-02 Files + bước 10: "`quest/guard.py`: `CONSUME_KEYWORDS`, `ClickExpectation(screen, target_text, full_names)`, `deny_click(observation, expect) -> ReasonCode \| None` (thuần). Phase 5 `decide_confirm` dùng `CONSUME_KEYWORDS` này. Runner Phase 6 bọc mọi `ports.click` bằng `deny_click` trên frame mới. Adapter Phase 7 không tự định nghĩa lại." |
| R5-5 | MEDIUM | phase-02:30; phase-06:32, :36-38; phase-07:36 | API có `pending(character_id,event_id)` nhưng không nói trả về gì, trong khi phase-06:36-38 cần phân biệt ba nhánh theo trạng thái. `mark_in_progress()` không có ai gọi. `checkpoint()` không nêu trường, nhưng phase-06:32 cần `main_done`. phase-07:36 chỉ đóng `pending_verify`, bỏ sót `COMPLETED` | Agent tự chọn kiểu trả về và thời điểm chuyển `IN_PROGRESS`; resume (4) không biết ghi gì | Thay phase-02:30 bằng: "`LockState` enum; `state(character_id, event_id) -> LockState \| None` (`load_error` ⇒ raise `ProgressUnreadable`); `mark_pending` chỉ hợp lệ khi `state` là `None` hoặc `CLOSED_*`; `mark_in_progress` gọi ở phase-05 bước 7 khi `WORLD_COMPANION` ổn định 2 frame, và ở resume (4); `checkpoint(character_id, event_id, stage, main_done: bool, trust_seen: bool)`." Sửa phase-07:36: "đóng `COMPLETED`/`PENDING_VERIFY` thành `CLOSED_DONE`" |
| R5-6 | MEDIUM | plan.md:84-86; phase-06:34, :36; fixture | plan.md:85: "legacy xóa hết hạn nhưng không biết thẻ nào ⇒ khóa vẫn mở; người chơi xử lý theo hướng dẫn `possible_prior_invite`". Nhưng một bản ghi `PENDING_VERIFY` có thẻ hết hạn rồi bị legacy dọn sẽ không bao giờ thấy `[已办]` (Done). Khi thẻ cùng tiêu đề trở lại thì rơi vào `awaiting_done` (plan.md:86): bỏ qua thẻ, không dừng, không có hướng dẫn, và lặp lại mãi. `close_expired` cần "quest đọc được dấu hết hạn kèm tên", nhưng phase-05 không có bước đọc dấu hết hạn, không có fixture `已过期` (Expired), và trong phương án A thì legacy đã dọn trước khi quest chạy | Một thẻ bị bỏ qua vĩnh viễn mà người chơi không được báo; `CLOSED_EXPIRED` là nhánh không thể đạt tới | Thêm vào plan.md:86: "`awaiting_done` chỉ áp dụng cho bản ghi được đặt `COMPLETED`/`PENDING_VERIFY` trong lượt hiện tại hoặc lượt ngay trước (đếm theo `run_id`, không theo ngày); từ lượt thứ hai trở đi mà thẻ vẫn `[待办]` (To-do) ⇒ `STOP('possible_prior_invite')` kèm hướng dẫn." Thay plan.md:84 phần (b) bằng: "`close_expired`/`CLOSED_EXPIRED`: v1 chỉ có ở mức store và test đơn vị (`reserved`), chưa có bộ phát hiện vì chưa có fixture thẻ hết hạn; bổ sung khi có ảnh `已过期` (Expired) đã che UID." |
| R5-7 | MEDIUM | plan.md:41, :155; phase-07:19, :38; phase-08:34 | plan.md:41: "Việc nối thật ... tách thành bước riêng sau khi chủ dự án sửa luồng mời và merge main". Không có file phase nào cho bước này, nhưng Success Criteria plan.md:155 và phase-08 bước 5 lại cần nó. Ngoài ra, `结束` (End) đóng giao diện Knock Knock (`app.py:1369-1371`); khi đổi cạnh sang `转同行` (To companion), quest sẽ bắt đầu khi Knock Knock vẫn đang mở, mà phase-05:13 chỉ nói tới điểm xuất phát "world bình thường hoặc đồng hành" | Bước ghép nối dễ bị bỏ quên; khi làm thì không có test cho màn xuất phát mới | Thêm `phase-10-legacy-seam-wiring.md` (`status: blocked`, `dependencies: [7]`, `blockedBy`: chủ dự án sửa `挑选代理人` (Pick agent) → `点击邀约` (Click invite) và merge main, ngoài 53h lõi). Nội dung: đổi 11 cạnh `app.py:1358-1368` theo phase-07 bước 6; xóa nhánh quest-only (R5-1); `invite.open_contacts()` chấp nhận xuất phát từ `CONTACT_LIST`/`CARD`; test chuỗi node thật. Cập nhật bảng Phases và plan.md:132 |
| R5-8 | LOW | phase-07:40; plan.md:66, :72; `app.py:1256`, `:1405` | Log legacy chèn vào `挑选代理人` (Pick agent) và `点击邀约` (Click invite), đúng hai node chủ dự án sắp sửa trên main | Gần như chắc chắn xung đột khi merge | Nếu vẫn làm ở Phase 7: "mỗi điểm log là một dòng gọi `self._legacy_log(kind, **fields)`; không đổi cấu trúc node". Hoặc chuyển phần này sang phase-10 (câu hỏi f1) |
| R5-9 | LOW | phase-06:35; phase-02:29, :45; phase-06:43; phase-07:33, :36 | Quy tắc "loader từ chối hai hồ sơ trùng `card_title`" nằm ở phase-06, trong khi loader là của Phase 2. `RunResult`/`RunSummary` không có module sở hữu. Logic chỉ-đọc của `同行-确认` (Companion-confirm) nằm trong node app, không có hàm thuần để test | Test loader ở Phase 2 bỏ sót; kiểu `RunResult` bị định nghĩa ở nhiều nơi | Chuyển quy tắc trùng `card_title` sang phase-02 bước 3 + test. Ghi rõ "`RunResult`, `RunSummary` định nghĩa trong `quest/runlog.py`". Thêm vào phase-06: "`confirm_contacts(ports, store, profiles) -> ConfirmSummary` thuần; node `同行-确认` (Companion-confirm) chỉ gọi hàm này" |

### Theo các gợi ý (a)–(h) của handoff

- (a) Quest-only tạm thời: R5-1 (thiếu điểm vào và test chặn nhánh tạm), R5-7 (thiếu phase ghép nối).
- (b) Khóa: thống nhất về văn bản (plan.md:78-87, phase-06:36-38). Còn thiếu API (R5-5) và có điểm treo (R5-6).
- (c) Mã lý do: R5-3. Các mã mới `closed_expired` (R5-6), `awaiting_done`, `list_truncated`/`list_scroll_unverified` (phase-05:30) và `runlog_unwritable` (phase-06:43) đều có chỗ phát ra.
- (d) Dependency và effort: đúng.
- (e) Tên và phase sở hữu: R5-4, R5-5, R5-9.
- (f) Log legacy: do Phase 7 sở hữu. Không phá `test_trust_baseline_equiv`, vì không thêm hay bớt node hoặc cạnh. Nhưng có các rủi ro ở R5-2 và R5-8.
- (g) Phase 8: tách quest-only và một-lượt-đủ rõ ràng (phase-08:13, :34, :52-53). Còn phụ thuộc R5-1 để biết cách vào quest-only.
- (h) Open questions: chỉ còn hai câu thật sự chưa chốt (plan.md:160-161).

## (d) Thay đổi tối thiểu bắt buộc trước `ak-cook`

- **Trước Phase 2:** R5-3 (cột "Phát ra ở" và test chiều ngược), R5-4 (`quest/guard.py`), R5-5 (API khóa), R5-9 (luật trùng `card_title` chuyển sang Phase 2, chỗ định nghĩa `RunResult`).
- **Trước Phase 5/6:** R5-2 (tách writer, resume chỉ đọc `flow=quest`), R5-6 (`awaiting_done` có giới hạn; `close_expired` đánh dấu `reserved`).
- **Trước Phase 7:** R5-1 (điểm vào quest-only + test chặn nhánh tạm), R5-7 (phase-10).
- **Không chặn:** R5-8.

## (e) Bảng sẵn sàng theo phase

| Phase | Trạng thái | Lý do |
|---|---|---|
| 1 Baseline and evidence | **SẴN SÀNG ak-cook** | Không phụ thuộc phát hiện nào |
| 2 Profiles and contracts | **CẦN SỬA NHỎ TRƯỚC** | Phase này tạo `errors.py`, `progress.py`, loader và guard: cần R5-3, R5-4, R5-5, R5-9 |
| 3 Vision primitives | **SẴN SÀNG ak-cook** (khi Phase 2 xong) | Không chạm các phát hiện |
| 4 Navigator | **SẴN SÀNG ak-cook** (khi 2, 3 xong) | Nếu áp R5-3 thì chỉ thay ở bảng, không phải sửa phase-04 |
| 5 Contact-card invitation | **CẦN SỬA NHỎ TRƯỚC** | Cần R5-3 (mã cho loading/intertitle/companion khác), R5-4 (từ khóa chung), R5-5 (`mark_in_progress`) |
| 6 Runner core | **CẦN SỬA NHỎ TRƯỚC** | Cần R5-2 (chọn file resume), R5-3 (`exit_name_mismatch`), R5-5, R5-6, R5-9 |
| 7 App integration | **BỊ CHẶN** (bởi văn bản) | R5-1 và R5-2 làm Phase 7 không thể làm mà không đoán. Không cần chờ merge main, vì seam chỉ test bằng mock |
| 8 Live verification | **BỊ CHẶN** | Cần Phase 7. Phần một-lượt-đủ còn cần phase-10 và luồng mời đã sửa. Mỗi lần mời thật phải được chủ dự án đồng ý |
| 9 Import/export (tuỳ chọn) | **SẴN SÀNG ak-cook** (khi 2 và 7 xong) | Văn bản đủ; không chặn v1 |

Thứ tự giao việc đề xuất:

1. Giao Phase 1 ngay. Trong lúc đó, sửa văn bản cho các mục "Trước Phase 2" và "Trước Phase 5/6".
2. Phase 2.
3. Phase 3 ‖ Phase 5 song song (khác file, cùng phụ thuộc Phase 2).
4. Phase 4.
5. Phase 6. Trong lúc làm Phase 6, sửa R5-1 và R5-7.
6. Phase 7.
7. Phase 8 phần quest-only, song song với Phase 9 nếu chủ dự án muốn (9 chạy offline).
8. Phase 10 và Phase 8 phần một-lượt-đủ, sau khi main được merge.

## (f) Câu hỏi cho chủ dự án

1. Log luồng mời cũ: thêm ngay ở Phase 7 trên nhánh này (dễ xung đột với bản sửa `挑选代理人` (Pick agent)/`点击邀约` (Click invite) trên main), hay làm trong phase-10 sau khi merge?
2. Trước khi nối seam, chấp nhận để `quest_runner_enabled=True` nghĩa là quest-only (không thêm cờ UI thứ hai) không?
3. Chấp nhận quy tắc `awaiting_done` chỉ kéo dài một lượt, sau đó dừng `possible_prior_invite` kèm hướng dẫn (R5-6) không?
4. `closed_expired` để `reserved` trong v1, hay anh sẽ chụp một thẻ `已过期` (Expired) đã che UID làm fixture?
5. Open question r2(e)3 (ảnh hộp mời Nangong Yu) vẫn đang chờ.

## Status

`DONE_WITH_CONCERNS`

Concerns: chỉ đọc kế hoạch và mã, không chạy test mới, không chạm game. Nhận định ở R5-2 về việc test cũ ghi file ra ngoài `tmp_path` suy ra từ `app.py:1973-1977` cùng việc các test đó chạy node legacy; tôi chưa chạy thử để xác nhận.
