# Review lần 6: kiểm tra sau r5 (`plans/261203-1212-companion-quest-runner/`)

Ngày 2026-12-03, review độc lập, chỉ đọc. Tôi không chạm game, không sửa kế hoạch, mã, báo cáo cũ hay file của Dev. File duy nhất được ghi là báo cáo này.

Đã kiểm:

- `ak plan validate plans/261203-1212-companion-quest-runner` → `[OK] ... is a valid plan directory`.
- Effort trong frontmatter: lõi 3+4+7+13+10+6+6+4 = **53h** (`plan.md:6`, `:153`); phase-09 4h; phase-10 4h (`status: blocked`, `dependencies: [7]`). Dependencies P1–P10 khớp dòng thứ tự `plan.md:153`.
- Đối chiếu mã thật:
  - `app.py:1358-1368`: đúng 11 cạnh `@node_from` đi vào `结束` (End), khớp phase-10:22.
  - `app.py:1369-1400`: `finish()` lặp tối đa 5 vòng, bấm `Cancel` ở hộp Trust, bấm `sc.CLOSE_POINT` khi còn trong Knock Knock, và không bấm gì khi đã ra ngoài.
  - `app.py:929`, `:940`: `transport_to_video_store` và `_clock_mode()`, khớp phase-07:39.
- File của Dev, chỉ xem để nhận xét phase-01:
  - `tests/fixtures/quest/` có `frames/` (30 ảnh), `minimap/` (98 crop), `focus/`, `nav_csv/` (7 CSV) và `ocr/`.
  - `MANIFEST.md:85-86` ghi hộp mời và hai lựa chọn mở đầu của Nangong Yu là "CHỈ có nguồn văn bản".
  - Đã có `plans/reports/verification-261203-2323-quest-phase1.md`. Tôi không review báo cáo này.
- Không chạy `pytest`: chưa có mã quest; MANIFEST của Dev ghi baseline 591 passed.

## (a) Phán quyết

**`GO_WITH_CHANGES`**. Giao Phase 2 được sau 4 sửa nhỏ ở mục (d). Phase 3 và 4 làm được ngay khi phụ thuộc xong.

1. R5-1, R5-2, R5-5, R5-7, R5-8, R5-9 đã sửa đúng. R5-3, R5-4, R5-6 mới sửa một phần.
2. Phần quest-only và seam đã nhất quán:
   - Điểm vào ở dòng đầu `transport_to_video_store`, status `同行模式` (Companion mode).
   - Có test chặn nhánh tạm, `test_quest_only_entry_removed_when_seam_wired`.
   - phase-10 dẫn đúng số dòng và số cạnh trong mã thật.
3. **HIGH, an toàn (R6-1):** chuỗi `同行-运行` → `同行-确认` → `结束` (Companion-run → Companion-confirm → End) chạy với **mọi** status. Sau một lần dừng C/D, `同行-确认` (Companion-confirm) vẫn click để mở Knock Knock. `结束` (End) cũng click `CLOSE_POINT` nếu đang dừng trong Knock Knock (ví dụ `consume_text` ở hộp mời). Cả hai trái quy tắc plan.md:121: không gửi input sau C/D.
4. **HIGH (R6-2):** test hai chiều của bảng mã (phase-02:39) không thể xanh ở Phase 2, vì phần lớn chỗ phát ra mã nằm ở Phase 4–7/9 và `config_conflict` nằm trong `app.py`. Chưa có cách triển khai test theo từng giai đoạn.
5. **MEDIUM:**
   - Cổng click có hai lớp. Adapter cần `ClickExpectation`, nhưng `QuestPorts.click` không nhận tham số này (R6-3).
   - `awaiting_done` đếm "lượt" chưa định nghĩa thứ tự và chưa nói những lượt nào được tính (R6-4).
   - Phase 2 tạo `guard.py` và `progress.py` nhưng không có file test riêng cho chúng (R6-5).

## (b) Trạng thái R5-1…R5-9 và r5(b)

