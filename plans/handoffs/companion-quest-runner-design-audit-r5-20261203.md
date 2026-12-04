# Review lần 5: kiểm tra cuối trước `ak-cook`

Bạn đã audit r1–r4 (`plans/reports/audit-...-design.md`, `-r2.md`, `-r3.md`, `-r4.md`). Kế hoạch đã được sửa lần bốn (chọn phương án A cho C1). Người sửa tự báo vẫn còn rủi ro nhất quán vì sửa bằng cách vá. Hãy REVIEW chỉ đọc và cho phán quyết cuối: có thể giao `ak-cook` chưa, cho phase nào.

## Đối tượng

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/`: `plan.md`, `phase-01` ... `phase-09`, `CHANGES-after-audit.md` (đừng tin bảng, hãy kiểm trong chính file).

## Quyết định mới từ r4 (do chủ dự án quyết)

- C1 = phương án A (một lượt liền). Khi `quest_runner_enabled` bật: luồng cũ chạy nguyên trạng (`Transport`, dọn hạn, mời, đọc `剩余邀约` (Remaining invitations)), rồi thay đường vào `结束` (End) bằng `转同行` (To companion) → `同行-运行` (Companion-run) → `同行-确认` (Companion-confirm) → `结束`. Quest-only (vào thẳng khi đã có thẻ `[待办]` (To-do)) là nhánh tạm có chủ đích để kiểm chứng trước khi ghép nối.
- Việc ghép nối thật với luồng cũ làm SAU (khi chủ dự án sửa luồng mời cũ thiếu click xác nhận chọn nhân vật và merge main). Phase 7 chỉ làm hai node mới, cờ, cổng, test chuỗi node bằng giả lập, và chừa 'seam'.
- Log luôn-ghi-nhẹ cho luồng mời cũ (`flow=legacy_invite|quest`).
- Cờ UI v1: chỉ `quest_runner_enabled` hiện trong cửa sổ cài đặt; các cờ khác chỉ trong file cấu hình.
- Trust chỉ là bằng chứng phụ; `trust_candidate` đã bỏ.
- Khóa: `INVITE_UNCONFIRMED → IN_PROGRESS → COMPLETED | PENDING_VERIFY → CLOSED_DONE | CLOSED_EXPIRED`; `awaiting_done` vs `possible_prior_invite`.

## Việc phải làm

1. Kiểm C1–C11 và r4 (b): `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT` với file:dòng.
2. Đọc TỪNG file từ đầu đến cuối và liệt kê mâu thuẫn còn lại; đặc biệt: (a) nhánh quest-only tạm vs quy tắc 'không Transport' vs luồng một-lượt-đủ: có kịch bản nào agent triển khai hiểu nhầm, có test ngăn nhánh tạm sống lâu không; (b) khóa (`awaiting_done`/`possible_prior_invite`/`closed_expired`) nhất quán giữa plan.md, phase-02 (API `QuestProgressStore`), phase-05, phase-06, resume table, bảng lỗi; (c) mã lý do ↔ bảng lỗi ↔ phase phát ra mã (kể cả các mã mới `closed_expired`, `awaiting_done`, `list_truncated`, `list_scroll_unverified`, `runlog_unwritable`); (d) dependency/effort: lõi 53h cộng đúng, phase-09 `[2,7]`, bảng Phases, frontmatter; (e) tên file/hàm/trường dùng thống nhất và mỗi thứ có một phase sở hữu tạo ra; (f) ghi log luồng cũ (`flow=legacy_invite`): phase nào sở hữu, có nguy cơ đổi hành vi luồng cũ/phá `test_trust_baseline_equiv`; (g) Phase 8 quest-only vs một-lượt-đủ và tiêu chí xong; (h) 'Open questions' chỉ còn câu thật sự chưa chốt.
3. Mỗi phát hiện: file:dòng, trích dẫn hai đoạn mâu thuẫn, hậu quả với agent triển khai, văn bản sửa đề xuất áp dụng nguyên văn.
4. KẾT LUẬN THỰC THI: với mỗi phase 1–9 nói rõ `SẴN SÀNG ak-cook` / `CẦN SỬA NHỎ TRƯỚC` / `BỊ CHẶN` và vì sao; đề xuất thứ tự giao việc (phase nào giao trước, phase nào song song).
5. Chạy chỉ đọc: `ak plan validate plans/261203-1212-companion-quest-runner`.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r5.md`. Không sửa kế hoạch/mã/báo cáo cũ. KHÔNG chạm game. Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng.

## Đầu ra

(a) Phán quyết `GO` / `GO_WITH_CHANGES` / `NO_GO` + tối đa 10 dòng lý do. (b) Bảng C1–C11 theo trạng thái. (c) Phát hiện mới `BLOCKER/HIGH/MEDIUM/LOW` (kèm văn bản sửa). (d) Thay đổi tối thiểu bắt buộc trước `ak-cook` (nếu `GO`: 'không có'). (e) Bảng sẵn sàng theo phase (mục 4). (f) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo qua `orca orchestration` nếu được; nếu bị từ chối, chỉ cần nêu đường dẫn báo cáo.
