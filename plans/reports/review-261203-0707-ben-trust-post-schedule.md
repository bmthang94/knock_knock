# Review Ben Trust sau lịch hẹn

Kiểm tra offline ngày 2026-12-03 theo giờ Việt Nam trên worktree `knock-trust-ben`, `HEAD 5caab7c` cùng các thay đổi chưa commit. Terminal `term_676ef106-34e8-4614-b9c1-cdfb663c92a9` khớp lượt chạy Orca theo lịch. Orca ghi `completed` cho lượt chạy và automation hiện đã tắt. [Plan](../261202-2151-ben-trust-post-schedule/plan.md) · [Báo cáo của phiên hẹn giờ](verification-261203-0133-ben-trust-phase-2-4.md)

## Phát hiện

### P1 · Run gọi Transport trước khi đọc lịch đang mở

Nút khởi đầu `transport_to_video_store` chỉ bỏ qua Transport khi nhận ra cửa sổ knock knock. Trang Lịch là một màn hình khác. Ca đối chứng hiện gọi thẳng `invoke_knock_knock` và `target_check_schedule`, bỏ qua nút khởi đầu. [Nút khởi đầu](../../knock_knock_mac/app.py#L925) · [Nhận diện được gọi ở nút sau](../../knock_knock_mac/app.py#L974) · [Ca đối chứng](../../tests/test_trust_app_target.py#L1618)

Tái hiện bằng OCR fixture của trang Lịch và Transport thay thế ghi lời gọi. Nút đầu gọi `Transport('录像店', '房间')`. Khi gọi trực tiếp hai nút sau trên cùng fixture, kết quả là `schedule_different`, không click. Trong Run thật, Transport đã có thể rời trang Lịch trước bước xác minh. Ca hồi quy cần bắt đầu từ nút đầu và kiểm cả Transport, click và cuộn. [OCR fixture](../../tests/fixtures/live_hud_schedule_view_ocr.json) · [Tiêu chí Phase 2](../261202-2151-ben-trust-post-schedule/phase-02-confirmed-schedule.md#nhận-diện-lịch-trust-hiện-hành)

### P1 · Đường chat cũ có thể mở danh bạ khi chưa xác minh lịch

Khi không nhận ra trang Lịch, bộ đọc mặc định quét chat. Ca chat của Ben có dấu kết thúc và không có thẻ hẹn đã tái hiện một cú bấm vào dòng Ben và kết quả `需邀约`. Kết quả đó nối tới nút xác nhận danh bạ, có thể bấm chuyển tab. Cấu hình mặc định còn thiếu `period_buttons`, nên chặn cú bấm gửi lời mời ở nút sau. Đường tiếp quản sau lịch cần dừng khi chưa đọc được lịch hiện hành hoặc khi lịch đã mất. [Quét chat](../../knock_knock_mac/app.py#L1757) · [Ca tái hiện](../../tests/test_trust_app_target.py#L1265) · [Chuyển danh bạ](../../knock_knock_mac/app.py#L2527) · [Điều kiện gửi lời mời](../../knock_knock_mac/app.py#L2235)

### P2 · Mất dấu lời mời chưa xác nhận khi chưa có định danh

Một tiêu đề khớp từ `[待办]` trong chat có thể vào trạng thái `MATCHING` với ngày và buổi trống. Trong thử nghiệm dùng store tạm, `target_check_schedule` xóa dấu lời mời chưa xác nhận dù `appointment_key` vẫn là `None`. Nút di chuyển sau đó dừng `identity_unknown`. Dấu này dùng để chặn thử lại khi lời mời trước có thể đã được gửi. Chỉ xác nhận và xóa khi có bằng chứng lịch hiện hành đủ định danh. [Dữ liệu lấy từ chat](../../knock_knock_mac/trust/chat_list.py#L100) · [Xóa dấu](../../knock_knock_mac/app.py#L2088) · [Nhánh giữ dấu khi thiếu lịch](../../knock_knock_mac/trust/decisions.py#L129)

### P2 · Ca kiểm hai hàng vẫn qua khi bỏ đối chiếu tiêu đề với danh sách

Ca hiện tại đổi tiêu đề vùng chi tiết sang `唱针和鱼子酱罐头`, trong khi bộ đọc hiện tại chỉ chấp nhận tiêu đề đối chứng `猫与狗与邦布与熊`. Thử bỏ riêng phép đối chiếu tiêu đề với hàng ngay trong bộ nhớ, test vẫn qua. Giữ nguyên tiêu đề và chi tiết đối chứng rồi thay hàng tương ứng bằng hàng khác cho thấy khác biệt: code hiện tại trả `schedule_unreadable`, bản bỏ điều kiện trả `schedule_different`. [Ca test](../../tests/test_trust_app_target.py#L1627) · [Điều kiện đối chiếu](../../knock_knock_mac/app.py#L1742)

## Nghiệm thu theo phase

| Phase | Kết quả audit |
|---|---|
| [1](../261202-2151-ben-trust-post-schedule/phase-01-restructure-od-test.md) | Đạt phạm vi offline. Bảy milestone, 210 ảnh khớp SHA-256 với baseline, 694 liên kết và anchor, 6 symlink, 45 tham chiếu `frame_ref`/`evidence_ref` đều kiểm tra lại được. PNG của fixture Lịch trùng byte với ảnh nguồn. Lịch thật là cùng Ben, khác nhiệm vụ và địa điểm. Bản đính chính cùng route store xác nhận chủ tài khoản chọn `上午`. OD bấm vào lựa chọn đang được chọn. |
| [2](../261202-2151-ben-trust-post-schedule/phase-02-confirmed-schedule.md) | Ca đối chứng đi qua hai nút nhận diện bên trong. Đường Run còn lỗi ở trên. Chưa có mẫu lịch đúng cùng ngày/buổi, bằng chứng hiệu lực hay ca lượt cũ hết hạn và lượt mới. |
| [3](../261202-2151-ben-trust-post-schedule/phase-03-map-to-ben.md) | `travel_gate` mặc định để trống. Ca Transport offline dùng thay thế. Chưa có bằng chứng map, điểm xuất hiện, đường tiếp cận và tín hiệu riêng khi tương tác với Ben của đúng lượt. |
| [4](../261202-2151-ben-trust-post-schedule/phase-04-encounter-completion.md) | Test runner có ca kết thúc lặp và khởi động lại dùng dữ liệu giả lập. Profile Ben chưa có dấu kết thúc được xác minh và chưa có chuỗi gặp mặt đúng tuyến. |

Nguồn cho thao tác chọn buổi và phạm vi Phase 1. [Timeline đã đính chính](../../.od-test/evidence/phase4_live_timeline.md#correction--2026-11-28-owner-confirmed-supersedes-the-auto-select-claim-above) · [Bàn giao offline](verification-261202-2215-od-test-handoff.md)

## Kiểm tra độc lập

- Chạy lại toàn bộ `tests` bằng Python của OD với `TZ=Asia/Ho_Chi_Minh`, `LC_ALL=C.UTF-8`, `PYTHONDONTWRITEBYTECODE=1` và `-p no:cacheprovider`. Kết quả **564 passed**, 5 cảnh báo thu thập lớp `TestContext`, 114,41 giây.
- `git diff --check` đạt. Ba kiểm chứng bổ sung dùng OCR đã lưu, đối tượng thay thế và store tạm. Phiên audit chỉ thêm báo cáo này và thực hiện hoàn toàn offline.
