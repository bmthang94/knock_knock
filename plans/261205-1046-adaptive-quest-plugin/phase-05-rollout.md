---
phase: 5
title: "Đối soát kết quả và kiểm chứng thực máy"
status: pending
dependencies: [1, 2, 3, 4]
---
# Khi nào được ghi hoàn thành

| Luồng | Bằng chứng cần | Nếu thiếu |
|---|---|---|
| Thẻ Type B | Cùng nhân vật + tiêu đề, trước đó `[待办]` (Pending), sau đó `[已办]` (Done) trên MESSAGE. Giữ quy trình thoát đã kiểm: phần chính xong, free companion ổn định, đúng bảng, đúng vùng nút và tên trong xác nhận, trở lại world ổn định | Lưu pending_verify và chỉ đọc lại. Một hàng Busy ở CONTACTS hay scan thiếu không đóng khóa |
| Type A | Đúng mục đã đặt, đúng buổi/NPC; đối chiếu dấu kết thúc trên mục lịch hoặc thẻ nếu có, với world sau chặng cuối. Thu dữ liệu dương/âm để định nghĩa dấu kết thúc theo luồng | Tracker đổi/mất, lịch hết hạn hoặc trả về world chỉ ghi nhận chuyển trạng thái |
| Lên hạng | Khớp nhân vật và nhiệm vụ; ghi hạng/biểu tượng trước và sau cùng màn kết thúc hay trạng thái phần thưởng mới mở của đúng hạng | Vòng đầy trước đó và tracker thay đổi giữa chặng chỉ là gợi ý. Không tự nhận thưởng |
| Trust ngẫu nhiên trên bản đồ | Ghép chân dung, NPC, địa điểm và trạng thái trước/sau một encounter thủ công; đánh giá xem có tín hiệu hoàn thành riêng nào đọc được lặp lại | Giữ kết quả chưa xác minh; không suy từ việc chân dung biến mất |

- [ ] Ghi riêng kết thúc thao tác, hoàn thành nhiệm vụ và mức Trust/toast. Với Type B, log cũ có thể ghi completed theo toast hoặc pending_verify. Giữ lịch sử, ghi thêm kết quả đối soát và nguồn; không sửa ngược log cũ. Khi thẻ lặp lại ngày sau, dùng lần xuất hiện pending mới làm đầu phiên, không dùng Done cũ.
- [ ] Ghi ý định và khóa trước hành động gây hiệu ứng (mời, bắt đầu thẻ, chọn buổi, chọn đáp án, dịch chuyển, thoát). Khi khởi động lại, đọc màn hiện tại, đối chiếu khóa nhân vật/thẻ và ack. Nếu biết hành động đã hoàn tất thì tiến tới bước kế; nếu mơ hồ thì chỉ quan sát hoặc dừng. Không tự phát lại input chưa ack. Chặn cả worker thứ hai và nhánh legacy gửi mời ngoài chính sách.
- [ ] Chủ dự án hoặc người được giao thu ảnh trước/sau đã che ở từng biên, bộ đếm trước mở thẻ, ngay trước/sau xác nhận, khi về world và sau khi đọc MESSAGE. Giữ chung run ID, thời điểm, cùng tài khoản, nguồn thẻ, mọi input xen giữa và lần đăng nhập/đổi ngày. Đối chiếu Nangong với Remiel. Không tạo lời mời chỉ để đo. Nếu bộ đếm chưa đọc được hoặc việc mở thẻ có thể tiêu lượt mà chủ chưa chấp thuận, dừng trước xác nhận.
- [ ] Trình tự thử sau khi được phép: replay hồi quy Remiel, dry-run chỉ quan sát một thẻ chưa có hồ sơ, live có người giám sát với thẻ đó, rồi mở riêng từng đường vào mới. Đóng băng fixture và bộ hồ sơ trước khi chọn thẻ giữ lại. Chạy thử ngắt chủ đích trước/sau một input có hệ quả, kể cả sau gửi nhưng trước ghi ack. Nếu bộ đếm lệch, danh tính mơ hồ hoặc input lặp thì tắt nhánh thích nghi, giữ log/lock, quay về xử lý đã duyệt sau đối soát.

**Nghiệm thu phát hành.** Công bố theo từng họ nhiệm vụ: số thẻ đã thử/đã xác minh xong, dừng an toàn, sai nhận diện, can thiệp, thay đổi lượt, thời gian theo chặng và bằng chứng đầu/cuối. Thử nhận diện một thẻ của nhân vật chưa có trong kho và hai thẻ của cùng người. Phải có ít nhất một thẻ giữ lại chạy từ đầu đến dấu hoàn tất bằng plugin mà không thêm JSON riêng trước run. Thẻ cần người chơi chọn thay chỉ tính hoàn tất có trợ giúp. Mỗi họ chỉ bật sau khi có ca live của chính họ và ca âm replay. Dừng an toàn đạt tiêu chí an toàn; vẫn ghi phần chưa tự động hóa.
