# Review lần 7: kiểm tra các bản sửa R6 và ngân sách context

Ngày 2026-12-03, review độc lập, chỉ đọc. Tôi không chạm game, không sửa kế hoạch, mã, báo cáo cũ hay file của Dev. File duy nhất được ghi là báo cáo này.

Đã kiểm:

- `ak plan validate plans/261203-1212-companion-quest-runner` → `[OK] ... is a valid plan directory`.
- Effort và dependency không đổi so với r6: lõi 53h, phase-09 4h, phase-10 4h; khớp `plan.md:181`.
- Skill `ak-handoff` có thật (`~/.agents/skills/ak-handoff`).
- Không còn cụm "ghi checkpoint" theo nghĩa cũ (`rg "ghi checkpoint"` rỗng).
- Đối chiếu mã thật: `app.py:782` (`_in_knock_knock`), `:927-929` (decorator và `transport_to_video_store`), `:940` (`_clock_mode()`), `:953` (`Transport(...)`), `:1358-1368` (11 cạnh vào `结束` (End)), `:1370-1400` (`finish()`), `:1973-1977` (`_trust_base_dir()`).
- Đối chiếu fixture của Phase 1 (`tests/fixtures/quest/`): `ocr/lucia/` có `contacts.json` và `dlg16.json`. **Không có** `ocr/lucia/lp3_chính_pre_analyze.json`, **không có** thư mục `ocr/evidence_c/`. Chuỗi mét chỉ xuất hiện trong `ocr/nangong/owner_back.json`.
- `knock_knock_mac/quest/` và các `plans/reports/phase-0N-contract.md` chưa tồn tại (Dev đang làm Phase 2). Không chạy `pytest`.

## (a) Phán quyết

**`GO_WITH_CHANGES`**. Chưa giao Phase 6/7 ngay được. Lý do thứ nhất: phụ thuộc 3, 4, 5 chưa xong. Lý do thứ hai: còn 4 sửa văn bản ở mục (d), đều nhỏ.

1. R6-2, R6-3, R6-5, R6-6, R6-8 đã sửa đúng. R6-1 và R6-4 mới sửa một phần. R6-7 sai: đường dẫn fixture mới ở phase-03 không tồn tại. R6-9 được chấp nhận để nguyên.
2. **R7-1, an toàn:** phase-07 bước 5 đã có `同行-停止` (Companion-stop), định tuyến theo status và test không gửi input. Nhưng ba chỗ khác vẫn mô tả chuỗi cũ "→ `同行-确认` (Companion-confirm) → `结束` (End)" mà không có nhánh dừng: plan.md:63, phase-07:46 (bước 7, cùng phase) và phase-10:22 (seam sau merge).
3. **R7-2:** `run_seq` có trường dữ liệu nhưng không có hàm tăng và không có nơi gọi. plan.md:87 vẫn dùng câu cũ "đếm theo `run_id`, từ lượt thứ hai trở đi".
4. **R7-4:** các mục "Context: đọc / không đọc" còn sai hoặc thiếu ở 4 phase. phase-02 dẫn tới "phase-01 contract", file này không tồn tại. phase-07 chỉ cho đọc `app.py:929-940`, trong khi `Transport` nằm ở dòng 953 và adapter cần `:782`, `:1973-1977`.
5. Ngân sách context nhất quán: 400k là giới hạn cứng, handoff bằng `ak-handoff` ở khoảng 300k. Ngưỡng "cân nhắc tách 250k" cần định nghĩa rõ hơn (R7-5). Khuyến nghị tách sẵn Phase 6 thành 6a/6b; Phase 4 giữ một phase.

## (b) Trạng thái R6-1…R6-9

| Mục | Trạng thái | Vị trí | Ghi chú |
|---|---|---|---|
| R6-1 | SỬA MỘT PHẦN | phase-07:42, :56 đúng; plan.md:63, phase-07:46, phase-10:22 còn chuỗi cũ | Xem R7-1 |
| R6-2 | ĐÃ SỬA ĐÚNG | phase-02:44 | Có `PENDING_EMITTERS`, quét `quest/**` và `app.py`, `reserved` gồm `closed_expired` (+`imported_profile` nếu chưa làm Phase 9), AST `close_expired(`. Phase 8 kiểm dict rỗng là làm được |
| R6-3 | ĐÃ SỬA ĐÚNG | phase-02:43; phase-05:37, :40; phase-06:36; phase-07:36 | Thiếu một test AST để ép quy tắc (R7-7) |
| R6-4 | SỬA MỘT PHẦN | phase-02:35, phase-06:42 đúng; plan.md:87 lỗi thời; thiếu hàm tăng `run_seq` | Xem R7-2 |
| R6-5 | ĐÃ SỬA ĐÚNG | phase-02:28, :35, :51; phase-05:40 | — |
| R6-6 | ĐÃ SỬA ĐÚNG | plan.md:181 | — |
| R6-7 | SAI | phase-03:37; phase-02:41 | Xem R7-3 |
| R6-8 | ĐÃ SỬA ĐÚNG | phase-06:59; plan.md:98; phase-10 Files/Verification | — |
| R6-9 | CHẤP NHẬN (không đổi) | phase-02:5 (4h) | Quyết định của chủ dự án/lead |

