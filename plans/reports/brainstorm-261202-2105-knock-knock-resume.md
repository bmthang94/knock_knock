# Tiếp tục từ lịch hẹn Trust đã xác nhận

## Phạm vi

Main hoặc chủ tài khoản thực hiện ba chặng đầu. Chỉ cần nhận ra danh bạ có nút Mời, DM có lựa chọn địa điểm, và thẻ chọn buổi hoặc xác nhận thêm lịch. Nếu lượt cũ hết hạn và nhiệm vụ mất, chủ tài khoản có thể mời Ben thủ công vào đầu ngày. Lượt mới cần được xác minh từ lịch hiện tại.

Worktree bắt đầu tại lịch đã có nhiệm vụ của Ben. Đọc đúng tiêu đề để chọn tuyến tương ứng. Xác minh điều kiện thời gian và địa điểm, dịch chuyển qua bản đồ, xác minh điểm đến, tìm Ben và tương tác, xử lý hội thoại, xác nhận dấu kết thúc của sự kiện. Danh tính Ben riêng lẻ chưa xác định được tuyến.

## Tổ chức bằng chứng và nghiệm thu

Tra cứu theo [thư mục chặng](../../.od-test/milestones/). Ba thư mục đầu chỉ liên kết mẫu hiện có. Chặng 04 chứa ví dụ lịch thật của sự kiện 猫与狗与邦布与熊. Đối với mục tiêu 唱针和鱼子酱罐头 đây là ca khác nhiệm vụ. Các chặng 05–07 chờ bằng chứng tương ứng. Ảnh world chung không chứng minh đã đến điểm hẹn. Giữ trace phiên và dữ liệu pending tại đường dẫn hiện có.

Mốc tiếp theo là từ lịch đúng nhiệm vụ đến điểm hẹn trên map. Cần lịch hiện hành, bằng chứng đến giờ và một cặp quan sát trước/sau dịch chuyển. Runner đang có target_travel dùng Transport và travel_gate. Sau khi dịch chuyển thành công, code hiện chuyển thẳng sang target_encounter. Đường từ điểm xuất hiện tới nơi tương tác với Ben cần được kiểm chứng riêng. Chỉ tính hoàn thành một lần khi đã có dấu kết thúc riêng của sự kiện.
