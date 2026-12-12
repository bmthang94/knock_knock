# Review lần 4: nhất quán văn bản sau r3 (`plans/261203-1212-companion-quest-runner/`)

Ngày 2026-12-03, review độc lập, chỉ đọc. Tôi không chạm game và không sửa kế hoạch, mã hay các báo cáo trước. File duy nhất được ghi là báo cáo này.

Đã kiểm:

- `ak plan validate plans/261203-1212-companion-quest-runner` → `[OK] ... is a valid plan directory`.
- Effort trong frontmatter: lõi 3+4+7+13+10+6+4+4 = **51h**; phase-09 4h (tổng 55h). Đúng như mô tả.
- Đối chiếu mã: `app.py:953` (`Transport(self.ctx, '录像店', '房间')` (Video store, Room) ở node khởi đầu), `app.py:1033-1070` (node `清理过期邀约` (Clear expired invitations)), `app.py:745` (`_clear_expired_invites() -> int`, chỉ trả số lượng), `app.py:1081, 1291, 1701` (luồng mời có sẵn đọc `_read_remain`, tức `剩余邀约` (Remaining invitations)).
- Lần review này chỉ đọc kế hoạch và mã. Không chạy `pytest` vì không có mã mới; baseline r3 là 591 passed.

## (a) Phán quyết

**`GO_WITH_CHANGES`**. Phase 1–5 làm được ngay. Phase 6 cần sửa văn bản trước. Phase 7–8 bị chặn cho tới khi chủ dự án chốt thứ tự node.

1. N20, N21, N23, N24, N28, N5, N12, N18 đã sửa đúng. N22, N25, N26, N27 mới sửa một phần. N13 còn lại là việc không chặn.
2. Có một BLOCKER (C1) ở Phase 7. Kế hoạch đòi cùng lúc hai thứ không thể đồng thời: (i) chuyển sang quest ngay ở node khởi đầu, **trước** `Transport` (phase-07:33), và (ii) chạy quest **sau** luồng dọn/mời có sẵn (plan.md:129, :137; phase-05:30-32; phase-07:51-53). Luồng mời có sẵn chính là luồng gọi `Transport` (`app.py:953`) và đọc `剩余邀约` (Remaining invitations) (`app.py:1081`). Agent triển khai không thể làm theo cả hai.
3. Có hai lỗi HIGH về trạng thái hoàn thành. C2: `completed` mâu thuẫn với `pending_verify` ở 5 chỗ. C3: quy tắc gỡ khóa mâu thuẫn ở 6 chỗ (chỉ `[已办]` (Done) hoặc xóa tay, hay thêm cả `closed_expired`). `already_completed` còn chặn vĩnh viễn một thẻ cùng tiêu đề xuất hiện lại, trái với lý do "không khóa theo ngày". Ngoài ra, hàm dọn hạn có sẵn không cho biết thẻ nào đã bị dọn.
4. Các lần vá theo kiểu nối thêm đã để lại cấu trúc khó theo dõi. Phase 6 có bước 13–16 dán sau bước 12, chồng lên bước 6, 7, 8, 10. Phase 7 có mục "Thứ tự node" nằm sau Success Criteria. Phase 5 có mục "Luồng dọn hết hạn" không có bước làm và không có test. Plan.md có mục "Làm khi triển khai" chứa cả những việc đã xong. Nên gộp lại (C10).
5. Sau khi sửa C1–C5 thì `ak-cook` không còn phải đoán chỗ nào. Riêng C1 cần chủ dự án chọn phương án.

## (b) Trạng thái các mục r3

