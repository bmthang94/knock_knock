---
phase: 2
title: "Nhận diện lịch Trust hiện hành"
status: pending
dependencies: [1]
---
# Nhận diện lịch Trust hiện hành

- [x] Trong [app.py](../../knock_knock_mac/app.py), dùng mục đang chọn trên trang Lịch để đọc tên sự kiện, nhân vật và điểm hẹn cùng mục. Kiểm trước mọi thao tác mở danh bạ hoặc dịch chuyển mặc định. Giữ nguyên đường Run thường.
- [ ] Chọn [profile và đích](../../knock_knock_mac/trust/profiles.py) theo tên sự kiện của Ben và điểm hẹn đọc được. Xác minh định danh cuộc hẹn bằng dữ liệu quan sát được theo [progress.py](../../knock_knock_mac/trust/progress.py). Phân biệt đã lên lịch và đã đến giờ. Khi thiếu dữ liệu thì dừng ở đúng chặng. Khi nhiệm vụ mất hoặc lịch không đọc được, không phát lời mời hoặc dùng pending cũ để suy ra nhiệm vụ còn hoạt động.
- [x] Kiểm thử offline lượt Quảng trường qua entry point. Kiểm ca đổi tuyến, nhiệm vụ chưa có profile, NPC khác, thiếu hoặc mâu thuẫn dữ liệu và lượt mới sau khi lịch cũ biến mất trong test giả lập. Giữ độc lập tiến độ của các sự kiện và tránh ghép nội dung hai hàng.

Kiểm tra bằng Python của OD với `python -m pytest -q tests/test_trust_app_target.py tests/test_trust_engine.py tests/test_trust_progress.py`. Ca live đầu tiên là `猫与狗与邦布与熊`. Cần đối chiếu lịch và nguồn định danh ngày/buổi của cùng lượt trước khi chuyển sang Phase 3.

## Checkpoint 2026-12-03

Đã nối điểm vào khi đang ở trang Lịch và nhận ca đối chứng từ OCR của frame PlayCover thật: tiêu đề chọn khớp duy nhất với hàng Trust, chi tiết ghi Ben tại Quảng trường; kết quả khác tuyến và không click. Ca hai hàng được kiểm bằng OCR biến đổi, không phải ảnh thật. Nhận diện này chỉ hỗ trợ đúng ca đối chứng đã quan sát; nhánh chat cũ vẫn tồn tại và chưa chứng minh lịch hiện hành. Chưa có frame dương, địa điểm, ngày/buổi hay lượt thay thế; không thể đánh dấu hoàn thành.

