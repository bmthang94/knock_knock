---
screen_name: knock knock
appears_in: [knock knock 信赖邀约]
last_updated: 2026-12-02
source_image: tests/fixtures/live_contacts_quota3_p2_end.png
---

# Cửa sổ knock knock

[Gameplay](../knock-knock.md) · [Danh mục màn hình](README.md)

Tiêu đề `knock knock` nằm trên cửa sổ có danh sách người bên trái. Tab được chọn, bố cục bên phải và trạng thái của nút xác định trạng thái con. Tên nhân vật, số lượt, bóng thoại và tiêu đề sự kiện là dữ liệu thay đổi.

## Contacts 联系人

[Chặng 01](../../../.od-test/milestones/01-contact-invite/README.md) · [PNG danh bạ](../../../tests/fixtures/live_contacts_quota3_p2_end.png) · [OCR danh bạ](../../../tests/fixtures/live_contacts_tab_ocr.json) · [Thẻ Ben đã chọn](../../../.od-test/evidence/70_ben_card.png)

- Danh sách trái có tên và trạng thái. `剩余邀约N/3` nằm trên vùng thẻ phải, cạnh khu danh bạ. Thẻ phải có tên, phần `对…的印象` và `邀约`. Mẫu OCR là thẻ 南宫羽 và cho thấy 2/3. Ảnh thẻ Ben riêng cho thấy `本·比格` ở hàng đang chọn và trên thẻ, đồng thời có hàng `安东·伊万诺夫`.
- Mở tab Contacts rồi chọn hàng có tên đầy đủ. Đối chiếu lại tên trên thẻ phải, trạng thái online và hạn mức trước khi người phụ trách bấm `邀约`. Sau cú bấm hợp lệ, chờ DM của chính nhân vật với REPLY xuất hiện. Hàng ở mép dưới có thể mất dòng trạng thái, cần thấy đầy đủ trước khi thao tác.
- [screen_info cửa sổ](../../screen_info/knock_knock_main.yml) đăng ký tiêu đề ở `(380,130)–(700,200)` và nút đóng. [screen_info Contacts](../../screen_info/knock_knock_contact.yml) dùng `剩余邀约` ở `(760,130)–(1100,200)` làm dấu nhận diện, cùng vùng tên thẻ, ấn tượng và nút 邀约. Khi REPLY còn chờ, X có thể giữ nguyên cửa sổ. Mỗi bước yêu cầu đọc lại frame hiện tại.

## DM 会话

[Chặng 02](../../../.od-test/milestones/02-dm-destination/README.md) · [Chặng 03](../../../.od-test/milestones/03-slot-and-schedule/README.md)

Tab hội thoại có tiêu đề người nhận và bóng thoại bên phải. Bên trái hiển thị tên và preview, có thể bị cắt. Giữ dấu `[回复]`, `[待办]`, `[已办]` trong OCR. `REPLY` ở cụm đáp án bên phải là bằng chứng lựa chọn đang chờ, kể cả khi danh sách trái bị che hoặc nhiễu.

