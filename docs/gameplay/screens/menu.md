---
screen_name: 菜单
appears_in: [knock knock 信赖邀约]
last_updated: 2026-12-02
source_image: tests/fixtures/live_hud_menu.png
---

# Menu 菜单

[Gameplay](../knock-knock.md) · [Chặng 04](../../../.od-test/milestones/04-confirmed-appointment/README.md) · [Danh mục màn hình](README.md)

Menu có dải chức năng ở đáy, gồm mục `绳网`, và mũi tên về ở góc trên trái. Hình nền, banner và số trên thanh trên cùng thay đổi. Sau khi mở 绳网, xác minh tab `日程` và vùng danh sách trước khi đọc nhiệm vụ. Cặp ảnh lịch rồi menu ghi nhận đường quay lại. [PNG menu](../../../tests/fixtures/live_hud_menu.png) · [OCR toàn frame](../../../tests/fixtures/live_hud_menu_ocr.json) · [Màn hình lịch](schedule.md)

OD core `assets/game_data/screen_info/menu.yml` đăng ký `菜单 / 底部-绳网` tại (200,924)–(1728,1058). Checkpoint cũ ghi nhận khớp area và mũi tên theo mẫu PlayCover. [Checkpoint](../../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md)
