# Review lần 7: kiểm tra các bản sửa R6 và ngân sách context

Bạn đã audit r1–r6 (`plans/reports/audit-...-design.md`, `-r2.md` ... `-r6.md`). Kế hoạch đã được sửa lần sáu (R6-1…R6-9, quyết định r6(f), mục 'Ngân sách context', mục 'Context: đọc / không đọc' ở phase-02…10). Người sửa báo họ chỉ quét tìm mâu thuẫn, không review từng file. Hãy REVIEW chỉ đọc và cho phán quyết: có thể giao Phase 6 và 7 cho Dev chưa (Phase 2 đang được Dev làm).

## Bối cảnh

- Dev (phiên khác) ĐANG làm Phase 2: sẽ xuất hiện `knock_knock_mac/quest/`, `tests/test_quest_*.py`, `plans/reports/phase-02-contract.md`, `plans/reports/verification-*-quest-phase2.md`. ĐỪNG sửa chúng; nếu đã có khi bạn đọc, có thể xem chỉ để nhận xét mức khớp của phase-02 và của các mục 'Context' (không phải để review mã).
- Phase 1 Dev đã xong (`plans/reports/verification-261203-2323-quest-phase1.md`; fixture ở `tests/fixtures/quest/`; `MANIFEST.md`).
- Chủ dự án chốt: log luồng cũ ở phase-10 sau merge main; `quest_runner_enabled=True` trước phase-10 = quest-only; quy tắc `ak-handoff` khi worker vượt khoảng 300k token; mỗi phase một worker; 4 mặc định r6(f) vẫn 'chờ xác nhận'.

## Việc phải làm

1. Kiểm R6-1…R6-9 theo r6(b)/(c): `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT` kèm file:dòng. Đặc biệt R6-1 (`同行-停止` (Companion-stop), định tuyến theo status, test không gửi input), R6-2 (`PENDING_EMITTERS`, quét `app.py`, AST `close_expired`), R6-3 (`gated_click`, adapter không guard lần hai), R6-4 (`run_seq`/`set_seq`, quy tắc ≤1/≥2), R6-5.
2. Đọc TỪNG file đầu đến cuối (không quét), tìm mâu thuẫn còn lại. Trọng tâm: (a) status chuỗi node (`同行模式`, `转同行`, `同行-运行`, `同行-确认`, `同行-停止`) ↔ `结束` (End) ↔ `app.py` ↔ phase-07/phase-10; (b) bảng mã lý do chính/phụ ↔ `PENDING_EMITTERS` ↔ test hai chiều ↔ phase phát ra; mã nào phase xóa khỏi dict ở đúng phase, và Phase 8 'dict rỗng' có khả thi (mã reserved, mã chỉ phát ở phase-09/10?); (c) khóa: API/`LockState`/`run_seq`/`set_seq`/`LockConflict` ↔ nơi gọi phase-05/06/07, `confirm_contacts`, resume; (d) `gated_click` ↔ `ClickExpectation` ↔ `QuestPorts.click` ↔ adapter; (e) dependency, effort (53h lõi, +4h phase-09, +4h phase-10), bảng Phases, frontmatter; (f) mục 'Ngân sách context' và từng mục 'Context: đọc / không đọc': danh sách file có tồn tại không (đường dẫn thật), có file phase cần đọc mà bị cấm (hoặc ngược lại), ước tính hợp lý không, cách giảm khả thi không, quy tắc `ak-handoff` nhất quán ở mọi chỗ (không còn 'ghi checkpoint'); (g) tên file/hàm/mã chỉ một phase sở hữu; (h) 'Open questions' và 'Làm khi triển khai' đúng nội dung; (i) TODO live đầy đủ.
3. Mỗi phát hiện: file:dòng, trích hai đoạn mâu thuẫn, hậu quả với agent triển khai, văn bản sửa đề xuất áp dụng nguyên văn.
4. Bảng sẵn sàng theo phase 1–10: `SẴN SÀNG ak-cook` / `CẦN SỬA NHỎ TRƯỚC` / `BỊ CHẶN` + lý do; nói rõ Phase 3–7 có giao được ngay khi phase trước xong không, và phase nào nên tách đôi trước (4, 6) theo ngân sách context.
5. Chạy chỉ đọc: `ak plan validate plans/261203-1212-companion-quest-runner`.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r7.md`. Không sửa kế hoạch/mã/báo cáo cũ/file của Dev. KHÔNG chạm game. Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng.

## Đầu ra

(a) Phán quyết `GO` / `GO_WITH_CHANGES` / `NO_GO` + tối đa 10 dòng lý do. (b) Bảng R6-1…R6-9 theo trạng thái. (c) Phát hiện mới `BLOCKER/HIGH/MEDIUM/LOW` (kèm văn bản sửa). (d) Thay đổi tối thiểu bắt buộc trước khi giao Phase 6 và 7 (nếu `GO`: 'không có'). (e) Bảng sẵn sàng theo phase. (f) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo qua `orca orchestration` nếu được; nếu bị từ chối, chỉ cần nêu đường dẫn báo cáo.
