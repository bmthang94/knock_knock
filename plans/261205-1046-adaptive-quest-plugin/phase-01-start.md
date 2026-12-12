---
phase: 1
title: "Phát lại ngoại tuyến và đo đường cơ sở"
status: pending
dependencies: []
---
# Phát lại đúng điểm dừng

**Điểm xuất phát.** [Replay hiện có](../../tests/test_quest_replay.py) kiểm luồng Lucia/Nangong bằng cả ảnh thật lẫn ảnh tổng hợp, với navigation được tiêm kết quả. [Replay CSV](../../tests/test_quest_replay_nav_csv.py) kiểm quyết định theo xung. [Runlog](../../knock_knock_mac/quest/runlog.py) lưu ảnh dừng đã che ở một số nhóm lỗi; OCR đầy đủ không luôn được ghi xuống đĩa. Chưa có lệnh đưa một ảnh dừng tùy ý qua đúng bộ nhận diện và quyết định.

- [ ] Bổ sung trình phát lại cục bộ dùng cùng observer và logic quyết định của plugin, với cổng input chỉ ghi đề xuất. Đầu vào là PNG đã che, OCR lưu sẵn nếu có, trạng thái trước đó và mã sự kiện tùy chọn. Ghi rõ OCR từ log hay được chạy lại. Xuất màn, vùng bằng chứng, danh tính, thao tác đề xuất hoặc lý do thiếu dữ liệu. Một khung chỉ kiểm được nhận diện; kiểm ổn định, tiến độ và ack cần chuỗi khung có thứ tự.
- [ ] Người phát triển lập manifest với nguồn thật/tổng hợp và kỳ vọng cho marker sáng/mờ, nền vàng, câu thoại bị xé mảnh, focus sai, bảng thoát còn hiện và màn đen. Dành riêng ảnh giữ lại để đánh giá. Input vào game của toàn bộ replay phải bằng 0. Nhận diện sai trên ca có thể gây click chặn chuyển phase.
- [ ] Với mỗi chế độ vào mới, chạy kiểm thử ngoại tuyến qua `make_quest_ports` của adapter thật, thay đầu ra điều khiển bằng bộ ghi. Kiểm cặp màn cho phép/từ chối và số lệnh thực sự được chuyển tiếp. Run `d45bd227` phát hiện navigator nhận WORLD_PLAIN nhưng port chặn xung đầu tiên. Bản sửa `40542cd` giữ mặc định WORLD_COMPANION cho đồng hành, truyền WORLD_PLAIN riêng cho Trust. Test bằng port giả đã bỏ sót lỗi này. Dry-run Trust hiện dừng trước đọc màn hình nên không xác minh được tọa độ hay nhận diện. [Catch-up mục 5–6](../handoffs/adaptive-plan-catchup-20261206.md)
- [ ] Đo thời gian từ sửa → kết quả replay, sửa → run thật sẵn sàng, theo từng công đoạn khởi động, nạp, OCR, điều hướng và đối soát. Báo số mẫu, trung vị và khoảng min–max; chỉ báo p95 khi đủ mẫu. Mốc đã biết là khoảng 13 lần khởi động OD trong loạt Remiel, chưa có số giây so sánh.
- [ ] Thử nạp thay đổi trước hết bằng tiến trình Python mới chạy replay. Khi có phép thử OD riêng, lúc idle, kiểm trang Refresh có thực sự thay mã hàm, module phụ thuộc, profile và instance đang dùng bằng mã phiên bản quan sát được. Ghi lại trước/sau và chạy ca guard cũ. Nếu refresh chỉ cập nhật danh sách, dùng restart cho live. Chỉ thiết kế nạp lại riêng plugin nếu số đo chứng minh cần, có ranh giới idle, giải phóng callback cũ, bảo toàn lock và quay lại bản trước. Không hot-reload giữa run.

**Nghiệm thu.** Cùng ảnh/OCR và trạng thái cho cùng kết quả qua hai tiến trình độc lập. Ca thiếu lịch sử trả về “thiếu bằng chứng”. Phải chỉ ra được ít nhất một hồi quy cũ bằng fixture trước/sau thay đổi. Công bố đường reload đã kiểm, số lần restart còn cần và thời gian đo thực tế trước khi dùng cho phiên live.
