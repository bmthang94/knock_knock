# Phase 3–4 Ben Trust — nghiệm thu offline

**Status: BLOCKED ở nghiệm thu live.** Plugin đã nối mục Lịch Quảng trường vào nút dịch chuyển của game. Từ world, plugin xác nhận sạp báo và tracker đúng tuyến hoặc dấu đã đứng trước Ben. Khi có nhãn và nút tương tác sẵn sàng, plugin bấm một lần và xác minh vào đúng hội thoại. Giữa sạp báo và Ben hiện vẫn cần người chơi đi bộ.

Hội thoại Quảng trường có bốn lựa chọn và hai thẻ nền đen. Replay offline kiểm đủ 42 thao tác từ mở đầu đến kết thúc. Plugin chỉ ghi hoàn tất sau câu cuối, banner `信赖度大幅提升` có avatar Ben và hai lần đọc world cho thấy tracker không còn. Kiểm tra lại bằng mô hình OCR PP-OCRv6 của OD trên 14 ảnh PlayCover đã che UID cho kết quả khớp tại các mốc chính. [Ảnh và nhật ký live](verification-261203-1135-ben-lumina-live.md)

Bộ kiểm thử đầy đủ đạt 590 ca, với 5 cảnh báo thu thập `TestContext`. Sau khi bổ sung ca hai lượt không có ngày giờ được ghi riêng, nhóm test mục tiêu đạt 185 ca. Kiểm tra gói plugin ở chế độ strict và `git diff --check` đều đạt. AgentKit báo worktree chưa đăng ký khi ghi journal qua CLI. Checkpoint đã lưu trực tiếp trong worktree. [Nhật ký bàn giao](../journals/2026-12-03-ben-trust-replay-quang-truong.md)

Khóa cục bộ được tạo khi plugin chứng kiến một mở đầu mới. Checkpoint đã xác nhận cho phép nối lại giữa thoại. Khi gián đoạn lúc game chưa xác nhận cú bấm, plugin ngừng thay vì thử lại. Hai lượt cùng sự kiện có thể hiện cùng nội dung thoại nếu người chơi thao tác xen giữa, nên ảnh thoại chưa thay thế định danh cuộc hẹn của game.

## Còn mở

- Hôm nay đã hết lượt Ben. Khi có một mục Trust mới, bàn giao ở trang `日程` với mục đó đang chọn. Nếu là nhân vật khác, thu phản hồi của game khi dùng máy bay, bảng `前往` và chỉ dẫn `[点击]前往任务目标`. Dữ liệu đó chỉ kiểm chứng cơ chế dẫn đường chung.
- Cần lần Run riêng cho Ben trong GUI OD cô lập. Xác minh đúng SHA của plugin, mở chế độ mục tiêu Ben và tắt chế độ học cùng kiểm tra đồng hồ. Profile cô lập hiện bật chế độ học. Cần quyền dùng máy trước khi khởi động lại hoặc chạy GUI. [Hướng dẫn GUI cô lập](../../.od-test/README.md)
- Phản hồi trước giờ hẹn hoặc màn xác nhận ngay sau `前往` vẫn thiếu mẫu live. Trạng thái không xác minh được dừng với `appointment_arrival_unverified`. [Phase 3](../261202-2151-ben-trust-post-schedule/phase-03-map-to-ben.md) · [Phase 4](../261202-2151-ben-trust-post-schedule/phase-04-encounter-completion.md)