| Mục | Trạng thái | Vị trí | Ghi chú |
|---|---|---|---|
| N20 | ĐÃ SỬA ĐÚNG | phase-06:42 | Có đủ 6 loại và dòng hỏng. Riêng (6) ghi "hoàn tất", không nói `completed` hay `pending_verify` (xem C2) |
| N21 | ĐÃ SỬA ĐÚNG | phase-06:43; plan.md:60 | — |
| N22 | SỬA MỘT PHẦN | phase-06:44 | Đã có duyệt từ trên xuống, ánh xạ `card_title`, `no_pending_card`/`max_quests_reached`. Còn: `possible_prior_invite` "chỉ cho thẻ đó, không dừng cả lượt" trái với nhóm C (C4). `already_completed` chặn vĩnh viễn (C3) |
| N23 | ĐÃ SỬA ĐÚNG | phase-02:29; phase-09:16-18 | — |
| N24 | ĐÃ SỬA ĐÚNG | phase-07:31; phase-08:31 | — |
| N25 | SỬA MỘT PHẦN | plan.md:60, :62 | Đã thêm mã. Còn mã mồ côi và mã thiếu (C5) |
| N26 | SỬA MỘT PHẦN | phase-06:45 | Định nghĩa `main_done` đúng, nhưng mâu thuẫn với phase-06:34, :57 và plan.md:120 (C2) |
| N27 | SỬA MỘT PHẦN | phase-02:29 đúng; phase-02:18 sai | phase-02:18: "Chỉ import từ đó khi cần (`QuestSource`, `ContactName`, `OcrItem`)", trong khi `QuestSource` không nằm trong `trust/` (C6) |
| N28 | ĐÃ SỬA ĐÚNG | phase-07:29 | Câu bị đảo trật tự (C11) |
| N5 | ĐÃ SỬA ĐÚNG | phase-04:36, :38-40 | Còn sót cú pháp `blocked(reason='level_mismatch')` (:41) và `blocked('no_net_progress')` (:38), lệch với tên status ở :36 (C5) |
| N12 | ĐÃ SỬA ĐÚNG | phase-07:31; phase-08:29, :31 | — |
| N13 | SỬA MỘT PHẦN (chấp nhận) | plan.md:68, :75 | Ghi trùng hai lần (C9) |
| N18 | ĐÃ SỬA ĐÚNG | — | — |

## (c) Phát hiện mới (nhất quán chéo)

