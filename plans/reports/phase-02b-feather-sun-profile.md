# Phase 02b: hồ sơ Nangong Yu `羽毛和太阳一起落下`

Ngày: 2026-12-04. Phạm vi offline; không chạm game, OD, MCP, không commit/push.

## File đã thay đổi

- `knock_knock_mac/quest/profiles/nangong_yu_feather_sun.json` — hồ sơ bundled mới, `event_id=nangong_feather_sun`.
- `knock_knock_mac/quest/invite.py` — cho phép tiêu đề hàng danh bạ bị cắt ngắn làm candidate theo prefix đủ dài; `verify_card` vẫn bắt buộc title đầy đủ trên thẻ.
- `tests/test_quest_profiles.py` — cập nhật bundled set thành ba hồ sơ.
- `tests/test_quest_profile_feather_sun.py` — test mới cho hai hồ sơ Nangong Yu, title matching, tracker, choice và confirm.
- `plans/261203-1212-companion-quest-runner/TODO-next-live-session.md` — thêm gap intertitle.

## Dữ liệu đã mã hoá

- `card_title`: `羽毛和太阳一起落下`; hàng danh bạ có thể chỉ là prefix bị cắt.
- Tracker anchors chứa cả hai biến thể OCR `和南宫羽在『绮梦度假村』见面` và `和南宫羽在『绮梦度假村」见面`. Trên thực tế normalizer bỏ cặp ngoặc nên một neo cũng đủ, nhưng hồ sơ giữ cả hai để phản ánh evidence.
- Lựa chọn đã xác minh và frame OCR nguồn:
  - `当心楼梯哦` — frame `d03`.
  - `这个时候就别想工作的事啦` — frame `d20`.
  - `什么好慢？` — frame `d26`; đây là lựa chọn thứ hai, `嗯?` không được chấp nhận.
  - `大海也会有自己的烦恼` — frame `d41`.
  - `许多人为了那个「瞬间」而来` — frame `d52`.
  - `喜欢这场演出吗？` — frame `d60`.
- Các phương án còn lại của A–F không được đưa vào `answers`; test xác nhận chúng dừng an toàn.
- Origin không ghi đường dẫn `.od-test/...` nguyên văn vì schema bảo mật cấm dấu `/` trong mọi string của profile. Thay vào đó origin ghi `live 2026-12-04, frame dNN`, không bịa frame.

## Quyết định intertitle

Không thể biểu diễn đầy đủ yêu cầu “click center để advance intertitle này” chỉ bằng profile hiện tại:

1. Frame `d56` được classifier hiện tại nhận là `INTERTITLE`; template arrow được phát hiện quanh vùng trung tâm dưới.
2. `arrival_intertitles` có thể giúp xác định owner/resume, nên text `太阳完全沉入了海中，天边只余一抹残红。` đã được đưa vào field đó dù field mang tên “arrival”.
3. Tuy nhiên runner chỉ click `continue_arrow` đã detect, không có field nào trong schema cho phép nói “với intertitle text X thì click giữa màn hình”. Schema cũng cố ý cấm tọa độ trong profile.
4. Vì evidence live nói click dialogue thường ở cạnh phải không advance được và cần click gần giữa màn hình, đây là gap core. Không sửa core trong task này; đã ghi vào TODO live.

## Test

Baseline trước khi sửa:

```text
433 passed, 1 warning in 75.65s
```

Sau khi sửa, test riêng mới/trực tiếp:

```text
28 passed in 0.05s
```

Test quest sau khi sửa:

```text
456 passed, 1 warning in 75.38s
```

Full suite đang chạy tới khoảng 82% thì chủ dự án yêu cầu dừng để commit checkpoint; chưa có kết quả cuối. `validate_plugin --strict` và `git diff --check` đã chạy xong, không báo lỗi.

## Concerns/gaps

- Chưa thể chạy tự động trọn vẹn hồ sơ này cho tới khi xử lý intertitle center-click.
- Trust toast chưa quan sát được; runner vẫn sẽ ghi `pending_verify` nếu hoàn thành mà không thấy toast.
- Không xác minh phương án thứ hai của mỗi choice; chúng cố ý bị loại và sẽ dừng an toàn.
- Card loại B có hai chân dung `赴约对象`; kiểm tra chân dung vẫn là TODO đã có, không làm trong task này.
- `card_title` row matching nay chấp nhận prefix bị cắt, nhưng đây chỉ là candidate; full card title vẫn được kiểm trước khi click.