| Mục | Trạng thái | Vị trí | Ghi chú |
|---|---|---|---|
| R5-1 | ĐÃ SỬA ĐÚNG | plan.md:50, :62; phase-07:37, :39; phase-10:21 | Có điểm vào, status và test chặn nhánh tạm. Thứ tự Phase 8 so với 10 xem R6-6 |
| R5-2 | ĐÃ SỬA ĐÚNG | plan.md:44, :72; phase-06:44; phase-10:24-25 | Đã tách writer; resume chỉ đọc `flow=quest` |
| R5-3 | SỬA MỘT PHẦN | plan.md:93-119; phase-04:37-41; phase-05:34-37; phase-06:31, :34, :42-43; phase-07:31 | Cột "Phát ra ở" và bảng phụ đã có; văn bản các phase đã ghi lại mã. Còn: test hai chiều chưa chạy được theo giai đoạn (R6-2); plan.md:97 mất ngoại lệ toast (R6-8) |
| R5-4 | SỬA MỘT PHẦN | phase-02:38; phase-05:34; phase-06:31; phase-07:31 | Đã có `guard.py` và `CONSUME_KEYWORDS` dùng chung. Còn: hai lớp guard và chữ ký cổng lệch nhau (R6-3) |
| R5-5 | ĐÃ SỬA ĐÚNG | phase-02:30; phase-05:36; phase-06:49; phase-07:36 | Chưa nói `mark_pending` gặp trạng thái không hợp lệ thì làm gì (gộp vào R6-5) |
| R5-6 | SỬA MỘT PHẦN | plan.md:84, :86; phase-06:35, :37; TODO:4 | `closed_expired` đã `reserved`. `awaiting_done` đếm lượt chưa định nghĩa (R6-4) |
| R5-7 | ĐÃ SỬA ĐÚNG | phase-10; plan.md:151, :153 | Khớp `app.py:1358-1371` |
| R5-8 | ĐÃ SỬA ĐÚNG | plan.md:128; phase-07:40; phase-10:24 | — |
| R5-9 | ĐÃ SỬA ĐÚNG | phase-02:29, :38; phase-06:25, :72-74 | `confirm_contacts` chưa có test (R6-8) |
| C1 | ĐÃ SỬA ĐÚNG | qua R5-1, R5-7 | — |
| C3 | SỬA MỘT PHẦN | qua R5-6 | Xem R6-4 |
| C10 | SỬA MỘT PHẦN | phase-06:72-74; phase-08:28 | Còn đoạn vá nằm sau Success Criteria (R6-8) |

`CHANGES-after-audit.md:121-139` khớp vị trí thực tế, trừ R5-3 và R5-4 như đã nêu.

## (c) Phát hiện mới

