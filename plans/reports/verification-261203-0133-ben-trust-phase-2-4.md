# Kiểm chứng Phase 2–4, 2026-12-03

Phase 2 mới có ca đối chứng offline; Phase 3 và 4 chưa đủ bằng chứng để hoàn thành. Không có thao tác game trong lượt này. Automation `f9fa48b5-c467-4bc2-a37a-da006f0a3b54` đã được tắt sau khi đối chiếu tên và worktree.

## Bằng chứng và thay đổi

- [Frame lịch thật](../../.od-test/evidence/p4_11_schedule_view.png) và [OCR fixture](../../tests/fixtures/live_hud_schedule_view_ocr.json) ghi mục 猫与狗与邦布与熊, Ben và 观景看台; đây là tuyến khác. Entry point nhận ca này, dừng `schedule_different`, không click. Test đổi OCR để kiểm không ghép hai hàng là dữ liệu giả lập, không phải frame dương.
- Nhận diện bổ sung chỉ đặc tả ca đối chứng đã quan sát. Đường chat cũ vẫn còn; nó không chứng minh lịch còn hiệu lực. Chưa có đường xác minh lịch dương, điểm đến, ngày/buổi và lượt mới, vì vậy chưa nên chạy OD cho hành trình này.
- Các test Transport, observer và runner hiện có dùng dữ liệu giả lập. Chúng không chứng minh đã đến gặp Ben hay đã hoàn tất sự kiện. Mẫu chọn buổi có nguồn `manual_user` trong [bàn giao Phase 1](verification-261202-2215-od-test-handoff.md), không phải bằng chứng OD đã đổi buổi.

## Kiểm tra

`TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q tests`: **564 passed**, 5 cảnh báo `TestContext` không được pytest thu thập. Hai lượt kiểm tra trong khi sửa lần lượt phát hiện vùng OCR quá rộng và thiếu import; đã sửa và toàn bộ suite sau sửa đã qua.

## Bước tiếp theo và blocker

Chủ tài khoản cần chuẩn bị lịch đúng tuyến, rồi cấp quyền chạy trong GUI cô lập. Cần frame lịch cùng mục có tiêu đề, Ben, đích và dữ liệu định danh ngày/buổi; cặp lịch/HUD cùng lượt; map, điểm xuất hiện, dấu tương tác Ben; và chuỗi thoại, lựa chọn, tăng Trust, dấu kết thúc thật. Ghi nguồn thao tác của chủ tài khoản riêng với OD tự vận hành. Không dùng lời mời, thay đồng hồ, xóa capture hay reset profile. Các checkpoint và lệnh chạy lại nằm trong từng file phase. Không có bằng chứng giờ reset quota mới trong lượt này.
