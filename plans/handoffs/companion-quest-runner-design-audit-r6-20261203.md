# Review lần 6: kiểm tra sau r5

Bạn đã audit r1–r5 (`plans/reports/audit-...-design.md`, `-r2.md` ... `-r5.md`). Kế hoạch đã được sửa lần năm (R5-1…R5-9 và quyết định chủ dự án). Người sửa tự báo vẫn là sửa bằng vá. Hãy REVIEW chỉ đọc và cho phán quyết cuối: có thể giao `ak-cook` tiếp Phase 2 trở đi chưa.

## Bối cảnh hiện tại

- Dev (phiên khác) ĐANG làm Phase 1 trong cùng worktree: sẽ xuất hiện `tests/fixtures/quest/`, `plans/reports/verification-*-quest-phase1.md`, các báo cáo khảo sát được sao chép vào `plans/reports/`, và thay đổi `docs/gameplay/knock-knock.md`. Đừng đụng tới chúng và đừng coi chúng là bằng chứng của thiết kế đã chấp nhận; nếu Phase 1 đã xong khi bạn đọc, có thể xem nhưng chỉ để nhận xét mức phù hợp của phase-01.
- Thay đổi r5: quest-only tạm (điểm vào = dòng đầu `transport_to_video_store`, test `test_quest_only_entry_removed_when_seam_wired`); tách writer quest (`quest_runs/`, fail-closed, resume chỉ đọc `flow=quest`) và legacy (`legacy_runs/`, best-effort); cột 'Phát ra ở' + bảng phụ mã lý do + test hai chiều; `quest/guard.py` (`CONSUME_KEYWORDS`, `ClickExpectation`, `deny_click` trả mã và dừng); API khóa (`state()`, `LockState`, `mark_in_progress`, `run_id`, `awaiting_done` một lượt, `CLOSED_EXPIRED` là `reserved`); `confirm_contacts` thuần; luật trùng `card_title` ở Phase 2; `RunResult`/`RunSummary` trong `quest/runlog.py`; phase-10 (`phase-10-legacy-seam.md`, blocked, 4h, log legacy + nối seam sau khi merge main); `TODO-next-live-session.md`.
- Chủ dự án chốt: log luồng mời cũ làm ở phase-10 sau merge main; `quest_runner_enabled=True` trước phase-10 = quest-only; `awaiting_done` một lượt; `closed_expired` TODO; ảnh hộp mời Nangong Yu TODO.

## Việc phải làm

1. Kiểm R5-1…R5-9 và r5(b) 'một phần' (C1, C3, C10): `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT` kèm file:dòng.
2. Đọc TỪNG file đầu đến cuối, liệt kê mâu thuẫn còn lại, trọng tâm: (a) bảng mã lý do ↔ phase phát ra ↔ `errors.py` ↔ test hai chiều (có mã nào nằm ở bảng phụ mà bảng chính thiếu nhóm? mã nào 'reserved' mà vẫn được phát?); (b) khóa: trạng thái/API ở phase-02, nơi gọi ở phase-05/06/07, `awaiting_done` đếm theo `run_id`, `confirm_contacts`/`同行-确认` đóng `COMPLETED` và `PENDING_VERIFY`, resume fail-closed; (c) quest-only vs một-lượt-đủ vs seam: điểm vào, status chuỗi node (`同行模式` (Companion mode), `转同行` (To companion), `同行-运行`, `同行-确认`), cạnh vào `结束` (End) ở `app.py` (kiểm số dòng/cạnh phase-10 nêu có khớp mã thật không), test chặn nhánh tạm; (d) `deny_click` và `ClickExpectation` ở guard/phase-05/06/07 (ai gọi, ai sở hữu, cổng click); (e) dependency/effort: 53h lõi, +4h phase-09, +4h phase-10, bảng Phases ở plan.md, frontmatter từng phase, thứ tự giao việc; (f) mỗi tên file/hàm/mã có đúng một phase sở hữu; (g) 'Open questions' chỉ còn câu chưa chốt; TODO live đầy đủ; (h) phase-01 hiện hành có còn khớp việc Dev đang làm không (đọc phase-01 và nêu mâu thuẫn nếu có, không sửa).
3. Mỗi phát hiện: file:dòng, trích hai đoạn mâu thuẫn, hậu quả với agent triển khai, văn bản sửa đề xuất áp dụng nguyên văn.
4. Bảng sẵn sàng theo phase 1–10: `SẴN SÀNG ak-cook` / `CẦN SỬA NHỎ TRƯỚC` / `BỊ CHẶN` + lý do, và thứ tự giao việc cho Dev.
5. Chạy chỉ đọc: `ak plan validate plans/261203-1212-companion-quest-runner`.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r6.md`. Không sửa kế hoạch/mã/báo cáo cũ/file của Dev. KHÔNG chạm game. Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng.

## Đầu ra

(a) Phán quyết `GO` / `GO_WITH_CHANGES` / `NO_GO` + tối đa 10 dòng lý do. (b) Bảng R5-1…R5-9 theo trạng thái. (c) Phát hiện mới `BLOCKER/HIGH/MEDIUM/LOW` (kèm văn bản sửa). (d) Thay đổi tối thiểu bắt buộc trước khi giao Phase 2 (nếu `GO`: 'không có'). (e) Bảng sẵn sàng theo phase. (f) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo qua `orca orchestration` nếu được; nếu bị từ chối, chỉ cần nêu đường dẫn báo cáo.