| # | Mức | Vị trí | Hai đoạn mâu thuẫn | Hậu quả | Sửa đề xuất (áp dụng nguyên văn) |
|---|---|---|---|---|---|
| C1 | BLOCKER (Phase 7–8) | phase-07:33 vs phase-07:51-53, plan.md:129, :137, phase-05:30-32; plan.md:39, :46 | phase-07:33: "Chuyển hướng ở `transport_to_video_store` **trước** `Transport` khi `quest_runner_enabled` bật". phase-07:53: "Quest nằm sau luồng dọn hết hạn và gửi lời mời có sẵn, trước xác nhận danh bạ cuối". Luồng có sẵn bắt đầu bằng `Transport` (`app.py:953`) và đọc `剩余邀约` (Remaining invitations) (`app.py:1081`), trong khi plan.md:39 ghi "Plugin v1 không đọc/không chặn theo bộ đếm" và plan.md:46 ghi "quest runner KHÔNG gọi `Transport`". Node "xác nhận danh bạ cuối" không có phase nào tạo | Không thể làm đồng thời cả hai; agent sẽ chọn bừa. Phase 8 không biết lượt đầy đủ trông thế nào | Chủ dự án chọn **A** hoặc **B**, rồi thay văn bản ở 5 chỗ trên. **A (một lượt, theo tiêu chí mới)**: "Khi `quest_runner_enabled` bật, luồng có sẵn chạy nguyên trạng từ `传送到录像店` (Teleport to Video store) qua `清理过期邀约` (Clear expired invitations) và mời (vẫn `Transport`, vẫn đọc `剩余邀约` (Remaining invitations); quyết định 9/16 chỉ áp dụng cho gói `quest/`). Mọi status hiện đi vào `结束` (End) được thay, chỉ khi cờ bật, bằng status `转同行` (To companion) đi tới `同行-运行` (Companion-run) → `同行-确认` (Companion-confirm: mở danh bạ, chỉ đọc, đối chiếu `[已办]` (Done)) → `结束` (End). Không xóa cạnh cũ (giữ `test_trust_baseline_equiv`). Phase 7 effort 4h → 6h; thêm test chuỗi node khi cờ bật." **B (hai lượt)**: "Quest mode bỏ qua luồng có sẵn (giữ phase-07:33). Lượt đầy đủ = chạy app với cờ tắt (dọn + mời), rồi chạy lại với cờ bật (quest + `同行-确认` (Companion-confirm)). Xóa câu 'nằm sau node dọn/mời' ở plan.md:137, phase-05:32, phase-07:53; sửa plan.md:129 thành quy trình hai lượt." |
| C2 | HIGH | plan.md:120; phase-06:34, :42(6), :45, :57; phase-02:30 | phase-06:34: "Phase 6 chỉ ghi `mark_completed` đúng một lần sau `EXIT`". phase-06:45: "Nếu không thấy toast Trust: ghi `pending_verify` ...; chỉ chuyển `completed` khi lần đọc danh bạ sau thấy `[已办]` (Done)". API `QuestProgressStore` (phase-02:30) không có `pending_verify` hay `closed_expired` | Agent viết `mark_completed` ngay sau thoát (theo :34) hoặc viết hàm không có trong hợp đồng | Thay phase-06:34 bằng: "Sau `EXIT`: thấy toast ⇒ `mark_completed`; không thấy ⇒ `mark_pending_verify` + cảnh báo `trust_not_observed`. Lần đọc danh bạ sau thấy `[已办]` (Done) đúng tiêu đề ⇒ `close_done` (từ `COMPLETED` hoặc `PENDING_VERIFY`)." Thay phase-02:30 API bằng: "`pending()`, `mark_pending()`, `mark_in_progress()`, `mark_completed()`, `mark_pending_verify()`, `close_done(card_title)`, `close_expired(character_id, event_id)`, `checkpoint()`; trạng thái `INVITE_UNCONFIRMED → IN_PROGRESS → COMPLETED \| PENDING_VERIFY → CLOSED_DONE \| CLOSED_EXPIRED`." Sửa plan.md:120 và phase-06:57 thành "ghi `completed` hoặc `pending_verify` đúng một lần". phase-06:42(6) "hoàn tất" ⇒ "theo quy tắc sau `EXIT` ở bước 6". Thêm vào Verification phase-06: test `pending_verify → CLOSED_DONE`, `CLOSED_EXPIRED`, `already_completed`, `no_pending_card`, `max_quests_reached` |
| C3 | HIGH | plan.md:38, :43, :133; phase-06:34, :44; phase-07:35; phase-02:27 | plan.md:38/:43: "Chỉ người dùng xóa tay ... hoặc quan sát `[已办]` (Done) ... mới đóng được". plan.md:133: thêm "(b) ... `closed_expired`" và "KHÔNG khóa theo ngày vì cùng một thẻ có thể xuất hiện lại". phase-06:44: "`[待办]` (To-do) đã có `completed` ⇒ bỏ qua `already_completed`", nên thẻ xuất hiện lại sẽ bị bỏ qua vĩnh viễn. phase-02:27: `event_id` "không suy ra từ OCR"; plan.md:133: "`event_id` suy từ tiêu đề thẻ". `_clear_expired_invites` chỉ trả số lượng (`app.py:745`, `:1055`), nên không biết thẻ nào hết hạn | Ba cách hiểu về gỡ khóa; khóa không thể đóng bằng `closed_expired` vì không biết thẻ nào; thẻ lặp lại bị bỏ qua mãi | Thay plan.md:38 và :43 bằng: "Khóa theo quy tắc ở mục 'Khóa pending và hết hạn'." Thay phase-06:44 phần `already_completed`: "`[待办]` (To-do) mà bản ghi đang `COMPLETED`/`PENDING_VERIFY` (chưa `CLOSED_*`) ⇒ `awaiting_done`, bỏ qua thẻ này; bản ghi đã `CLOSED_*` ⇒ đây là lần mới, được làm." Thêm vào plan.md:133: "`event_id` là hằng trong hồ sơ; hàng → hồ sơ bằng `card_title`. `closed_expired` chỉ được ghi khi chính quest (không phải `_clear_expired_invites`) đọc được hàng có dấu hết hạn **kèm tên/tiêu đề** trước khi dọn. Nếu luồng có sẵn đã dọn mà không biết thẻ nào thì khóa vẫn mở, người chơi theo hướng dẫn `possible_prior_invite`." |
| C4 | MEDIUM | phase-06:44 vs plan.md:60; phase-05:40 | phase-06:44: "pending chưa completed ⇒ `possible_prior_invite` chỉ cho thẻ đó, không dừng cả lượt". plan.md:60 xếp `possible_prior_invite` vào nhóm C (dừng, không input) | Một mã mang hai hành vi | Thêm mã `awaiting_done` vào hàng Kết quả/cảnh báo (bỏ qua thẻ, không dừng). Giữ `possible_prior_invite` cho `INVITE_UNCONFIRMED`/`IN_PROGRESS` = nhóm C, dừng lượt. Sửa phase-06:44 theo C3 |
| C5 | MEDIUM | plan.md:60, :62, :72, :143; phase-04:38, :41; phase-05 | `list_scroll_unverified` chỉ có trong plan.md, không phase nào phát ra. `list_truncated` (plan.md:72) và `closed_expired`, `awaiting_done` không có trong bảng. phase-04:41 `blocked(reason='level_mismatch')` và :38 `blocked('no_net_progress')` lệch với tập status ở :36 | Test AST phase-02:38 không bắt được mã mồ côi nếu phase không dùng; agent không biết ai phát ra mã cuộn | Thêm vào hàng Kết quả/cảnh báo: `closed_expired`, `awaiting_done`, `list_truncated`. Thêm phase-05 bước 1: "Chỉ đọc hàng trên màn đầu; cần cuộn mà chưa có helper đã kiểm chứng ⇒ ghi `list_truncated`; nếu thẻ của nhiệm vụ đang chạy nằm ngoài màn ⇒ `STOP('list_scroll_unverified')`." Sửa phase-04:41 thành "trả `level_mismatch`" và :38 thành "⇒ `no_net_progress`" |
| C6 | MEDIUM | phase-02:18 vs :29 | :18 "Chỉ import từ đó khi cần (`QuestSource`, ...)"; :29 "`QuestSource(str, Enum)` trong `quest/profiles.py`, không import `Source` của trust" | Agent tìm `QuestSource` trong `trust/` | Thay :18: "Chỉ import từ `trust/` khi cần (`ContactName`, `OcrItem`); `QuestSource` định nghĩa trong `quest/profiles.py`." |
| C7 | MEDIUM | plan.md:69, :92-103; phase-09:6 | Phase 9 không có trong bảng Phases và dòng thứ tự; nằm ở "Làm khi triển khai". Dependency `[2]` nhưng cần `quest_allow_imported` (tạo ở phase-07:30) | Agent hoặc bỏ qua Phase 9, hoặc làm trước khi có cờ | Thêm vào bảng Phases: "`9 \| [Profile import/export (optional)](./phase-09-profile-import-export.md) \| Pending (tuỳ chọn)`"; thêm vào dòng thứ tự: "9 (tuỳ chọn, cần 2 và 7)"; đổi phase-09 `dependencies: [2, 7]`; xóa plan.md:69 |
| C8 | MEDIUM | plan.md:129 vs phase-08:30, :50 | Tiêu chí lượt mới: dọn → mời (3/ngày) → quest → xác nhận cả 3 thẻ `[已办]` (Done). Phase 8 chỉ yêu cầu "có hàng `[待办]` (To-do)" và "một nhân vật chạy hết". Mời thật tốn lượt trong ngày, và theo `AGENTS.local.md` phải hỏi trước | Tiêu chí của chủ dự án không được kiểm live | Thêm phase-08 bước 4a (sau khi chốt C1): "Một lượt đầy đủ theo tiêu chí lượt chạy (dọn → mời → quest → `同行-确认` (Companion-confirm)), chỉ chạy khi chủ dự án đồng ý tiêu lượt mời trong ngày; ghi số thẻ `[已办]` (Done)/`skipped_no_profile`/`awaiting_done`." Thêm Success Criteria tương ứng |
| C9 | LOW | plan.md:66-80, :141, :148-149 | Mục "Làm khi triển khai" có N11, N15–N19 đã áp dụng xong (:74-80). N13 ghi trùng (:68, :75). N31 trùng phase-07:53. Open question `trust_candidate` (:141) đã lỗi thời vì Trust không còn là điều kiện thoát. Audit log thiếu hoặc thừa ngoặc | Khó đọc; dễ hiểu nhầm là việc còn mở | Giữ lại chỉ N13 còn lại, N30, N32; xóa :74-80 và :71. Đổi :141 thành "Toast Trust chỉ là bằng chứng ghi log (đã chốt)", hoặc xóa. Sửa ngoặc ở :148-149 |
| C10 | LOW | phase-06:41-45; phase-07:50-53; phase-05:30-32 | Bước 13–16 của phase-06 được dán sau một dòng trống, chồng lên bước 6 (tiến trình), 7 (vòng), 8 (resume), 10 (runlog). Mục "Thứ tự node" của phase-07 nằm sau Success Criteria. Mục "Luồng dọn hết hạn" của phase-05 không có bước, file hay test | Agent làm theo bước 6 rồi gặp bước 16 trái ngược | Gộp bước 13 vào 10, 14 vào 10, 15 vào 7, 16 vào 4/6 (theo C2/C3). Chuyển "Thứ tự node" vào bước 6 của phase-07 (theo C1). Ở phase-05, hoặc thêm bước "gọi `clear_expired` có sẵn qua callback" kèm test, hoặc chuyển mục này sang phase-07 |
| C11 | LOW | phase-07:29; phase-06:36 | phase-07:29: "...không xét chữ thoại trước mọi click; có fixture..." (đọc thành "không xét ... trước mọi click"). phase-06:36: "kiểm danh tính/checkpoint" | Hiểu sai phạm vi kiểm | phase-07:29: "Trước mọi click, adapter gọi `deny_click(frame, expect)`; từ khóa tiêu hao chỉ xét trong vùng hộp xác nhận/thẻ, không xét chữ thoại." phase-06:36: "kiểm checkpoint **và** tên trong hộp thoát (phase-05 bước 7) rồi thoát" |

