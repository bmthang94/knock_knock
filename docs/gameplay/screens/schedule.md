---
screen_name: 绳网 / 日程
appears_in: [knock knock 信赖邀约]
last_updated: 2026-12-02
source_image: tests/fixtures/live_hud_schedule_view.png
---

# 绳网 / 日程

[Gameplay](../knock-knock.md) · [Chặng 04](../../../.od-test/milestones/04-confirmed-appointment/README.md) · [Danh mục màn hình](README.md)

Mở qua [Menu](menu.md) và tab `日程`, hoặc từ `查看日程` trên [thẻ DM đã vào lịch](knock-knock.md#dm-会话). Dấu hiệu trên mẫu là thanh tab `推送 / 情报板 / 日程` ở trên, bộ lọc và danh sách nhiệm vụ bên phải, chi tiết nhiệm vụ được chọn bên trái.

| Trạng thái con | Dấu hiệu và vùng dữ liệu | Thao tác và frame tiếp theo | Mẫu |
|---|---|---|---|
| Mục Trust đang theo dõi | Tên nhiệm vụ xuất hiện ở hàng được tô màu và vùng chi tiết. Tên NPC, địa điểm, mục tiêu thay đổi theo mục được chọn. `停止追踪` cho biết mục đang được theo dõi. | Đọc hàng được chọn và chi tiết cùng mục để nhận diện cuộc hẹn hiện hành của Ben. Trước khi chuyển sang map, cần định danh ngày/buổi, bằng chứng đến giờ và điểm dịch chuyển cho sự kiện đó. | [PNG](../../../tests/fixtures/live_hud_schedule_view.png) · [OCR](../../../tests/fixtures/live_hud_schedule_view_ocr.json) |
| Bộ lọc 代理人 trống | Tab 日程 còn hiển thị, `代理人` đang chọn và các khe danh sách hiện `EMPTY`. | Chỉ ghi nhận phạm vi bộ lọc. Để kết luận vắng nhiệm vụ, cần ảnh/phạm vi đủ rộng và chứng cứ xác nhận trạng thái của cuộc hẹn. | [PNG bộ lọc](../../../.od-test/evidence/28_schedule_agents.png) |

## Ca đối chứng cho tuyến cửa hàng đĩa

`猫与狗与邦布与熊` ở 光映广场 / 观景看台 từng là ca đối chứng khi phạm vi chỉ gồm tuyến cửa hàng đĩa. Với chế độ tiếp quản lịch hiện hành, đó là sự kiện của chính mục đang chọn. Cửa hàng đĩa có tiêu đề `唱针和鱼子酱罐头` và điểm hẹn 六分街 / 音像店. [Profile sự kiện](../../../knock_knock_mac/trust/profiles.py)

Trong lượt bàn giao ngày 2026-12-03, tên sự kiện ở vùng chi tiết (231,294) khớp với hàng `[信赖]猫与狗与邦布与熊` ở (1236,467). Dòng ở (365,457) ghi `和本在光映广场的「观景看台』见面`. Dòng `在约定的时间` chưa cung cấp ngày, buổi hay điều kiện đến giờ. `观景看台` là điểm hẹn đọc từ lịch. Chặng di chuyển còn cần xác minh điểm dịch chuyển OD và đường tiếp cận. [Fixture lượt bàn giao](../../../tests/fixtures/live_ben_lumina_square_schedule_ocr.json)

OD core khai báo `绳网 / 按钮-停止追踪` trong `assets/game_data/screen_info/inter_knot.yml`, vùng (410,900)–(546,988). Checkpoint cũ ghi area này khớp trên frame lịch. Ca mất nhiệm vụ sau khi hết hạn và bằng chứng giờ hẹn còn chờ. [Checkpoint lịch và HUD](../../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md)
