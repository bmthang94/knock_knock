---
phase: 3
title: "Từ lịch đến chỗ gặp Ben"
status: pending
dependencies: [2]
---
# Từ lịch đến chỗ gặp Ben

- [ ] Trong [app.py](../../knock_knock_mac/app.py) và [ports.py](../../knock_knock_mac/trust/ports.py), xác minh bảng bản đồ mở từ mục lịch hiện hành của Ben trước khi dùng `前往`. Kiểm tra phản hồi của game khi chưa tới giờ, khi có màn xác nhận và khi dịch chuyển thất bại. Giữ nguyên đồng hồ game.
- [x] Đối chiếu điểm gặp đọc từ lịch với tracker sau khi đến. Lượt đầu là 光映广场 / 观景看台. Gắn ảnh bản đồ, điểm xuất hiện và dấu tương tác với Ben vào chặng 05–06.
- [ ] Tách kết quả Transport thành công khỏi bằng chứng đã gặp Ben. Bổ sung đoạn từ điểm xuất hiện đến vùng tương tác dựa trên quan sát. Khi khởi động lại ở điểm đến, xác minh nhiệm vụ còn hiệu lực và định vị lại. Khi chỉ thấy world chung hoặc NPC khác, dừng. Tương tác một lần khi đủ chứng cứ rồi kiểm tra đúng màn hình hội thoại.
- [ ] Chạy `python -m pytest -q tests/test_trust_app_target.py` bằng môi trường OD, bổ sung ca khởi động lại tại điểm đến, sai NPC và tương tác chưa được game xác nhận. Nghiệm thu live bằng dấu tương tác đúng người và frame mở đầu cuộc gặp. Nếu mất lịch giữa chừng, ghi lại chặng cuối và chờ lịch mới.

## Checkpoint 2026-12-03

Chưa có lịch đúng tuyến, cặp lịch/HUD cùng lượt, map, điểm xuất hiện hoặc dấu tương tác Ben. Các cổng thời gian và nhận diện thực vẫn chưa được hiệu chuẩn; Transport thành công không chứng minh gặp Ben. Chưa chạy live và chưa đánh dấu nghiệm thu. Các test hiện có dùng dependency và frame giả, chỉ kiểm logic cổng và thất bại Transport.

