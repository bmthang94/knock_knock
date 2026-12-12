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
| Lên hạng | Khớp nhân vật và nhiệm vụ lịch với banner `信赖度等阶提升` (Trust rank increased). Đối soát riêng hàng đúng hạng trong `信赖奖励` (Trust rewards), popup sau khi nhận và `已领取` (Claimed) khi đọc được | Vòng đầy hoặc hàng thưởng cũ một mình không chốt nhiệm vụ. Nếu nhãn sau cuộn chưa đọc được, giữ trạng thái nhận thưởng chưa xác minh; runner riêng dừng khi nhãn sai và giới hạn ba lần nhận |
| Trust ngẫu nhiên trên bản đồ | Ghép chân dung, NPC, địa điểm và trạng thái trước/sau một encounter thủ công; đánh giá xem có tín hiệu hoàn thành riêng nào đọc được lặp lại | Giữ kết quả chưa xác minh; không suy từ việc chân dung biến mất |

- [ ] Với Nangong Type B, phân biệt `信赖度提升` (Trust increased) trong hội thoại và `信赖度大幅提升` (Trust greatly increased) ở free_walk với banner lên hạng. Cả hai toast đã thấy trong OCR của OD, JSONL ghi cờ tổng hợp và không có sự kiện riêng cho khung bật cờ. Dùng MESSAGE Done của đúng thẻ để đối soát. Thử riêng resume từ khóa exit sau khung đen, kiểm không gửi lại xác nhận trước khi chốt trạng thái.
- [ ] Mốc kiểm live kế tiếp của runner Trust là nhiệm vụ Remiel `[信赖]过去的过去` ([Trust] The Past of the Past). Sau bản sửa port, người được giao chạy có giám sát để kiểm xung joystick đầu tiên có ack, tiếp cận đúng NPC, tương tác một lần, hộp skip đúng tiêu đề, banner và hàng thưởng đúng hạng. Thu ảnh khi gặp nhiều mục lịch, qua ngày, thiếu hộp skip hoặc nhãn thưởng sau cuộn. Bố cục Nangong/Lucia còn cần mẫu độc lập.
- [ ] Ghi riêng kết thúc thao tác, hoàn thành nhiệm vụ và mức Trust/toast. Với Type B, log cũ có thể ghi completed theo toast hoặc pending_verify. Giữ lịch sử, ghi thêm kết quả đối soát và nguồn; không sửa ngược log cũ. Khi thẻ lặp lại ngày sau, dùng lần xuất hiện pending mới làm đầu phiên, không dùng Done cũ.
- [ ] Ghi ý định và khóa trước hành động gây hiệu ứng (mời, bắt đầu thẻ, chọn buổi, chọn đáp án, dịch chuyển, thoát). Khi khởi động lại, đọc màn hiện tại, đối chiếu khóa nhân vật/thẻ và ack. Nếu biết hành động đã hoàn tất thì tiến tới bước kế; nếu mơ hồ thì chỉ quan sát hoặc dừng. Không tự phát lại input chưa ack. Chặn cả worker thứ hai và nhánh legacy gửi mời ngoài chính sách.
- [ ] Chủ dự án hoặc người được giao thu ảnh trước/sau đã che ở từng biên, bộ đếm trước mở thẻ, ngay trước/sau xác nhận, khi về world và sau khi đọc MESSAGE. Giữ chung run ID, thời điểm, cùng tài khoản, nguồn thẻ, mọi input xen giữa và lần đăng nhập/đổi ngày. Đối chiếu Nangong với Remiel. Không tạo lời mời chỉ để đo. Nếu bộ đếm chưa đọc được hoặc việc mở thẻ có thể tiêu lượt mà chủ chưa chấp thuận, dừng trước xác nhận.
- [ ] Trình tự thử sau khi được phép: replay hồi quy Remiel, dry-run chỉ quan sát một thẻ chưa có hồ sơ, live có người giám sát với thẻ đó, rồi mở riêng từng đường vào mới. Đóng băng fixture và bộ hồ sơ trước khi chọn thẻ giữ lại. Chạy thử ngắt chủ đích trước/sau một input có hệ quả, kể cả sau gửi nhưng trước ghi ack. Nếu bộ đếm lệch, danh tính mơ hồ hoặc input lặp thì tắt nhánh thích nghi, giữ log/lock, quay về xử lý đã duyệt sau đối soát.

**Nghiệm thu phát hành.** Công bố theo từng họ nhiệm vụ: số thẻ đã thử/đã xác minh xong, dừng an toàn, sai nhận diện, can thiệp, thay đổi lượt, thời gian theo chặng và bằng chứng đầu/cuối. Thử nhận diện một thẻ của nhân vật chưa có trong kho và hai thẻ của cùng người. Phải có ít nhất một thẻ giữ lại chạy từ đầu đến dấu hoàn tất bằng plugin mà không thêm JSON riêng trước run. Thẻ cần người chơi chọn thay chỉ tính hoàn tất có trợ giúp. Mỗi họ chỉ bật sau khi có ca live của chính họ và ca âm replay. Dừng an toàn đạt tiêu chí an toàn; vẫn ghi phần chưa tự động hóa.
