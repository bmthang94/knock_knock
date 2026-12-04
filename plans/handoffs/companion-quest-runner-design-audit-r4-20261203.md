# Review lần 4: tính nhất quán văn bản sau r3

Bạn đã audit r1, r2, r3 (`plans/reports/audit-...-design.md`, `-r2.md`, `-r3.md`). Kế hoạch đã được sửa lần ba. Người sửa báo cáo rằng ở cuối lượt làm 'vá bằng các đoạn tập trung thay vì viết lại toàn bộ tài liệu', nên rủi ro chính bây giờ là mâu thuẫn văn bản giữa các phase. Hãy REVIEW chỉ đọc, tập trung vào nhất quán, và cho phán quyết cuối trước khi chủ dự án duyệt `ak-cook`.

## Đối tượng

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/`: `plan.md`, `phase-01` ... `phase-09` (phase-09 là phase con tuỳ chọn nhập/xuất hồ sơ), `CHANGES-after-audit.md` (bảng R1/R2/R3; đừng tin, hãy kiểm trong chính file phase).

## Thay đổi từ r3 (đều do chủ dự án/lead quyết)

- N20–N28 bắt buộc (bảng `resume_decision` theo loại intent; `runlog_unwritable` fail-closed; duyệt hàng từ trên xuống, `card_title`, `already_completed`/`no_pending_card`/`max_quests_reached`; validator stdlib không `jsonschema` + các chốt nhập file; dry-run kiểm trước cổng; chuẩn hóa `NavResult.status`, `pulse_blocked`/`focus_exhausted`; định nghĩa `main_done`; `QuestSource`; `deny_click` có `ClickExpectation`).
- Thoát đồng hành mà không thấy toast Trust ⇒ ghi `pending_verify` (không `completed`), chỉ `completed` khi lần đọc danh bạ sau thấy `[已办]` (Done) đúng tiêu đề.
- Hồ sơ nhập chỉ chạy khi trong `quest_character_ids` VÀ `quest_allow_imported=True` (mặc định False).
- Nhập/xuất hồ sơ tách thành phase-09 tuỳ chọn (4h, không chặn v1). Lõi v1 = 51h.
- Tiêu chí xong của lượt (mới, chủ dự án): dọn lời mời hết hạn bằng luồng có sẵn → gửi lời mời (3/ngày, tạo thẻ `[待办]` (To-do)) → quest runner → đọc danh bạ xác nhận cả 3 thẻ `[已办]`; thẻ không hồ sơ → `skipped_no_profile`.
- Khóa pending theo `(character_id, event_id)` (event_id từ tiêu đề thẻ), gỡ khi `[已办]` hoặc hết hạn đã dọn (`closed_expired`); thẻ cùng tiêu đề lại `[待办]` mà khóa cũ còn mở ⇒ `possible_prior_invite`. Không khóa theo ngày.
- Danh sách dài hơn một màn: chưa biết; cuộn chưa kiểm chứng trên macOS ⇒ `list_scroll_unverified`.
- Phần mới `Luồng dọn lời mời hết hạn` (plan.md): nối node `同行-` (Companion-) sau dọn/mời hiện có.

## Việc phải làm

1. Kiểm N20–N28 và N5/N12/N13/N18 (r3 'sửa một phần'): `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT` với file:dòng.
2. KIỂM TRA NHẤT QUÁN CHÉO (trọng tâm): đọc từng file từ đầu đến cuối và liệt kê mọi mâu thuẫn, câu đã lỗi thời, tham chiếu sai. Gợi ý: (a) `completed` vs `pending_verify` ở plan.md, phase-06, phase-07, bảng lỗi, resume table, phase-08; (b) quy tắc khóa (gỡ khi `[已办]` hoặc `closed_expired`) so với `event_id`/`QuestProgressStore` ở phase-02, hành vi `possible_prior_invite` ở phase-05/06, và nơi nào còn nói 'đóng chỉ khi `[已办]`' hay 'xóa tay file'; (c) thứ tự dọn → mời → quest → xác nhận so với thứ tự node ở phase-07 và phase-05 (ai gọi dọn hạn? ai gọi luồng mời có sẵn?); (d) mã lý do: mọi mã dùng trong phase đều có trong bảng lỗi plan.md/`quest/errors.py` và có nhóm A/A′/B/C/D; ngược lại bảng không có mã mồ côi; (e) dependency/số phase sau khi thêm phase-09 và tách 6/7 (frontmatter, plan.md bảng Phases, CHANGES, handoff); effort cộng đúng 51h lõi (+4h phase-09); (f) tên file/hàm (`quest/errors.py`, `runlog.py`, `dialogue_runner.py`, `profile_loader.py`, `QuestSource`, `ClickExpectation`, v.v.) cùng một tên ở mọi nơi nhắc tới và có phase 'sở hữu' tạo ra nó; (g) `trust_seen`/`自由同行` (Free companion) không còn chỗ cần `trust_seen` để thoát; (h) dry-run/`quest_perception_probe` phase-07 vs phase-08; (i) 'Open questions' không còn câu đã chốt; 'Làm khi triển khai' không chứa việc bắt buộc.
3. Mỗi phát hiện: vị trí file:dòng, trích dẫn hai đoạn mâu thuẫn, hậu quả với agent triển khai, và văn bản sửa đề xuất áp dụng nguyên văn.
4. Khả thi thực thi: một agent ak-cook đọc kế hoạch có đoán gì không? Phase nào quá lớn? Ba lượt sửa vá có để lại đoạn nào khó đọc/khó tuân theo không (đề xuất gộp)?
5. Chạy chỉ đọc: `ak plan validate plans/261203-1212-companion-quest-runner`.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r4.md`. Không sửa kế hoạch/mã/báo cáo cũ. KHÔNG chạm game. Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng.

## Đầu ra

(a) Phán quyết `GO` / `GO_WITH_CHANGES` / `NO_GO` + tối đa 10 dòng lý do. (b) Bảng N20–N28/N5/N12/N13/N18 theo trạng thái. (c) Phát hiện mới `BLOCKER/HIGH/MEDIUM/LOW` (kèm văn bản sửa). (d) Thay đổi tối thiểu bắt buộc trước `ak-cook` (nếu `GO`: 'không có'). (e) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo qua `orca orchestration` nếu được; nếu bị từ chối, chỉ cần nêu đường dẫn báo cáo.