| # | Mức | Vị trí | Hai đoạn mâu thuẫn / bằng chứng | Hậu quả | Sửa đề xuất (áp dụng nguyên văn) |
|---|---|---|---|---|---|
| R6-1 | HIGH (an toàn, Phase 7) | phase-07:37, :38; plan.md:62; plan.md:121; `app.py:1375-1400` | phase-07:37: "Quest-only chạy `同行-运行` → `同行-确认` → `结束` (Companion-run → Companion-confirm → End)", không phân theo status. plan.md:121: "Mỗi dừng C/D ... để game nguyên chỗ, không tự điều hướng/thoát thêm". `同行-确认` (Companion-confirm) phải mở danh bạ, tức là click. `finish()` bấm `sc.CLOSE_POINT` khi `_in_knock_knock` | Khi runner dừng `consume_text`, `confirm_name_mismatch` hoặc `card_mismatch` ở hộp mời trong Knock Knock, hoặc dừng `unknown_choice` giữa thoại, node sau vẫn gửi click vào một màn chưa được xác minh | Thêm vào phase-07 bước 5: "`同行-运行` (Companion-run) trả status theo `RunResult`: kết thúc bình thường (`no_pending_card`, `max_quests_reached`, hết vòng) ⇒ `同行-确认` (Companion-confirm) → `结束` (End). Mọi mã nhóm C/D, kể cả khi `同行-确认` tự dừng C/D ⇒ node `同行-停止` (Companion-stop): không screenshot-click, không gọi `结束` (End), chỉ ghi `RunResult` và trả `round_fail(<mã>)`." Thêm test `test_quest_stop_chain_sends_no_input`: với mỗi mã C/D, FakeController ghi 0 click/0 joystick sau khi `同行-运行` trả status. Thêm tiền tố `同行-` (Companion-) đã có trong allow-list |
| R6-2 | HIGH (Phase 2) | phase-02:39; plan.md:93-119; phase-07:39 | phase-02:39: "Phase 2 kiểm hai chiều: ... mọi mã trong bảng có ít nhất một nơi phát ra hoặc được đánh dấu `reserved`". Lúc làm Phase 2, chỗ phát ra của hầu hết mã chưa tồn tại (phase-04/05/06/07). `config_conflict` phát ra trong `app.py` (phase-07:39), không nằm trong `quest/*.py`. `imported_profile` chỉ có ở Phase 9 (tuỳ chọn) | Agent sẽ hoặc đánh dấu gần hết mã là `reserved` (test mất tác dụng), hoặc để test đỏ, trái Success Criteria phase-02:51 | Thay phase-02 bước 11 bằng: "`tests/test_quest_errors.py` có `PENDING_EMITTERS: dict[ReasonCode, int]` (mã → phase sẽ phát ra). Test chiều ngược bỏ qua mã trong `PENDING_EMITTERS`; mỗi phase 4/5/6/7 phải xóa mã của mình khỏi dict khi viết chỗ phát ra. Phase 8 kiểm dict rỗng. Phạm vi quét: `knock_knock_mac/quest/**/*.py` và `knock_knock_mac/app.py`. `reserved` v1 chỉ gồm `closed_expired` và (nếu chưa làm Phase 9) `imported_profile`. Thêm kiểm AST: `close_expired(` chỉ xuất hiện trong `quest/progress.py` và test." |
| R6-3 | MEDIUM (Phase 2/5/6/7) | phase-02:35, :38; phase-05 (không nhắc guard); phase-06:31; phase-07:31 | phase-02:35: `click(x, y, wait=0.0) -> bool`, không có kỳ vọng. phase-07:31: "Trước mọi click, adapter gọi `deny_click` ... với `ClickExpectation` ... adapter tự tạo observation". phase-06:31 cũng "runner bọc mọi `ports.click` bằng `deny_click`", nhưng câu này lại nằm trong bước `OPENING/MAIN`. `invite.py` (Phase 5) click trước khi runner có | Adapter không có `ClickExpectation` để gọi guard; mỗi click tốn hai lần OCR toàn khung; các click mời ở Phase 5 không rõ có đi qua guard không | Thêm vào phase-02 bước 10: "`gated_click(ports, expect: ClickExpectation, x, y, wait=0.0) -> ReasonCode \| None`: chụp frame mới → `build_observation` → `deny_click` → `ports.click`; `False` ⇒ `input_failed`. Phase 5/6 chỉ được click qua `gated_click`; test AST: không có `ports.click(` ngoài `quest/guard.py`." Sửa phase-06:31: bỏ câu bọc click ra khỏi bước 2, ghi một câu chung "mọi click của runner/dialogue/invite/thoát đi qua `gated_click`". Sửa phase-07:31: "Adapter không chạy lại `deny_click`; chỉ nối `controller.click`. Test: mọi đường tới `controller.click` trong quest đi qua `gated_click`." Chuyển test fixture nhóm D sang `tests/test_quest_guard.py` (Phase 2) |
| R6-4 | MEDIUM (Phase 2/6) | phase-02:30; phase-06:37; plan.md:86 | phase-02:30: bản ghi lưu `run_id` của lượt đặt `COMPLETED`/`PENDING_VERIFY`. phase-06:37: "`awaiting_done` chỉ trong lượt hiện tại/lượt ngay trước; từ lượt thứ hai trở đi ... ⇒ `possible_prior_invite`". Định dạng và thứ tự `run_id` không được định nghĩa ở đâu; cũng không nói lượt dry-run, perception-probe hay lượt dừng trước danh bạ có được tính không. Câu "từ lượt thứ hai trở đi" là câu tôi đề xuất ở r5 và vẫn mơ hồ | Agent có thể leo thang quá sớm (lượt dry-run cũng tính) hoặc không bao giờ leo thang | Thay phase-02:30 phần `run_id` bằng: "`quest_progress.json` có `run_seq: int`, tăng 1 mỗi khi một lượt **thật** (không `quest_dry_run`, không `quest_perception_probe`) đọc xong danh bạ lần đầu. Bản ghi lưu `set_seq` khi vào `COMPLETED`/`PENDING_VERIFY`." Thay phase-06:37 bằng: "`run_seq - set_seq ≤ 1` ⇒ `awaiting_done`; `≥ 2` ⇒ `STOP('possible_prior_invite')` kèm hướng dẫn." Cập nhật plan.md:86 cho khớp |
| R6-5 | MEDIUM (Phase 2) | phase-02:23, :30, :38, :44-46 | Phase 2 tạo `guard.py`, `progress.py` và kiểu `RunResult`, nhưng danh sách test chỉ có profiles/loader/decisions/errors. Test trạng thái khóa chỉ có ở phase-06:59. phase-02:30: "`mark_pending` chỉ hợp lệ khi `state` là `None` hoặc `CLOSED_*`", không nói vi phạm thì làm gì | Store và guard không có test cho tới Phase 6; mỗi agent hiểu "không hợp lệ" một kiểu | Thêm vào phase-02 Files và Verification: `tests/test_quest_progress.py` (chuyển trạng thái đúng/sai, ghi nguyên tử, file hỏng ⇒ `ProgressUnreadable`, `run_seq`) và `tests/test_quest_guard.py` (`次数` (count)/`¥`/tên lệch/`UNKNOWN` ⇒ mã D; chữ thoại có từ khóa không bị chặn; `gated_click` không gọi `ports.click` khi bị từ chối). Thêm vào phase-02:30: "`mark_pending` ở trạng thái khác ⇒ raise `LockConflict`; nơi gọi đổi thành `possible_prior_invite`" |
| R6-6 | LOW | plan.md:153, :175; phase-10:21; phase-08:33-35 | plan.md:153: phase-10 "không chặn quest-only". phase-10:21 xóa nhánh quest-only. Success Criteria plan.md:175 cần "Live quest-only" | Nếu phase-10 làm trước phần live của Phase 8 thì không còn đường chạy quest-only để kiểm chứng | Thêm vào plan.md:153: "Phase 8 phần quest-only phải chạy trước phase-10; sau phase-10, quest chỉ chạy qua một-lượt-đủ." |
| R6-7 | LOW | phase-02:36; phase-03:32, :40; `MANIFEST.md:60, :73, :254-256, :283-285` | phase-02:36: "Fixture: `contacts_analyze.json`, `dlg15.png`/`dlg17.png`, fixture âm `evidence_lucia/dlg16.png`". Nhưng `dlg15`/`dlg17` có ở cả `evidence_lucia/` lẫn `evidence_c/`, và Phase 1 đã đổi tên (`frames/L09_...` = `evidence_lucia/dlg15.png`, `frames/N07_...` = `evidence_c/dlg17.png`) | Agent phải tra MANIFEST và có thể lấy nhầm nhân vật | Sửa phase-02/03: dẫn tên trong `tests/fixtures/quest/` theo MANIFEST (ví dụ `frames/L09_choice_two_options_coffee_or_sugar.png`, `frames/N07_choice_two_options_exchange_or_strategy.png`, `ocr/lucia/dlg16.json`) |
| R6-8 | LOW | phase-06:72-74; phase-08:28; plan.md:97; phase-10 | Mục "Confirm thuần" nằm sau Success Criteria và không có test. phase-08:28 là một câu đứng lẻ giữa Files và Tasks. plan.md:97 ghi "hết hạn ⇒ mã C tương ứng", trong khi phase-06:42 ghi toast "phân loại lại" (bản r3 có ngoại lệ này). phase-10 không có mục Files/Verification | Khó đọc; chi tiết dễ bị bỏ sót | Chuyển "Confirm thuần" thành phase-06 bước 14 và thêm test `confirm_contacts` vào Verification. Sửa plan.md:97: "hết hạn ⇒ mã C tương ứng (riêng `wait_toast`: bỏ cờ overlay rồi phân loại lại)". Thêm cho phase-10 mục Files (`app.py`, `quest/invite.py`, `tests/test_quest_node_chain.py`) và Verification |
| R6-9 | LOW | phase-02:5 | Phase 2 vẫn 4h, nhưng nay gồm thêm guard, máy trạng thái khóa, kiểu runlog và test hai chiều | Ước lượng thấp (suy luận từ khối lượng, không đo) | Chủ dự án cân nhắc 6h; không chặn |

