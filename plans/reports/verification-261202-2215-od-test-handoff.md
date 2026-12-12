# Nghiệm thu offline Phase 1

Ca cũ ngày 2026-11-28 dừng ở **chặng 04, khác nhiệm vụ**. Mẫu lịch đọc được Ben và điểm hẹn tại 光映广场 / 观景看台. Tuyến cần bàn giao là 唱针和鱼子酱罐头 tại 六分街 / 音像店.

## Diễn tập tiếp quản và record

Đi từ [README của kit](../../.od-test/README.md#接手一次调查) qua [chặng 04](../../.od-test/milestones/04-confirmed-appointment/README.md) đến [màn hình Lịch](../../docs/gameplay/screens/schedule.md). Đọc riêng OCR fixture trước, rồi mở PNG để đối chiếu vị trí và trạng thái giao diện.

| Câu hỏi | Frame và thao tác ghi lại | Kết quả và bước xác minh tiếp |
|---|---|---|
| Lịch có đúng cuộc hẹn cửa hàng đĩa với Ben không? | Bản ghi cũ ngày 2026-11-28: OD bấm 查看日程 một lần từ [thẻ đã vào lịch](../../.od-test/evidence/p4_10_pre_view.png), sau đó lưu [ảnh lịch](../../.od-test/evidence/p4_11_schedule_view.png). Diễn tập lần này dùng [OCR fixture](../../tests/fixtures/live_hud_schedule_view_ocr.json), không gửi input. | Nhận ra 日程 từ tab ở trên. Hàng `[信赖]猫与狗与邦布与熊` và tiêu đề bên trái khớp nhau. Chi tiết cùng mục ghi `和本在光映广场的「观景看台』见面`. Tên Ben khớp, còn tiêu đề và địa điểm thuộc tuyến khác. Dừng ở 04. Bước kế tiếp cần frame lịch hiện hành của 唱针和鱼子酱罐头. |
| Ai chọn 上午, và ảnh nào chứng minh được điều đó? | [p4_03 chưa chọn](../../.od-test/evidence/p4_03_after_learn.png). [p4_04](../../.od-test/evidence/p4_04_pre_period.png) và [p4_06](../../.od-test/evidence/p4_06_pre_period.png) đã có dấu chọn. Sau cú bấm OD lúc 11:57, [p4_07](../../.od-test/evidence/p4_07_after_period.png) vẫn có dấu chọn. Đính chính của chủ tài khoản ở [timeline](../../.od-test/evidence/phase4_live_timeline.md) và [route store](../../.od-test/profile/config/01/one_dragon/trust_routes.json) ghi nguồn `manual_user`, gắn với `period_clicked` ID `c1d472a59454`. | Chủ tài khoản chọn buổi; OD bấm vào ô đang chọn. Tách kết luận nhận diện trạng thái khỏi kết luận về thao tác gây chuyển trạng thái. Muốn xác minh OD đổi buổi cần cùng cuộc hẹn, frame trước còn chưa chọn hoặc chọn buổi khác, bản ghi cú bấm OD và frame ổn định sau đó. |

Bàn giao ca cũ dưới dạng bằng chứng lịch sử. `停止追踪` cho biết mục trong ảnh đang được theo dõi. Lịch này không cho thấy ngày giờ cụ thể hoặc điều kiện đến giờ. Nếu trước mặt chỉ có huy hiệu, ảnh world chung, lịch khác hoặc không đọc được mục hiện hành, tiếp tục thu bằng chứng ở đúng chặng đã xác nhận.

## Mẫu để bàn giao

- **Phase 2.** Dùng ngay [ảnh và OCR lịch khác nhiệm vụ](../../.od-test/milestones/04-confirmed-appointment/README.md) và [ca bộ lọc 代理人 trống](../../.od-test/evidence/28_schedule_agents.png) để thử khả năng phân biệt từ cùng trang lịch. Ca bộ lọc trống giới hạn ở phạm vi `代理人`. [Thẻ DM đã vào lịch](../../tests/fixtures/live_ben_card_scheduled_ocr.json) là đối chứng cho màn hình trước khi vào lịch. Cần mẫu dương của nhiệm vụ đích kèm NPC, địa điểm, bằng chứng định danh ngày/buổi, và cặp frame khi lượt cũ mất hoặc hết hạn. Dùng ca chữ mờ/thiếu vùng để kiểm hành vi khi đọc không đủ.
- **Phase 3.** [HUD](../../tests/fixtures/live_hud_world_ocr.json) cung cấp chữ thời gian đã quan sát. Cần cặp lịch/HUD của cùng lượt, bản đồ chọn đúng đích, frame điểm xuất hiện sau tải và frame có dấu tương tác với Ben. Bằng chứng tới nơi và vào vùng tương tác cần hai quan sát riêng. [Mốc 05](../../.od-test/milestones/05-map-and-arrival/README.md)
- **Phase 4.** Cần frame vào thoại, thoại không lựa chọn, từng câu và các lựa chọn, thông báo tăng Trust giữa thoại và cặp frame trước/sau dấu kết thúc thật. Giữ chuỗi gắn với một định danh cuộc hẹn để kiểm khi khởi động lại. [Mốc 06](../../.od-test/milestones/06-meet-and-talk/README.md) · [Mốc 07](../../.od-test/milestones/07-event-complete/README.md)

## Phạm vi đối chiếu

Bảng nguồn đếm theo đường dẫn vật lý. Các tham chiếu viết gộp trong checkpoint được mở rộng trong kiểm kê. Các URL tới capture và profile cục bộ cần worktree có dữ liệu ghi từ phiên cũ. [Kiểm kê](inventory-261202-2215-od-test-captures.md)

Phiên offline dùng PNG, OCR lưu, kết quả khớp area từ checkpoint cũ và các kiểm thử hiện có. Công cụ `analyze_screen` không có trong phiên này. Các chỗ cần kết quả đối chiếu mới được ghi trong danh mục.

## Kết quả kiểm tra

- 210 đường dẫn trong bảng kiểm kê khớp tập tệp nguồn. SHA-256 ảnh trước và sau giống nhau. Đã kiểm tra 6 symlink và 45 trường `frame_ref`/`evidence_ref` trong route và novelty store, tính cả tham chiếu lặp.
- Đã kiểm tra 694 liên kết và anchor Markdown từ kit, bảy chặng, danh mục, gameplay, plan và các báo cáo. Các mục 05–07 dẫn tới điều kiện thu frame cần bổ sung.
- Đọc OCR lịch rồi đưa mục đã đối chiếu vào bộ quyết định thuần cho kết quả `different`, hành động `stop`, lý do `schedule_different`. Đây là diễn tập tra cứu, phần nhận diện lịch qua entry point thuộc Phase 2.
- Ba lượt kiểm thử chọn lọc trong Python của OD lần lượt qua 9, 6 và 4 ca. Chúng bao phủ nhận diện thẻ chưa chọn/đã chọn, phân biệt nhóm màn hình HUD, và quyết định dừng khi lịch khác. Pytest phát cảnh báo thu thập `TestContext` có hàm khởi tạo.