### Nhất quán theo các gợi ý (a)–(i) của handoff

- (a) `completed`/`pending_verify`: mâu thuẫn (C2).
- (b) Gỡ khóa: mâu thuẫn (C3, C4).
- (c) Thứ tự dọn → mời → quest → xác nhận: mâu thuẫn (C1). Không có ai gọi dọn hạn hay luồng mời trong Phase 5/6; node xác nhận cuối không có phase nào tạo.
- (d) Mã lý do: C4, C5.
- (e) Phase/dependency: C7. Effort đúng.
- (f) Tên file/hàm: nhất quán (`errors.py`, `runlog.py`, `dialogue_runner.py`, `profile_loader.py`, `ClickExpectation`), trừ `QuestSource` (C6).
- (g) `trust_seen`: không còn chỗ nào lấy nó làm điều kiện thoát. Câu ở plan.md:141 đã lỗi thời (C9).
- (h) Dry-run/perception: nhất quán (phase-07:31, phase-08:29, :31).
- (i) Open questions và "Làm khi triển khai": C9.

### Khả thi thực thi

- Phase 1–5: làm được, không phải đoán.
- Phase 6 (6h): 16 bước, gồm runner, dialogue runner, runlog, resume 6 loại, vòng nhiều nhiệm vụ, máy trạng thái tiến trình. Đây là phase lớn nhất tính theo số quy tắc. Sau khi gộp theo C10 thì làm được, nhưng 6h là thấp (suy luận từ khối lượng, không đo).
- Phase 7 (4h): không đủ nếu chọn phương án A của C1.

