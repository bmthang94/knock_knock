# Review lần 3: Companion Quest Runner (sau r2 và các quyết định mới của chủ dự án)

Bạn đã audit r1 và r2 (`plans/reports/audit-261203-companion-quest-runner-design.md`, `...-r2.md`). Kế hoạch đã được sửa lần hai. Hãy REVIEW LẠI (chỉ đọc) và cho phán quyết cuối trước khi chủ dự án duyệt `ak-cook`.

## Đối tượng

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/`: `plan.md`, `phase-01` ... `phase-08` (Phase 6 cũ đã tách thành `phase-06-quest-runner-core.md` + `phase-07-app-integration.md`; live là `phase-08`), `CHANGES-after-audit.md` (bảng R1 và R2; người sửa là agent khác, đừng tin bảng, hãy kiểm trong chính các file phase).

## Quyết định MỚI của chủ dự án (không phải lỗi, nhưng hãy đánh giá rủi ro và nhất quán)

1. `自由同行` (Free companion): khi hội thoại đã kết thúc và tracker `自由同行` ổn định 2 frame thì được thoát đồng hành; `trust_seen` không còn là điều kiện thoát (chỉ là bằng chứng ghi log, cảnh báo `trust_not_observed`). Vẫn bắt buộc xác định danh tính bạn đồng hành và hộp thoát khớp tên. Điều này ĐẢO ngược khuyến nghị F3/N3 của bạn: hãy nêu rõ rủi ro còn lại và xem phase 6/7/bảng lỗi đã nhất quán chưa (không còn chỗ nào cần `trust_seen` để thoát hoặc mã `trust_unconfirmed_free_walk`).
2. Bỏ hẳn đọc/chặn theo `剩余邀约` (Remaining invitations): 3 lời mời/ngày là bước GỬI lời mời tạo thẻ `[待办]` (To-do); `开始邀约同行` (Start inviting companion) bắt đầu thẻ đã có (nhiều khả năng không trừ bộ đếm; chưa chứng minh).
3. Hồ sơ nhiệm vụ là JSON có schema, nhập/xuất được (Phase 2; `quest/profile_loader.py`; cấm tọa độ/lệnh/URL; giới hạn kích thước; nguồn `observed|guide|imported|unknown`; `preferred` cho nhiều nhánh). Đánh giá bề mặt tấn công khi nhập file từ người khác và đủ chặt chưa.
4. Chế độ khám phá nhánh Trust cao hoãn v2.
5. Vòng nhiều nhiệm vụ trong một lượt (`max_quests_per_run=3`; thẻ không có hồ sơ → `skipped_no_profile`), runlog ghi-trước (`intent` trước, `result` sau, `resume_decision`, `quest/runlog.py` `summarize`).
6. Knock Knock mở được từ mọi nơi (chủ dự án xác nhận), quest không gọi `Transport`.
7. Tách Phase 6 thành 6 (runner thuần) và 7 (nối app); effort tổng 51h.

## Việc phải làm

1. Kiểm N1–N19 và 8 F 'sửa một phần' của r2: `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT` (file:dòng). Với phần bị quyết định mới thay thế, đánh `THAY THẾ HỢP LỆ` hoặc nêu mâu thuẫn.
2. Tìm lỗi MỚI do vòng sửa này: mâu thuẫn giữa phase, tham chiếu sai (tên file/hàm/mã lý do/phase), phụ thuộc phase sai sau khi tách 6/7 (kể cả `plan.md`, dependency, handoff), tiêu chí xong không kiểm được bằng lệnh, effort không cộng đúng 51h, mã lý do dùng trong phase mà không có trong bảng lỗi (hoặc ngược lại), nhóm A/A′/B/C/D còn chồng lấn, đường nào còn gửi input ở nhóm C/D.
3. Các phần MỚI cần soi kỹ: JSON profile + loader (bảo mật nhập file, tương thích `QuestProfile`, schema có kiểm được bằng test), runlog ghi-trước (fsync, thứ tự `intent`/`result`, logic `resume_decision` có thể chọn sai khi dòng cuối là `intent`?), vòng nhiều nhiệm vụ (khóa pending theo `event_id` giữa các nhiệm vụ; thoát đồng hành rồi đọc danh bạ; điều kiện kết thúc; có thể mời lại nhầm không?), Phase 7 (cờ `quest_runner_enabled`, `config_conflict`, tên node `同行-`, test cũ không đổi).
4. Khả thi thực thi: một agent triển khai (Devin, ak-cook) chỉ dựa vào kế hoạch có làm được không? Chỗ nào còn phải đoán? Thứ tự và song song (Phase 3 ‖ 5) an toàn không? Phase nào quá lớn?
5. Chạy chỉ đọc: `ak plan validate plans/261203-1212-companion-quest-runner`; có thể chạy `pytest -q tests` baseline.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r3.md`. Không sửa kế hoạch/mã/`.od-test/`/báo cáo cũ. KHÔNG chạm game (không click/joystick/key/MCP game/Computer Use lên game). Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng.

## Đầu ra

(a) Phán quyết `GO` / `GO_WITH_CHANGES` / `NO_GO` + tối đa 10 dòng lý do. (b) Bảng N1–N19/F theo trạng thái. (c) Phát hiện mới `BLOCKER/HIGH/MEDIUM/LOW` (vị trí, bằng chứng, vấn đề, hậu quả, văn bản sửa đề xuất áp dụng nguyên văn). (d) Thay đổi tối thiểu bắt buộc trước `ak-cook` (nếu `GO`: 'không có'). (e) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo qua `orca orchestration` cho điều phối viên nếu được; nếu bị từ chối chỉ cần nêu đường dẫn báo cáo.