| Trạng thái con | Dấu hiệu và nội dung thay đổi | Thao tác và dấu xác nhận | Ảnh đại diện và OCR |
|---|---|---|---|
| DM đọc lịch sử | Bóng thoại, có thể có `以上为最新`. Dòng trái có thể hiển thị preview của nhân vật khác. | Đọc tên và nội dung, giữ cặp ảnh trước/sau khi xác minh chuyển trạng thái. Không suy ra lịch hiện tại từ một đoạn lịch sử. | [PNG sau xử lý DM cũ](../../../tests/fixtures/live_ben_dm_cleanup_done.png) · [OCR](../../../tests/fixtures/live_ben_dm_cleanup_done_ocr.json) |
| REPLY mở đầu hoặc bước kế tiếp | Các thanh lựa chọn sáng dưới nhãn `REPLY`. `历史消息` phân cách tin cũ trong mẫu mở đầu mới. | Chủ tài khoản hoặc main đọc các lựa chọn. Chỉ khi frame mới đổi câu hỏi hoặc xuất hiện thẻ mới mới xác nhận đã qua bước. | [PNG mở đầu](../../../tests/fixtures/live_ben_new_dm_opening.png) · [OCR](../../../tests/fixtures/live_ben_new_dm_opening_ocr.json) · [PNG dọn DM cũ còn REPLY](../../../tests/fixtures/live_ben_dm_cleanup_pending.png) · [OCR](../../../tests/fixtures/live_ben_dm_cleanup_pending_ocr.json) |
| REPLY chọn địa điểm | Mẫu Ben có `在哪见面？`, lựa chọn rạp phim và `暂时没想好呢`. Lựa chọn cửa hàng đĩa còn thiếu trong mẫu. | Khi đích mong muốn không có, dừng. Sau khi người phụ trách chọn đúng tuyến, xác minh tiêu đề thẻ hẹn ở frame kế tiếp. | [PNG câu hỏi địa điểm](../../../.od-test/evidence/74_after_phrasing.png) · [OCR ca thiếu đích](../../../tests/fixtures/live_ben_invite_step3_destination_no_target_ocr.json) |
| Thẻ hẹn chưa chọn buổi | Khung thẻ có tiêu đề, bốn ô buổi. Mẫu có 上午, 下午, 夜晚 sáng, 凌晨 xám và có ghim. `加入日程` xám. | Người phụ trách chọn một buổi khả dụng. Xác minh dấu chọn và nút 加入日程 chuyển sang khả dụng. | [PNG chưa chọn](../../../tests/fixtures/live_ben_card_unselected_disabled.png) · [OCR](../../../tests/fixtures/live_ben_cat_dog_bumbo_bear_card_ocr.json) |
| Thẻ hẹn đã chọn buổi | Mẫu có dấu tích và nền vàng lục tại 上午, `加入日程` sáng. Tên buổi và tiêu đề là nội dung biến đổi. | Khi mục tiêu, buổi và nút đều rõ, người phụ trách có thể thêm lịch. Kiểm tra thẻ đã vào lịch có đúng tiêu đề. | [PNG đã chọn](../../../tests/fixtures/live_ben_card_selected_enabled.png) · [OCR có đính chính nguồn](../../../tests/fixtures/live_ben_card_selected_ocr.json) |
| Thẻ đã vào lịch | Tiêu đề giữ nguyên, ô buổi và 加入日程 biến mất, trong thẻ còn `查看日程`. | Xem lịch để đối chiếu thẻ với nhiệm vụ trong [绳网 / 日程](schedule.md). | [PNG đã vào lịch](../../../tests/fixtures/live_ben_card_scheduled.png) · [OCR](../../../tests/fixtures/live_ben_card_scheduled_ocr.json) |

Danh bạ và DM dùng chung dấu tiêu đề, trong khi các trạng thái DM dùng ảnh và OCR quan sát. Các nút hình, màu và dấu tích cần kiểm bằng pixel hoặc nhìn ảnh. Các JSON liên kết chứa OCR theo frame. Vùng thẻ được đọc trong `_read_schedule_card` và `_read_scheduled_card`. [Mã đọc thẻ](../../../knock_knock_mac/app.py)

**Nguồn của buổi sáng.** Frame chưa chọn là p4_03. p4_04 và p4_06 đã có 上午 được chọn, trước cú bấm OD lúc 11:57. Chủ tài khoản xác nhận đã chọn thủ công. p4_07 tiếp tục cho thấy 上午 được chọn sau cú bấm vào ô đã chọn. Đính chính trong timeline thay thế diễn giải cũ về tự chọn. Cặp ảnh hiện có chứng minh nhận diện trạng thái, còn việc OD đổi buổi trên game vẫn chờ bằng chứng. [Timeline có đính chính](../../../.od-test/evidence/phase4_live_timeline.md)