## (c) Phát hiện mới

| # | Mức | Vị trí | Hai đoạn mâu thuẫn / bằng chứng | Hậu quả | Sửa đề xuất (áp dụng nguyên văn) |
|---|---|---|---|---|---|
| R7-1 | MEDIUM (an toàn) | plan.md:63; phase-07:46; phase-10:22 vs phase-07:42 | phase-07:42: "Mọi mã nhóm C/D ... ⇒ node `同行-停止` (Companion-stop) ... không gọi `结束` (End)". phase-07:46 (bước 7) và plan.md:63: "trả status `同行模式` (Companion mode) → `同行-运行` → `同行-确认` → `结束` (Companion-run → Companion-confirm → End)". phase-10:22: seam "→ `同行-运行` → `同行-确认` → `结束`", không có nhánh dừng | Agent Phase 7 làm theo bước 7 nguyên văn; agent Phase 10 nối seam mà không có nhánh dừng, nên sau một lần dừng C/D trong chế độ một-lượt-đủ vẫn click | Ở cả ba chỗ, thay chuỗi bằng: "`同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), theo phase-07 bước 5". Thêm vào phase-10 Verification: "`test_quest_stop_chain_sends_no_input` chạy lại trên đồ thị thật sau khi nối seam" |
| R7-2 | MEDIUM | phase-02:35; phase-06:42; plan.md:87 | phase-02:35: "`run_seq: int`, tăng 1 mỗi khi một lượt **thật** ... đọc xong danh bạ lần đầu", nhưng danh sách hàm của store không có hàm tăng và không phase nào nói ai gọi. plan.md:87 vẫn ghi "đếm theo `run_id`; từ lượt thứ hai trở đi", trong khi phase-06:42 đã là `≤ 1`/`≥ 2` | Store của Dev (đang làm Phase 2) có thể thiếu API; Phase 5 và 6 có thể cùng tăng, làm đếm đôi | Thêm vào phase-02:35: "`begin_real_run(run_id) -> int`: tăng và ghi nguyên tử `run_seq`, trả giá trị mới; gọi đúng một lần mỗi lượt." Thêm vào phase-06 bước 7: "Runner gọi `begin_real_run` ngay sau lần đọc danh bạ đầu tiên của lượt, trừ khi `quest_dry_run`/`quest_perception_probe`; `invite.py` và `confirm_contacts` không gọi." Thay plan.md:87 phần đếm bằng: "`run_seq - set_seq ≤ 1` ⇒ `awaiting_done`; `≥ 2` ⇒ `possible_prior_invite` (mặc định chờ xác nhận, plan.md:46)". **Báo Dev ngay vì Phase 2 đang làm** |
| R7-3 | MEDIUM | phase-03:37; phase-02:41; `tests/fixtures/quest/ocr/` | phase-03:37 dẫn `tests/fixtures/quest/ocr/lucia/lp3_chính_pre_analyze.json` (`22.6m`) và `tests/fixtures/quest/ocr/evidence_c/c2p1_chính_post_analyze.json` (`4.2m`). Cả hai **không tồn tại**: Phase 1 chỉ chép crop minimap của `lp3`/`c2p1` (MANIFEST:202, :211-212), không chép JSON OCR. Chuỗi mét duy nhất trong `ocr/` là ở `ocr/nangong/owner_back.json`. phase-02:41 vẫn ghi tên nguồn `contacts_analyze.json`, còn fixture thật là `ocr/lucia/contacts.json` | Phase 3 không có fixture cho `offscreen_indicator`; agent sẽ phải đọc `.od-test/` hoặc tự bịa chuỗi | Thay phase-03:37 phần fixture bằng: "fixture: `tests/fixtures/quest/ocr/nangong/owner_back.json` (chuỗi mét thật). Nếu cần thêm ca `22.6m`/`4.2m`, Phase 3 được chép (chỉ JSON, đã lọc vùng UID như MANIFEST) `.od-test/nav_proto/evidence_lucia/lp3_chính_pre_analyze.json` và `.od-test/nav_proto/evidence_c/c2p1_chính_post_analyze.json` vào `tests/fixtures/quest/ocr/{lucia,nangong}/` và ghi vào MANIFEST." Thay `contacts_analyze.json` ở phase-02:41 bằng `ocr/lucia/contacts.json` |
| R7-4 | MEDIUM | phase-02:22; phase-05:24; phase-06:23; phase-07:23; plan.md:37 (`encounter_runner.py:99-212`) | phase-02:22: "Đọc: ... `phase-01` contract", nhưng không có `plans/reports/phase-01-contract.md`: Phase 1 xong trước khi có quy tắc 5 (plan.md:148) và chỉ có `verification-261203-2323-quest-phase1.md`. phase-07:23: "`app.py` chỉ khoảng 929–940 và 1358–1400", trong khi bước 7 phải đặt nhánh trước `Transport` (`app.py:953`), decorator nằm ở `:927`, adapter nối `_in_knock_knock` (`:782`), store dùng `_trust_base_dir()` (`:1973-1977`). phase-06:23 không cho đọc `trust/encounter_runner.py`, dù quyết định 7 bắt theo mẫu `:99-212`. phase-05:24 cho đọc "khoảng dòng dọn hạn" (không dùng ở Phase 5) nhưng không có `docs/gameplay/knock-knock.md`, nơi Phase 1 ghi tọa độ `...` và `确认` (Confirm) | Worker hoặc vi phạm danh sách cấm để đọc thêm, hoặc đoán vị trí chèn và tọa độ | phase-02:22: thay "`phase-01` contract" bằng "`plans/reports/verification-261203-2323-quest-phase1.md` + `tests/fixtures/quest/MANIFEST.md` (Phase 1 không có file contract)"; thêm `trust/lumina.py` quanh dòng 206. phase-05:24: thay "khoảng dòng dọn hạn trong `app.py` khi cần" bằng "`docs/gameplay/knock-knock.md` (tọa độ đã đo); không đọc `app.py`". phase-06:23: thêm "`trust/encounter_runner.py:99-212`". phase-07:23: thay khoảng dòng bằng "`app.py:782-800`, `:920-975`, `:1358-1400`, `:1973-1977` và các dòng tìm được bằng `rg -n 'touch_drag_hold\|def _click' knock_knock_mac/app.py`; `tests/conftest.py`" |
| R7-5 | LOW | plan.md:142-149, :156, :158; phase-04:31; phase-06:25 | Có ba ngưỡng: 250k ("cân nhắc tách"), 300k (handoff), 400k (giới hạn). Quy tắc 6 viết "vượt ngân sách" mà không nói là ngưỡng nào | Worker không biết lúc nào phải dừng | Thay plan.md:149 bằng: "Ngân sách của một phase = cận trên ước tính ở bảng. Quá cận trên nhưng dưới 300k: ghi cảnh báo trong contract và tiếp tục. Tới 300k: dừng, `ak-handoff`, đề xuất tách. 400k là giới hạn cứng." |
| R7-6 | LOW | plan.md:46, :129, :183, :213-217; `TODO-next-live-session.md` | plan.md:46 ghi 4 mặc định "chờ chủ dự án xác nhận", nhưng Open questions (:215) không liệt kê chúng. Kích thước fixture ghi 48 MB ở :129 và 58 MB ở :183. plan.md:183 nêu "toast Lucia chỉ có OCR", nhưng TODO live không có mục chụp lại | Câu hỏi chờ chốt có thể bị quên; số liệu tự mâu thuẫn | Thêm vào Open questions 4 dòng tương ứng quyết định 17. Thống nhất kích thước theo báo cáo Phase 1. Thêm vào TODO live: "**Ảnh toast Lucia** `信赖度大幅提升` (Trust greatly increased) — hiện chỉ có OCR; Phase: 2, 6, 8" |
| R7-7 | LOW | phase-06:36; phase-07:36, :42 | Quy tắc "không gọi `ports.click` trực tiếp" chưa có test ép buộc. Câu "không screenshot-click" (phase-07:42) khó hiểu | Dễ có chỗ click lọt guard trong lần sửa sau | Thêm vào phase-06 Verification: "test AST: không có `ports.click(` trong `knock_knock_mac/quest/**` ngoài `guard.py`". Sửa phase-07:42 thành "không click, không joystick" |

