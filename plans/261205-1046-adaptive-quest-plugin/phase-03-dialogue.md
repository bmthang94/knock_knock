---
phase: 3
title: "Hội thoại, học có giám sát và hồ sơ nháp"
status: pending
dependencies: [1, 2]
---
# Hội thoại và hồ sơ nháp

**Nhánh lên hạng trong lịch.** Chủ dự án cho phép bỏ qua cốt truyện của đúng nhiệm vụ Trust. Runner riêng mở menu cảnh, đối chiếu tên nhiệm vụ trong hộp skip trước khi xác nhận. Gặp lựa chọn, sai tên hoặc thiếu hộp xác nhận thì dừng. Chỉ áp dụng chính sách chọn đáp án bên dưới khi nói chuyện với NPC mới. Luồng skip đã được quan sát thủ công ở Remiel; còn chờ xác minh bằng plugin.

**Thoát Type B.** Giữ kiểm tra cấu trúc bảng, vị trí nút và tên. Sau xác nhận thoát, cho phép bảng còn đọng và khung hoàn toàn đen (max pixel bằng 0) trong cửa sổ tải `loading_timeout_s`. Ghi cảnh báo `WAIT_LOADING` vào kết quả. Nếu hết hạn, dừng với `TIMEOUT_LOADING`; nếu thấy hai khung WORLD_PLAIN liên tiếp, tiếp tục chốt trạng thái. Khung UNKNOWN có pixel khác 0 vẫn dừng. Replay ba ca phân biệt: đen rồi về world ổn định, đen kéo dài hết hạn, UNKNOWN không đen. [Catch-up mục 2](../handoffs/adaptive-plan-catchup-20261206.md)

**Phạm vi đề xuất.** Mở rộng phần quyết định của `quest/dialogue.py` và `dialogue_runner.py`. Giữ đường thực thi qua guard. Khóa một tình huống theo nguồn nhiệm vụ, nhân vật, thẻ, người nói, câu dẫn và tập đáp án chuẩn hóa. Ghép mảnh OCR trong cùng hàng và giữ cả nguyên văn. Dùng tập đáp án để nhận diện khi game đảo thứ tự. Không dùng số hàng làm khóa.

- [ ] Ở chế độ thường, dùng đáp án đã duyệt cho đúng tình huống. Khi không nhận được câu dẫn, có xung đột đáp án hoặc thiếu danh tính NPC, lưu bằng chứng và nhường cho người chơi.
- [ ] Chế độ học mặc định tắt. Chủ dự án bật riêng cho thẻ và phiên đã chọn. Ngân sách đề xuất một lựa chọn chưa thử mỗi nhiệm vụ, không thử lại sau lỗi. Ghi ý định bền vững và trừ ngân sách trước khi phát input. Chỉ tiếp tục khi màn và danh tính còn đúng ở khung mới, có ít nhất hai hàng khác nhau đọc chắc, toàn bộ hàng hiển thị phân loại được và không có dấu hiệu hành động nhạy cảm. Dấu ba chấm, mảnh OCR mất chữ, nội dung/trạng thái lạ hoặc hàng không hiểu đều dừng học. Với hồ sơ đã duyệt, vẫn giữ hành vi đã kiểm cho dòng dấu ba chấm của Remiel.
- [ ] Chặn cả màn hình lẫn nội dung hàng liên quan đến giá, tiền, mua, đổi, tiêu tài nguyên, cửa hàng, bắt đầu chiến đấu hoặc xác nhận giao dịch. Bộ từ và biến thể giản/phồn cần fixture dương/âm. Thiếu từ khóa cấm chưa đủ để bấm. Chỉ cho thử câu đáp hội thoại thông thường đã được người giám sát xác nhận an toàn. Một đáp án có thể kết thúc nhánh hoặc mất cơ hội nhận Trust ngay lần đầu.
- [ ] Chọn hàng chưa thử đầu tiên theo thứ tự hiển thị trong tập đủ điều kiện. Gắn kết quả với đúng một input đã được xác nhận. Theo dõi trong cửa sổ hữu hạn cho đến chuyển bước hoặc input tiếp theo. Lưu mức toast `信赖度提升` (Trust increased), `信赖度大幅提升` (Trust greatly increased), không quan sát được hoặc không quy thuộc được. Toast xuất hiện trễ qua bước khác không chứng minh đáp án đúng. Không toast không chứng minh thất bại. Hết ngân sách thì dừng ở quyết định chưa biết tiếp theo.

**Dữ liệu đề xuất.** Sau mỗi run, kể cả dừng, xuất nháp bằng ghi tạm rồi đổi tên trong thư mục dữ liệu cục bộ cạnh nhật ký, dưới `quest_drafts/<run_id>.json`. ID do runner sinh và kiểm định. Nháp không nằm trong thư mục loader quét. V1 của nháp gồm phiên bản, run ID, khóa nhiệm vụ, nguồn, trạng thái cuối, tên ngắn/đầy đủ, tracker và câu chuyển cảnh kèm ngữ cảnh, danh sách tình huống/đáp án/toast, mức chắc chắn và tham chiếu sự kiện. Tuyến đường là chuỗi quan sát (bắt đầu, di chuyển, đổi tầng, gặp NPC, dừng) và chỉ số sự kiện. Không suy ra macro thao tác từ tọa độ. Mục chưa thấy để trống có lý do. Che UID, giới hạn kích thước/số bước, loại URL, đường dẫn tự do và payload thao tác. Ghi thất bại phải báo; thiếu nhật ký ý định thì dừng trước input.

**Duyệt và hợp nhất.** `source=learned` chỉ thuộc định dạng nháp đề xuất. Schema thực thi v1 giới hạn nguồn ở observed/guide/imported/unknown. Người duyệt đối chiếu sự kiện với ảnh, xác nhận từng alias/câu và đáp án ưu tiên. Xuất bản sao tương thích v1 với nguồn observed khi thật sự đã chứng kiến, origin là mã bằng chứng sạch. Bản nháp giữ xuất xứ learned. Kiểm lại qua parser/validator thật trước khi đưa vào kho đã duyệt riêng. Khóa trùng có cùng nội dung thì bỏ qua. Khác nội dung thì đưa ra diff chờ duyệt; không ghi đè hồ sơ đóng gói, tự nâng quyền hoặc ghép chỉ vì trùng tên nhân vật.

**Nghiệm thu.** Replay trang 2/3 hàng, trang đảo hàng, chữ phồn thể, hàng trống, nhầm người nói, toast muộn và cửa hàng. Chế độ thường không phát input cho câu mới. Chế độ học phát tối đa một input có biên nhận, kể cả khi ngắt rồi chạy lại. Hai lần nhập cùng nháp cho cùng kết quả. Validator từ chối nháp thô và payload có URL/tọa độ. Chủ dự án xem lại mẫu nháp từ một run hoàn tất và một run dừng trước khi mở thử học live.