Tiếp theo: sau Phase 2 và quyền chạy GUI cô lập, thu cặp frame lịch/HUD, map, điểm xuất hiện và dấu tương tác cùng lượt; sau đó mới triển khai đường tiếp cận và kiểm xác nhận hội thoại. Chạy lại: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q tests/test_trust_app_target.py`.

Sau khi đổi phạm vi, đối chiếu `assets/game_data/map_area.yml` của OD thấy `观景看台` là điểm hẹn trên lịch nhưng chưa có trong danh sách điểm dịch chuyển của `光映广场`. Chờ ảnh map và điểm xuất hiện để xác minh lối tiếp cận. Không suy ra điểm dịch chuyển từ tên điểm gặp.

## Bàn giao kiểm tra live 2026-12-03

Chủ tài khoản cho phép kiểm tra lịch và bản đồ trong phiên PlayCover trên Mac. Ảnh trước và sau một cú bấm nút quay lại qua Computer Use đều cho thấy `日程` đang mở. Chưa xác nhận game nhận cú bấm. Ảnh lưu đã che UID. [Trước thao tác](../../.od-test/evidence/ben_lumina_start_20261203_113625609346.png) · [Sau thao tác](../../.od-test/evidence/ben_lumina_after_schedule_back_20261203_113703310004.png)

Theo yêu cầu của chủ tài khoản, chỉ phiên Orca `a011c98c-22cb-45ae-88ca-ded24e18c479` tiếp tục thao tác game. Handoff `msg_593543f80e01` giao kiểm tra nguồn ngày/buổi và điểm dịch chuyển, với báo cáo tại `plans/reports/verification-261203-1135-ben-lumina-live.md`. Chờ phản hồi Orca trước khi cập nhật hồ sơ tuyến. Phạm vi hiện tại là quan sát lịch và bản đồ. Chạy Run, dịch chuyển hoặc bắt đầu tương tác cần quyền riêng.

## Checkpoint 11:42 ICT, 2026-12-03

Phiên Orca xác nhận trang Lịch vẫn mở và cuộc hẹn Quảng trường đang theo dõi. Click Computer Use trước đó chưa đổi màn hình. Danh mục OD có 13 điểm của `光映广场` và chưa có mục `观景看台`. Chưa có ảnh bản đồ của lượt này để gắn một điểm dịch chuyển với vị trí gặp. [Báo cáo live](../reports/verification-261203-1135-ben-lumina-live.md)

## Checkpoint 11:47 ICT, 2026-12-03

Chủ tài khoản chỉ nút máy bay xanh ở góc dưới trái phần chi tiết mục lịch. Hướng kiểm chứng hiện tại là mở màn hình dịch chuyển trực tiếp từ chính mục đang chọn. Ảnh chủ tài khoản gửi thể hiện nút trên trang Lịch. Cần ảnh màn hình tiếp theo để kiểm tra lựa chọn đích, nút xác nhận và phản hồi của game khi có điều kiện về giờ.

Tiếp theo, chủ tài khoản mở màn hình đó rồi dừng trước khi xác nhận dịch chuyển. Phiên Orca thu ảnh và OCR cùng lượt. Chỉ cập nhật cách đi và điều kiện chạy sau khi đối chiếu kết quả. Nghiệm thu chặng gặp Ben cần thêm ảnh điểm xuất hiện và dấu tương tác.

## Checkpoint 11:48 ICT, 2026-12-03

Chủ tài khoản bấm nút máy bay của mục lịch. Hai frame do Orca đọc xác nhận game mở bản đồ `光映广场` với bảng `和本的相遇`, nút `停止追踪` và nút `前往`. Hai frame đã được kiểm tra vùng che UID và khớp OCR. Bảng chưa hiện tên đài quan sát hoặc thông tin giờ. [Bản đồ](../../.od-test/evidence/ben_lumina_transport_map_masked_20261203_114844.png) · [OCR](../../.od-test/evidence/ben_lumina_transport_map_ocr_filtered_20261203_114844.json)

MCP phân loại màn này là `菜单`. OD có vùng nút `3D地图 / 按钮-前往` với y874–930, còn OCR của bảng Ben đặt chữ ở y837 trên khung 1920×1080. Cần định vị bằng OCR trong chính bảng của Ben trước khi nối thao tác; vị trí của nút OD hiện có chưa khớp mẫu.

Tiếp theo, chủ tài khoản có thể bấm `前往` một lần và dừng ở màn phản hồi đầu tiên hoặc tại điểm xuất hiện nếu game đi ngay. Phiên Orca chỉ đọc và ghi lại game mở xác nhận, báo điều kiện về giờ, chỉ dẫn đường hay dịch chuyển. Nếu đã tải world thì chụp vị trí xuất hiện cùng dấu nhiệm vụ hoặc dấu tương tác. [Báo cáo live](../reports/verification-261203-1135-ben-lumina-live.md)

## Checkpoint 11:52 ICT, 2026-12-03

Sau cú bấm `前往` của chủ tài khoản, Orca đọc được hai frame world ổn định cạnh sạp báo `朝露`. Tracker khớp mục tiêu đã chọn trên Lịch là gặp Ben tại `光映广场 / 观景看台`; dấu mục tiêu còn cách 6,3 m và có chỉ dẫn `[点击]前往任务目标`. HUD hiện `星期一 / AM New Eridu` là giờ world tại thời điểm chụp. Chưa thấy dấu tương tác đúng Ben. [World ổn định](../../.od-test/evidence/ben_lumina_after_goto_settled_masked_20261203_115257.png) · [OCR](../../.od-test/evidence/ben_lumina_after_goto_settled_ocr_filtered_20261203_115257.json)

Tiếp theo, chủ tài khoản bấm chỉ dẫn mục tiêu một lần và dừng khi thấy tên Ben và dấu tương tác. Orca chụp kết quả và đối chiếu tracker. Còn cần xác minh phản hồi ngay sau nút `前往` ở lần lặp, do lần này hai frame được chụp sau khi world đã ổn định. [Chặng 05](../../.od-test/milestones/05-map-and-arrival/README.md)

## Checkpoint 11:57 ICT, 2026-12-03

Chủ tài khoản đi từ sạp báo tới sát Ben. Hai frame giữ nguyên tracker của đài quan sát và cho thấy ghim tím kèm nhãn `> 本 <` ngay phía trên Ben. Nhãn mèo, chó và bangboo nằm riêng. So với ảnh ở sạp báo, nút tròn trong cụm phải tại vùng `interact` của controller PlayCover sáng lên. Cần xác minh cú bấm nút này mở đúng hội thoại. Chưa có frame trên đoạn đường từ sạp báo, nên chưa đủ dữ liệu để điều khiển hướng đi. [Trước tương tác](../../.od-test/evidence/ben_lumina_before_ben_settled_masked_20261203_115727.png) · [OCR](../../.od-test/evidence/ben_lumina_before_ben_settled_ocr_filtered_20261203_115727.json)

Tiếp theo, chủ tài khoản bấm nút tương tác một lần khi nhãn `本` đang ở trước mặt rồi dừng ở màn phản hồi đầu để Orca chụp. Nếu màn đầu hiện người nói khác hoặc chưa có thoại, ghi nguyên trạng. [Chặng 06](../../.od-test/milestones/06-meet-and-talk/README.md)

## Checkpoint 11:59 ICT, 2026-12-03

Sau cú bấm tương tác của chủ tài khoản, world chuyển sang cắt cảnh có Ben trong khung hình và lời mở đầu của `愤怒的猫咪`. Chuỗi ảnh đã nối điểm xuất hiện, ghim `本` và màn hội thoại. Chưa nghiệm thu OD tự điều hướng đoạn đi bộ hoặc tự bấm tương tác. [Màn đầu](../../.od-test/evidence/ben_lumina_after_interact_settled_masked_20261203_115946.png) · [Hội thoại và kết thúc](phase-04-encounter-completion.md)

## Checkpoint offline 13:24 ICT, 2026-12-03

App đã nối nút máy bay của mục Lịch Quảng trường với bảng `和本的相遇`, nút `前往` và xác nhận world qua tracker cùng tuyến với sạp báo hoặc dấu đã đứng trước Ben. Tương tác yêu cầu ghim `本` và nút chạm sáng, rồi xác nhận màn mở đầu của mèo. Đã replay các frame tương ứng và các ca sai màn, mất tracker, nút chưa sẵn sàng, dịch chuyển hoặc tương tác chưa xác nhận.

Plugin dừng ở sạp báo với `approach_ben_required`. Chủ tài khoản đã hết lượt Ben hôm nay. Ở lần live tiếp theo, có thể dùng một nhân vật khác để kiểm tra nút `[点击]前往任务目标` và xem game dẫn đường, mở bản đồ hay chỉ đặt ghim. Nếu tuyến khác, ghi đúng tiêu đề, người hẹn và điểm gặp từ mục Lịch mới. Dùng lại tuyến Quảng trường trong replay để kiểm hồi quy. Khi có lịch Ben phù hợp và quyền dùng máy, nghiệm thu riêng bước tới đúng Ben. [Báo cáo offline](../reports/verification-261203-1322-ben-trust-phase-3-4-offline.md)

## Checkpoint 14:02 ICT, 2026-12-03 (BLOCKED, chưa có quan sát mới)

Lượt khảo sát dẫn đường với nhân vật khác chưa chạy được. MCP Mac cổng 23001 sẵn sàng, nhưng `check_game_window` trả `is_win_valid=false`, không có tiến trình game hay PlayCover và GUI OD không mở. Không có màn `日程` (Schedule) để đọc, nên chưa quan sát nút máy bay, `前往` (Go to) hay `[点击]前往任务目标` ([Click] Go to quest objective). Bước tiếp theo: chủ tài khoản mở lại game, đưa về `日程` (Schedule) với mục Trust nhân vật khác rồi bàn giao lại. Lệnh kiểm tra và báo cáo: [báo cáo](../reports/verification-261203-1402-trust-guide-other-character-blocked.md).

## Checkpoint 14:15 ICT, 2026-12-03 (chỉ đọc, màn danh bạ)

Game đã mở lại. Màn hiện tại là danh bạ knock knock, tab nhân vật, đang chọn 南宫羽 (Nangong Yu) với thẻ `大富翁南宫羽` (Tycoon Nangong Yu), `赴约对象` (Date/companion partner) có hai chân dung và nút `开始邀约同行` (Start inviting companion). Chưa click gì. Bước tiếp theo: chủ tài khoản tự bấm, Orca chụp lại sau mỗi cú. Ảnh và phân tích: [báo cáo](../reports/verification-261203-1415-knock-knock-nangong-yu-readonly.md).