### Theo các gợi ý (a)–(h) của handoff

- (a) Mã lý do:
  - Bảng phụ không có mã nào mà bảng chính thiếu nhóm.
  - `closed_expired` là `reserved` và không bị phát ra theo văn bản; nên thêm kiểm AST (R6-2).
  - Test hai chiều chưa chạy được theo giai đoạn (R6-2).
- (b) Khóa:
  - API và nơi gọi đã khớp: `mark_in_progress` ở phase-05:36 và phase-06:49; `close_done` ở phase-05:31 và phase-07:36; đóng `COMPLETED`/`PENDING_VERIFY`; `ProgressUnreadable` khi file hỏng.
  - Còn thiếu cách đếm lượt (R6-4) và hành vi khi `mark_pending` vi phạm (R6-5).
- (c) Quest-only/seam: điểm vào, status và test chặn nhánh tạm đã nhất quán. Số dòng và số cạnh ở phase-10 khớp mã thật. Còn chuỗi sau dừng C/D (R6-1) và thứ tự Phase 8 so với 10 (R6-6).
- (d) Cổng click: R6-3.
- (e) Effort và dependency: đúng.
- (f) Phase sở hữu: `runlog.py` (Phase 2 tạo kiểu, Phase 6 sửa) được ghi rõ ở phase-06:25. `gated_click` hiện chưa có chủ (R6-3).
- (g) Open questions chỉ còn câu cuộn danh sách (plan.md:185). TODO live (`TODO-next-live-session.md:3-9`) đủ các mục đã chốt.
- (h) phase-01 khớp với việc Dev đang làm: 7 CSV, ảnh toàn khung theo bước, MANIFEST ghi rõ nguồn chỉ có văn bản của Nangong Yu, baseline 591. Không thấy mâu thuẫn.