## (d) Thay đổi tối thiểu bắt buộc

Trước Phase 6:

1. C2: thống nhất `completed`/`pending_verify` và API `QuestProgressStore` (sửa phase-02:30 trước khi Phase 2 viết `progress.py`).
2. C3 + C4: một quy tắc gỡ khóa duy nhất; thêm `awaiting_done`; làm rõ `event_id` và `closed_expired`.
3. C5, C6: mã mồ côi/thiếu và câu import `QuestSource`.

Mục 1 và 3 nên sửa trước khi bắt đầu Phase 2, vì Phase 2 tạo `progress.py` và `errors.py`.

Trước Phase 7:

4. C1: chủ dự án chọn A hoặc B; sửa 5 vị trí đã nêu.
5. C7: đưa Phase 9 vào bảng Phases và sửa dependency.

Khuyến nghị (không chặn): C8, C9, C10, C11.

## (e) Câu hỏi cho chủ dự án

1. C1: một lượt liền (A: luồng có sẵn vẫn `Transport` và đọc `剩余邀约` (Remaining invitations), rồi mới tới quest) hay hai lượt (B: cờ tắt để dọn/mời, rồi cờ bật để làm quest)?
2. Luồng mời có sẵn (`挑选代理人` (Pick agent) → `点击邀约` (Click invite) → ...) có đang chạy được trên PlayCover không? Phương án A phụ thuộc vào điều này; trong các báo cáo đã đọc, tôi không thấy bằng chứng nó chạy được.
3. Khi luồng dọn có sẵn xóa một lời mời hết hạn mà không biết là thẻ nào, có chấp nhận để khóa vẫn mở và người chơi tự xử lý theo hướng dẫn `possible_prior_invite` không?
4. Open question `trust_candidate` (plan.md:141) còn cần nữa không, khi Trust đã không còn là điều kiện thoát?

## Status

`DONE_WITH_CONCERNS`

Concerns: chỉ đọc kế hoạch và mã, không chạy test mới, không chạm game. Chưa kiểm chứng luồng mời có sẵn có chạy được trên PlayCover hay không (câu hỏi e2).
