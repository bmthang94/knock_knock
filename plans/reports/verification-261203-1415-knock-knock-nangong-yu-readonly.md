# Màn danh bạ knock knock, tab nhân vật, đang chọn 南宫羽 (Nangong Yu): quan sát chỉ đọc

Ngày 2026-12-03, 14:14 ICT (TZ Asia/Ho_Chi_Minh). Worktree `knock-trust-ben`. Chỉ đọc: không click, không phím, không đổi chân dung, không bấm 开始邀约同行 (Start inviting companion).

## Kiểm tra máy

- MCP Mac cổng 23001: `check_game_window` trả `is_win_valid=true`, `is_win_scale=true`, x=719, y=213, rộng 1171, cao 589. `is_win_active=false` (game không ở foreground lúc đọc; ảnh vẫn chụp được).
- Lúc đọc, script thu mẫu `rd.py` thử đưa game lên foreground bằng pid cũ 57123 (pid này đã mất) và lệnh lỗi `Can't get process 1 whose unix id = 57123`. Không có input nào được gửi tới game.
- OD `analyze_screen` không nhận ra màn này (`screens` rỗng), nên không có tên màn OD.

## Bằng chứng

- Ảnh che UID: `.od-test/evidence/ben_lumina_kk0_masked_20261203_141445.png`.
- OCR lọc UID: `.od-test/evidence/ben_lumina_kk0_ocr_filtered_20261203_141445.json` (1 mục UID bị loại).

## Màn này là gì

Cửa sổ knock knock (app danh bạ trong game), tab giữa trong ba tab ở góc trái trên (biểu tượng người đơn, đang sáng vàng). Tab trái là biểu tượng điện thoại/danh bạ, tab phải là biểu tượng nhóm hai người. Nút `X` đóng ở góc phải trên (1580, 158). Đây là một màn khác `日程` (Schedule): không phải trang Lịch.

## Danh sách nhân vật (trên xuống, cột trái)

| # | Nhân vật | Dòng phụ | Trạng thái |
|---|---|---|---|
| 1 | 卢西娅 (Lucia, unconfirmed) | `[待办]特供食谱` ([To-do] Special-supply recipe) | 待办 (To-do) |
| 2 | 南宫羽 (Nangong Yu) **đang chọn, nền vàng** | `[待办]大富翁南宫羽` ([To-do] Tycoon Nangong Yu) | 待办 (To-do) |
| 3 | 本 (Ben) | `[已办]猫与狗与邦布与…` ([Done] Cat and dog and Bangboo and… , tên bị cắt; đầy đủ là 猫与狗与邦布与熊, Cat, Dog, Bangboo and Bear) | 已办 (Done) |
| 4 | 丽娜 (Rina) | `[图片]` (Picture) | không phải mục sự kiện, tin cuối là ảnh |
| 5 | Mục thứ năm bị cắt ở mép dưới danh sách, ảnh thấy chữ đầu `苍…` (unconfirmed) | không đọc được | không rõ |

Dưới danh sách có nút `日常信息` (Daily information) với mũi tên ▲.

## Khung chat bên phải (nhân vật 南宫羽)

- Tiêu đề: `南宫羽` (Nangong Yu).
- Tin của người chơi (bong bóng xanh, bị cắt đầu): `是麻烦的事情吗？` (Is it a troublesome matter?).
- Tin của 南宫羽: `见面了再说明具体情况吧~一会儿见，店长！` (Let's explain the details when we meet~ See you in a bit, Boss!).
- Thẻ sự kiện: tiêu đề `大富翁南宫羽` (Tycoon Nangong Yu), biểu tượng `!` tím bên trái tiêu đề.
  - `赴约对象:` (Date/companion partner:) có hai chân dung. Chân dung trái (tóc xanh đen, ngậm que) có viền vàng sáng, tức đang được chọn. Chân dung phải (tóc bạc) viền đen, không chọn. Tên hai chân dung không hiện bằng chữ (identity unconfirmed).
  - Nút `开始邀约同行` (Start inviting companion), bên dưới hai chân dung. Không bấm.
- Cuối khung: `以上为最新` (Above is the latest).

## Khớp với ảnh chủ tài khoản gửi

Tôi không có ảnh chủ tài khoản gửi, nên không so ảnh với ảnh được. Văn bản khớp mô tả trong handoff: 南宫羽 (Nangong Yu) đang chọn, thẻ 大富翁南宫羽 (Tycoon Nangong Yu), 赴约对象 (Date/companion partner) với hai chân dung, nút 开始邀约同行 (Start inviting companion).

## Khác với luồng Ben

- **Ben** vào từ `日程` (Schedule), mục `[信赖]猫与狗与邦布与熊` ([Trust] Cat, Dog, Bangboo and Bear), bấm nút máy bay (xanh) mở bảng `和本的相遇` (Encounter with Ben), bấm `前往` (Go to), rồi ra world với tracker `观景看台` (Viewing Platform).
- **Màn này** là thẻ trong cuộc trò chuyện danh bạ, không phải trang Lịch. Thẻ có lựa chọn `赴约对象` (Date/companion partner) và nút `开始邀约同行` (Start inviting companion), nên bước đầu tiên là gửi lời mời (có thể dùng lượt mời), không phải đi theo đường dẫn từ Lịch. Không thấy nút máy bay hay `前往` (Go to) trên màn này.
- 南宫羽 đang `[待办]` (To-do), Ben là `[已办]` (Done).
- Chưa có quan sát nào cho thấy sau khi mời, Lịch của 南宫羽 sẽ có nút máy bay và bảng `前往`; đây chỉ là giả thuyết cần kiểm chứng sau cú bấm của chủ tài khoản.

## Còn thiếu

- Danh tính hai chân dung và vai trò chính xác của `赴约对象`.
- Mục thứ năm của danh sách.
- Hiệu ứng của `开始邀约同行`, bao gồm có dùng lượt mời hay không.
- Chưa so với ảnh chủ tài khoản.
