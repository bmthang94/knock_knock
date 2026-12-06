---
screen_name: 大世界-普通
appears_in: [knock knock 信赖邀约]
last_updated: 2026-12-02
source_image: tests/fixtures/live_hud_world.png
---

# World 大世界-普通

[Gameplay](../knock-knock.md) · [Chặng 05](../../../.od-test/milestones/05-map-and-arrival/README.md) · [Chặng 06](../../../.od-test/milestones/06-meet-and-talk/README.md) · [Danh mục màn hình](README.md)

World có nhân vật điều khiển được, joystick trái, cụm nút cảm ứng bên phải và HUD ngày/buổi phía trên trái. Ngày, phần `AM/PM New Eridu` và mục tiêu theo dõi là nội dung biến đổi. Mẫu trở về từ [Menu](menu.md) đọc được `星期一 / AM New Eridu` và mục tiêu `前往回流区继续调查`. Checkpoint lưu nhận diện `大世界-普通` và area `大世界 / 星期` tại (201,38)–(270,86), khai báo trong `assets/game_data/screen_info/normal_world.yml`. [PNG world](../../../tests/fixtures/live_hud_world.png) · [OCR toàn frame](../../../tests/fixtures/live_hud_world_ocr.json) · [Checkpoint](../../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md)

- **Đọc thời gian.** Lưu cả chữ thấy trên HUD lẫn lịch của chính cuộc hẹn. Trong mẫu, `AM New Eridu` là chữ quan sát được. Quan hệ với giờ hẹn và điều kiện đến giờ còn cần frame cùng lượt.
- **Từ world vào knock knock.** Sau khi xác minh world, nút `…` trong cụm cảm ứng mở cửa sổ; đọc lại tiêu đề trước khi dùng tab danh bạ. [Ảnh trước](../../../.od-test/evidence/00_world_before.png) · [Ảnh sau](../../../.od-test/evidence/01_after_open_click.png) · [Cửa sổ knock knock](knock-knock.md)
- **Sau dịch chuyển.** Mẫu Quảng trường đọc được tracker `和本在光映广场的『观景看台』见面`, chỉ dẫn `[点击]前往任务目标` và mốc 6,3 m. Đối chiếu tracker với điểm hẹn trong mục lịch đang chọn. Để xác nhận đã gặp Ben, ghi thêm dấu tương tác đúng Ben và frame thoại ngay sau tương tác. [Ảnh world Quảng trường](../../../.od-test/evidence/ben_lumina_after_goto_settled_masked_20261203_115257.png)