Tiếp theo: chủ tài khoản chuẩn bị lịch đúng tuyến; thu frame cùng mục có tiêu đề, Ben, điểm đến và ngày/buổi; kiểm chứng điều hướng từ điểm vào, lượt cũ mất và lượt mới, rồi thay logic chat bằng xác minh lịch hiện hành. Chạy lại: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q tests/test_trust_app_target.py tests/test_trust_progress.py`.

## Checkpoint 11:19 ICT, 2026-12-03

- Chủ tài khoản tạo cuộc hẹn và mở trang Lịch. Ảnh chỉ đọc lúc 11:12 ghi `猫与狗与邦布与熊` và chi tiết `和本在光映广场的「观景看台』见面`. Khớp ca đối chứng cũ dù hàng Trust đổi vị trí từ y609 sang y467. Trang này chưa hiện ngày hoặc buổi. Phát lại OCR ở nút kiểm lịch cho `schedule_different` và 0 cú bấm. Chủ tài khoản thao tác game, phiên này chỉ chụp ảnh. [Frame](../../.od-test/evidence/ben_schedule_handoff_20261203_111214.png)
- Đường Ben tiếp quản đi từ nút khởi đầu thẳng tới nút kiểm trang Lịch. Nó giữ nguyên màn hình khi lịch khác tuyến, không đọc được hoặc đã mất. Dấu lời mời chưa xác nhận được giữ nếu định danh thiếu hoặc có nhiều mục có thể khớp. Luồng Learn dùng bộ đọc chat riêng cho kiểm tra trước lời mời đã được cấp quyền. Ca chống ghép hàng giữ nguyên tiêu đề và chi tiết rồi đổi hàng danh sách. Ca lượt mới dùng ngày giả lập và kiểm khóa tiến độ riêng. [Test engine](../../tests/test_trust_engine.py) · [Test lịch](../../tests/test_trust_app_target.py)
- Kiểm chứng bản sửa qua đồ thị Run offline bằng OCR từ cả ảnh 11:12 và fixture cũ. Cả hai đi từ nút khởi đầu qua kiểm lịch rồi dừng `schedule_different`, 0 Transport và 0 cú bấm. Chạy lại toàn bộ `tests` trong Python của OD với `-p no:cacheprovider`: 569 test đạt, 5 cảnh báo thu thập `TestContext`.
- Phiên OD đang dùng cấu hình gameplay có Learn bật và SHA tải lúc khởi động cũ hơn bản sửa. Trước lần chạy live kế tiếp, xác nhận quyền thao tác với chủ tài khoản, xác minh SHA đã tải và tách chế độ Ben tiếp quản khỏi Learn. Còn cần một frame lịch đúng tuyến với tên Ben, đích và bằng chứng ngày/buổi trước khi hiệu chuẩn phần nhận diện dương. Phase vẫn mở.

## Đổi phạm vi 2026-12-03

Chủ tài khoản xác nhận chọn tuyến từ mục lịch hiện hành của Ben. Ảnh bàn giao lúc 11:12 trở thành mẫu dương cho việc đọc tên sự kiện, nhân vật và điểm hẹn Quảng trường. ZZZ OD MCP `analyze_screen` đọc lại ảnh lưu offline, trả nhãn màn hình `菜单` và OCR khớp tab `日程`, hàng Trust, tiêu đề và nội dung điểm hẹn. OCR của mẫu chưa có ngày/buổi. [OCR của lượt bàn giao](../../tests/fixtures/live_ben_lumina_square_schedule_ocr.json)

Bản sửa đọc cùng mục, rồi chọn profile đúng tên. Hai fixture thật đều gắn `cat_dog_bangboo_bear` và dừng `identity_unknown`. Với ngày/buổi được cấp trong test, tuyến Quảng trường giữ tiến độ riêng và dừng `transport_destination_unverified`. Mục cùng Ben chưa có profile được ghi nhận rồi dừng. Chế độ tiếp quản giữ dấu lời mời chưa xác nhận vì mục đang chọn chưa chứng minh nguồn lời mời. Toàn bộ suite offline đạt 576 test, có 5 cảnh báo thu thập `TestContext`.

Tiếp theo: sau khi chủ tài khoản xác nhận bàn giao quyền thao tác, dùng Computer Use và ZZZ OD MCP để tìm bằng chứng ngày/buổi và đối chiếu điểm dịch chuyển của chính lượt Quảng trường. Giữ Phase 2 mở đến khi xác minh được định danh của lượt thật. Chạy lại `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q tests/test_trust_app_target.py tests/test_trust_engine.py`.

## Checkpoint 11:42 ICT, 2026-12-03

Phiên Orca được giao kiểm tra đã đọc hai frame trực tiếp bằng MCP Mac. Cả hai xác nhận đúng mục Trust đang theo dõi và điểm hẹn `光映广场 / 观景看台`. Câu mô tả yêu cầu đến vào giờ hẹn, còn ngày và buổi cụ thể chưa xuất hiện trên trang Lịch. Ảnh bàn giao đã được kiểm tra vùng che UID. [Báo cáo](../reports/verification-261203-1135-ben-lumina-live.md) · [Ảnh](../../.od-test/evidence/ben_lumina_schedule_fresh_masked_20261203_114129.png) · [OCR](../../.od-test/evidence/ben_lumina_schedule_fresh_ocr_filtered_20261203_114129.json)

## Checkpoint 11:47 ICT, 2026-12-03

Chủ tài khoản chỉ nút máy bay xanh của mục lịch đang chọn để mở màn hình dịch chuyển. Ưu tiên kiểm chứng đường này. Ngày/buổi hiện tham gia khóa lưu tiến độ của OD và cổng thời gian của đường `Transport` cũ. Xác minh riêng yêu cầu định danh khi ghi hoàn tất hoặc khôi phục sau khởi động lại. [Khóa lưu tiến độ](../../knock_knock_mac/trust/progress.py)

Tiếp theo, dùng ảnh trước/sau khi mở màn hình dịch chuyển để kiểm tra sự kiện và đích được game chọn, cùng thông báo hoặc điều kiện về giờ nếu có. Kết quả này quyết định dữ liệu cần đọc trước khi đi. [Kiểm chứng ở Phase 3](phase-03-map-to-ben.md)