### Theo các gợi ý (a)–(i) của handoff

- (a) Chuỗi status: `同行模式` (Companion mode) cho quest-only, `转同行` (To companion) cho seam, và `同行-停止` (Companion-stop) đã có. Ba chỗ còn chuỗi cũ (R7-1). Số dòng và số cạnh ở phase-10 khớp `app.py`.
- (b) Mã lý do: nhất quán. Mã chỉ phát ở Phase 9 được xử lý bằng `reserved`. Phase 10 không phát mã mới.
- (c) Khóa: `LockConflict`, `ProgressUnreadable`, `close_done`, `confirm_contacts` và resume đã nhất quán. Còn thiếu hàm và nơi tăng `run_seq` (R7-2).
- (d) `gated_click`: thống nhất ở Phase 2/5/6/7 (R7-7 là phần thêm).
- (e) Effort và dependency: đúng.
- (f) Context: R7-4, R7-5.
- (g) Phase sở hữu: `tests/test_quest_errors.py` do Phase 2 tạo, Phase 4–8 chỉ xóa mã khỏi `PENDING_EMITTERS`, đúng như phase-02:44.
- (h) Open questions và "Làm khi triển khai": R7-6.
- (i) TODO live: thiếu mục ảnh toast Lucia (R7-6).

## (d) Thay đổi tối thiểu bắt buộc

