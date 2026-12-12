# 画面索引 | Danh mục màn hình Trust

Đọc từ [gameplay](../knock-knock.md) hoặc từ [các chặng của kit](../../../.od-test/README.md#trust-赴约取证). Mẫu là capture PlayCover hoặc OCR lưu từ capture. Mẫu dưới `.od-test/evidence/` chỉ có trong worktree đã ghi hình. Bản phân tích ở đây dựa trên ảnh, OCR lưu và screen_info. Kết quả khớp screen_info chỉ được ghi khi nguồn có kết quả đó.

| Màn hình | Cách nhận ra | Chặng |
|---|---|---|
| [knock knock](knock-knock.md) | Tiêu đề knock knock, tab danh bạ hoặc hội thoại | [01](../../../.od-test/milestones/01-contact-invite/README.md), [02](../../../.od-test/milestones/02-dm-destination/README.md), [03](../../../.od-test/milestones/03-slot-and-schedule/README.md) |
| [Menu 菜单](menu.md) | Dải nút đáy có 绳网 | [04](../../../.od-test/milestones/04-confirmed-appointment/README.md) |
| [绳网 / 日程](schedule.md) | Tab 日程, danh sách bên phải và chi tiết mục chọn bên trái | [04](../../../.od-test/milestones/04-confirmed-appointment/README.md) |
| [World 大世界-普通](world.md) | HUD điều khiển và vùng thời gian | [05](../../../.od-test/milestones/05-map-and-arrival/README.md), [06](../../../.od-test/milestones/06-meet-and-talk/README.md) |

## Màn hình còn thiếu ảnh của cuộc hẹn mục tiêu

| Chặng | Cần ghi hình | Điều kiện để tiếp tục |
|---|---|---|
| [05. Bản đồ và điểm xuất hiện](../../../.od-test/milestones/05-map-and-arrival/README.md) | Phản hồi ngay sau `前往` của bảng Ben ở Quảng trường | Đối chiếu bảng mở từ mục lịch và xác nhận tracker của đúng mục sau khi đến. |
| [06. Gặp Ben và hội thoại](../../../.od-test/milestones/06-meet-and-talk/README.md) | Đoạn di chuyển từ điểm xuất hiện đến Ben. Lượt Quảng trường đã có mẫu trước/sau tương tác, thoại, các lựa chọn và thẻ dẫn truyện. | Xác minh NPC trước khi tương tác và nút tiến hoặc đáp án hiện hành trước mỗi bước. |
| [07. Kết thúc](../../../.od-test/milestones/07-event-complete/README.md) | Đối chứng tăng Trust giữa thoại và lượt lặp. Lượt Quảng trường đã có ảnh câu cuối, banner Trust và world ổn định. | Ghi hoàn thành một lần sau khi đối chiếu câu cuối, banner và tracker của đúng cuộc hẹn. |

Danh sách nguồn và nơi dùng của từng ảnh nằm trong [kiểm kê capture](../../../plans/reports/inventory-261202-2215-od-test-captures.md).
