# Review lần 2: Companion Quest Runner (sau khi áp dụng audit)

Bạn đã audit lần 1 (`plans/reports/audit-261203-companion-quest-runner-design.md`, phán quyết `GO_WITH_CHANGES`). Kế hoạch đã được sửa theo F1–F27. Hãy REVIEW LẠI, chỉ đọc, và cho phán quyết cuối trước khi chủ dự án duyệt triển khai (`ak-cook`).

## Đối tượng

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/` : `plan.md`, `phase-01` ... `phase-07`, và `CHANGES-after-audit.md` (bảng F# → nơi đã sửa; người sửa là một agent khác, đừng tin bảng này, hãy kiểm từng dòng trong chính các file phase).

## Việc phải làm

1. **Kiểm từng phát hiện F1–F27**: đã được áp dụng ĐÚNG và ĐỦ chưa (đối chiếu với mục (b) và (e) của audit lần 1)? Với mỗi F#: `ĐÃ SỬA ĐÚNG` / `SỬA MỘT PHẦN` / `SAI` / `BỎ SÓT`, kèm file:dòng. Đặc biệt F1 (không bọc `EncounterRunner`; `quest/dialogue_runner.py` giới hạn 80/320/16, test replay 39 click), F2 (khóa pending ghi nguyên tử trước click mời, fail-closed khi file hỏng), F3 (`trust_seen` lưu checkpoint; quy tắc thoát; bảng resume không còn mâu thuẫn), F5+F13 (luồng ARRIVAL … MAIN), F9 (danh sách tái dùng Phase 5), F10 (replay 44 xung CSV thật).
2. **Tìm lỗi MỚI do việc sửa gây ra**: mâu thuẫn giữa các phase/section, tham chiếu dòng/hàm/tệp không tồn tại, phụ thuộc phase sai, tiêu chí xong không kiểm được bằng lệnh, bước bị trùng hoặc để mồ côi (tạo ra file ở phase này nhưng phase khác dùng với tên khác), con số effort không cộng đúng (mục tiêu 51h), frontmatter/CLI plan hỏng (`ak plan validate`).
3. **Mục mới "Phân loại lỗi và trạng thái dừng an toàn"** (plan.md) và bảng mã lý do (`quest/errors.py`): đánh giá bốn nhóm A/B/C/D có đủ, có chồng lấn không, có mã lý do nào còn được dùng trong phase nhưng không có trong bảng (hoặc ngược lại)? Đường nào còn có thể gửi input ở nhóm C/D? Hành vi "để game nguyên chỗ, không tự thoát" có tạo ra trạng thái người chơi bị kẹt không và có lối thoát hướng dẫn rõ không? Kiểm các giới hạn thời gian chờ (loading 90 s, toast 10 s, tracker 15 s, NPC chạy kịch bản 10 s, tổng 45 phút) có nhất quán trong mọi phase.
4. **Các quyết định Q1–Q7** chủ dự án/lead đã chốt (trong plan.md): có hợp lý, có rủi ro nào chưa được nêu?
5. **Khả thi thực thi**: một agent triển khai (Devin, ak-cook) chỉ dựa vào kế hoạch có làm được không? Chỗ nào còn mơ hồ phải đoán (tên hàm, chữ ký, giá trị mặc định, nguồn fixture)? Thứ tự và song song (Phase 3 ‖ 5) có an toàn không? Phase nào quá lớn cần tách?
6. Chạy lại (chỉ đọc): `ak plan validate plans/261203-1212-companion-quest-runner`; có thể chạy `pytest -q tests` baseline nếu cần.

## Ràng buộc

- CHỈ ĐỌC. File duy nhất được ghi: `plans/reports/audit-261203-companion-quest-runner-design-r2.md`. Không sửa kế hoạch/mã/`.od-test/`/báo cáo audit lần 1.
- KHÔNG chạm game (không click/joystick/key, không MCP game, không Computer Use lên game). Không commit/push/reset/stash.
- Tiếng Việt; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc. Chỉ nêu điều có bằng chứng; không khen chung chung.

## Đầu ra

(a) Phán quyết: `GO` / `GO_WITH_CHANGES` / `NO_GO`, kèm tối đa 10 dòng lý do. (b) Bảng F1–F27 theo trạng thái. (c) Phát hiện mới xếp hạng `BLOCKER/HIGH/MEDIUM/LOW`, mỗi dòng có vị trí, bằng chứng, vấn đề, hậu quả, và văn bản sửa đề xuất áp dụng nguyên văn. (d) Danh sách thay đổi tối thiểu bắt buộc trước `ak-cook` (nếu `GO` thì ghi 'không có'). (e) Câu hỏi còn lại cho chủ dự án. Kết thúc bằng `Status`. Khi xong, gửi thông báo cho điều phối viên bằng `orca orchestration` nếu được phép; nếu bị từ chối, chỉ cần nêu đường dẫn báo cáo.