- **Gửi Dev ngay (Phase 2 đang làm):** R7-2 phần API `begin_real_run`; R7-3 phần `ocr/lucia/contacts.json`.
- **Trước Phase 3:** R7-3 (đường dẫn fixture `offscreen_indicator`).
- **Trước Phase 5:** R7-4 dòng phase-05.
- **Trước Phase 6:** R7-2 (nơi gọi, plan.md:87); R7-4 (`encounter_runner.py`).
- **Trước Phase 7:** R7-1; R7-4 (khoảng dòng `app.py`).
- **Không chặn:** R7-5, R7-6, R7-7.

## (e) Bảng sẵn sàng theo phase

| Phase | Trạng thái | Lý do |
|---|---|---|
| 1 | Xong (Dev) | `verification-261203-2323-quest-phase1.md`; tôi không review báo cáo này |
| 2 | Dev đang làm | phase-02 khớp các quyết định; cần bổ sung `begin_real_run` (R7-2) và tên fixture (R7-3) trước khi đóng phase |
| 3 | **CẦN SỬA NHỎ TRƯỚC** | Đường dẫn fixture sai (R7-3); sửa xong là giao được ngay khi Phase 2 xong |
| 4 | **SẴN SÀNG ak-cook** (khi 2, 3 xong) | Không cần tách trước: một module chính và CSV nhỏ; dùng quy tắc handoff 300k |
| 5 | **CẦN SỬA NHỎ TRƯỚC** | Dòng Context (R7-4); song song được với Phase 3 |
| 6 | **CẦN SỬA NHỎ TRƯỚC** | R7-2, R7-4. Khuyến nghị **tách sẵn**: 6a = bước 1–9 và 13 (máy trạng thái, `dialogue_runner`, vòng nhiều nhiệm vụ, `confirm_contacts`); 6b = bước 10–12 (writer runlog, bảng `resume_decision`, test ngắt). Lý do: 13 bước, 3 module, 3 file test, nhiều nhóm test độc lập (suy luận từ khối lượng, không đo) |
| 7 | **CẦN SỬA NHỎ TRƯỚC** | R7-1, R7-4. Giao được ngay khi Phase 6 xong |
| 8 | **BỊ CHẶN** | Cần Phase 7; chạy live cần chủ dự án đồng ý; 4 mặc định ở plan.md:46 chưa xác nhận |
| 9 | **SẴN SÀNG ak-cook** (khi 2, 7 xong) | — |
| 10 | **BỊ CHẶN** | Chờ chủ dự án sửa luồng mời và merge main; cần thêm nhánh dừng (R7-1) |

Thứ tự giao việc:

1. Phase 2 (đang làm; bổ sung R7-2 và R7-3).
2. Phase 3 ‖ Phase 5.
3. Phase 4.
4. Phase 6a, rồi Phase 6b.
5. Phase 7.
6. Phase 8 phần quest-only, có thể song song với Phase 9.
7. Phase 10 và Phase 8 phần một-lượt-đủ.

## (f) Câu hỏi cho chủ dự án

1. Xác nhận 4 mặc định ở plan.md:46: `awaiting_done` `≤ 1`/`≥ 2`; lượt dry-run/probe không tính; sau dừng C/D để nguyên Knock Knock; Phase 8 quest-only chạy trước phase-10.
2. Đồng ý tách Phase 6 thành 6a/6b trước khi giao không?
3. Cho phép gửi bổ sung `begin_real_run` cho Dev ngay trong lúc Phase 2 đang làm không?

## Status

`DONE_WITH_CONCERNS`

Concerns: chỉ đọc kế hoạch, mã và fixture Phase 1, không chạy test, không chạm game. Khuyến nghị tách Phase 6 và mức ngân sách là suy luận từ khối lượng, chưa đo trên worker thật.