## (d) Thay đổi tối thiểu bắt buộc

Trước khi giao Phase 2:

1. R6-2: `PENDING_EMITTERS`, phạm vi quét có `app.py`, kiểm AST cho `close_expired`.
2. R6-3: `gated_click` trong `quest/guard.py`; Phase 5/6 chỉ click qua nó; adapter không guard lần hai.
3. R6-4: `run_seq`/`set_seq` trong `quest_progress.json` (phần store thuộc Phase 2; quy tắc `≤ 1`/`≥ 2` thuộc phase-06).
4. R6-5: `tests/test_quest_progress.py`, `tests/test_quest_guard.py`, `LockConflict`.

Trước khi giao Phase 7:

5. R6-1: định tuyến theo status, node `同行-停止` (Companion-stop), test không gửi input sau C/D.

Không chặn: R6-6, R6-7, R6-8, R6-9.

## (e) Bảng sẵn sàng theo phase

| Phase | Trạng thái | Lý do |
|---|---|---|
| 1 Baseline and evidence | Dev đang làm/đã có báo cáo | phase-01 khớp với kết quả Dev; tôi không review báo cáo `verification-261203-2323-quest-phase1.md` |
| 2 Profiles and contracts | **CẦN SỬA NHỎ TRƯỚC** | R6-2, R6-3, R6-4 (store), R6-5 |
| 3 Vision primitives | **SẴN SÀNG ak-cook** (khi 2 xong) | Chỉ có R6-7 (tên fixture), không chặn |
| 4 Navigator | **SẴN SÀNG ak-cook** (khi 2, 3 xong) | Mã đã ghi đủ trong phase-04 |
| 5 Contact-card invitation | **CẦN SỬA NHỎ TRƯỚC** | Click phải qua `gated_click` (R6-3); `LockConflict` (R6-5) |
| 6 Runner core | **CẦN SỬA NHỎ TRƯỚC** | R6-3, R6-4 (quy tắc đếm), R6-8 (`confirm_contacts` thành bước + test) |
| 7 App integration | **CẦN SỬA NHỎ TRƯỚC** | R6-1 bắt buộc; adapter không guard lần hai (R6-3) |
| 8 Live verification | **BỊ CHẶN** | Cần Phase 7; quest-only phải chạy trước phase-10 (R6-6); mỗi lần mời/chạy thật phải được chủ dự án đồng ý |
| 9 Import/export (tuỳ chọn) | **SẴN SÀNG ak-cook** (khi 2, 7 xong) | — |
| 10 Legacy seam | **BỊ CHẶN** | Chờ chủ dự án sửa `挑选代理人` (Pick agent)/`点击邀约` (Click invite) và merge main; nên bổ sung Files/Verification (R6-8) |

Thứ tự giao việc cho Dev:

1. Xong và nghiệm thu Phase 1. Trong lúc đó, sửa văn bản R6-2…R6-5.
2. Phase 2.
3. Phase 3 ‖ Phase 5 song song.
4. Phase 4.
5. Phase 6. Trong lúc làm Phase 6, sửa R6-1.
6. Phase 7.
7. Phase 8 phần quest-only. Phase 9 có thể chạy song song nếu chủ dự án muốn.
8. Phase 10 và Phase 8 phần một-lượt-đủ, sau khi main được merge.

## (f) Câu hỏi cho chủ dự án

1. `awaiting_done`: được phép trong lượt vừa làm và một lượt sau, rồi dừng `possible_prior_invite` từ lượt thứ hai sau đó (R6-4), hay dừng ngay ở lượt kế tiếp?
2. Lượt `quest_dry_run`/`quest_perception_probe` không được tính vào số lượt: đồng ý không?
3. Sau một lần dừng C/D, plugin kết thúc mà không đóng giao diện Knock Knock, để nguyên màn cho anh xem (R6-1): đồng ý không?
4. Phần quest-only của Phase 8 phải chạy live trước khi làm phase-10 (R6-6): đồng ý không?

## Status

`DONE_WITH_CONCERNS`

Concerns: chỉ đọc kế hoạch, mã và fixture của Dev, không chạy test mới, không chạm game. R6-1 dựa trên việc đọc `finish()` (`app.py:1370-1400`) và mô tả `同行-确认` (Companion-confirm); chưa chạy thử chuỗi node.
