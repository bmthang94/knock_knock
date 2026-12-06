---
phase: 4
title: "Điều hướng và chuyển chặng"
status: pending
dependencies: [1, 2]
---
# Theo đích qua nhiều chặng

- [ ] Giữ `quest/navigator.py` làm bộ đi cục bộ. Bản đồ nhỏ cố định hướng bắc. Chọn dấu đích sáng, so với dấu mờ và route dots; nếu mơ hồ thì đọc lại có giới hạn. Hướng camera từ vùng vàng dùng để đổi hệ trục joystick. Ước lượng hướng nhân vật từ đầu mũi tên qua nhiều khung và đối chiếu chiều dịch chuyển nền. Mũi tên bị marker che thì trả unknown. Không dùng hướng nhân vật thay camera để ra lệnh khi chưa hiệu chuẩn.
- [ ] Sau mỗi xung, quan sát shift, xu hướng khoảng cách và focus. Khi NPC chạy theo kịch bản, khoảng cách có thể tăng đột ngột (Remiel 7,6 → 21,7 m). Tạm ngừng, tái xác định cùng NPC/tracker/marker rồi tìm lại có giới hạn. Khi hội thoại tự mở, chuyển cho runner kiểm tên người nói. Chỉ tương tác khi có focus đúng NPC, affordance đúng và bằng chứng ổn định; khoảng cách nhỏ một mình không đủ. Không ép NPC luôn ở giữa màn hình.
- [ ] Tách chuyển chặng khỏi đi cục bộ. Cutscene chỉ chờ có timeout. Hàng rào Ben, dịch chuyển sang khu khác, lên cầu thang, đổi tầng cần đầu vào riêng gồm trạng thái nguồn, mục tiêu xác nhận được, thao tác cho phép và hậu điều kiện. Đánh dấu lên tầng là tín hiệu tìm lối, không cam kết có đường thẳng; dấu xuống chưa xác minh. Chưa có mẫu thì yêu cầu người chơi xử lý, ghi lại chặng và nhận lại tracker sau chuyển cảnh. Không bấm tương tác gần nhất.
- [ ] Giữ `nav_blocked_memory` và `nav_camera_face` mặc định tắt. Chỉ thử bộ nhớ khi replay cho thấy kẹt lặp lại tại cùng đoạn dù đã quét góc; giới hạn số hướng/xung/thời gian và xóa nhớ khi chuyển mục tiêu, tầng hoặc vùng. Chỉ thử quay camera khi đã tới gần nhưng không focus; đo lại hướng sau mỗi lần drag, dừng khi không đổi/nhảy 180°. Bật từng cờ một trong phiên được duyệt, đối chiếu cùng cảnh với baseline.

**Nghiệm thu.** Replay cặp dấu, nền vàng, đích chạy, marker mất, đường rẽ sai, hàng rào, marker lên tầng và hội thoại tự mở. Không điều khiển khi mất danh tính/không rõ màn. Mọi vòng có trần, kết thúc bằng đúng lý do trong log. Chủ dự án xác nhận trước khi thử trên game; ghi số xung, số lần kẹt, đọc lại, thời gian và số lần can thiệp cho từng chặng. Chỉ cho phép primitive vượt địa hình đã có cặp trước/sau thành công cùng fixture âm. Có thể tắt riêng từng primitive để trở lại hành vi dừng.
