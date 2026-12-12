# Phase 3 contract: Vision primitives (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 3. Không chạm game, không đổi luồng Ben, không sửa `app.py`/`config.py`/`setting_flyout.py`, không sửa kế hoạch.

## Phát hiện quan trọng (cần người lập kế hoạch/Phase 4 quyết định)

**`CENTER=(100,100)` KHÔNG phải vị trí nhân vật trên minimap crop của ta.** Đo bằng 7 fixture đầu: tâm mũi tên cam của nhân vật (`estimate_player_center`) ≈ **(113.1, 102.2)**, độ lệch chuẩn (1.7, 1.0) px ⇒ lệch phải ≈ 13 px (phù hợp ghi chú của Bagel `docs/heading.md` rằng rect phải dời sang phải để tâm trùng nhân vật, ~15 px sau quy đổi sang 201). Hệ quả đo được:

- Lấy mẫu quạt vàng quanh `(113,102)`: hai vòng bán kính 23/28 đồng thuận ≤3° ở 7/7 fixture; quanh `(100,100)` chỉ 1/7. Heading khác nhau tới ~16–43° giữa hai tâm (ví dụ fixture 1: 14° vs ~30°).
- Nghi vấn: sai số `h_err` ±30° trong log prototype (audit F8) có thể một phần do tâm lệch này. Chưa có ground-truth hướng camera ngoài hệ thống, nên đây là bằng chứng gián tiếp (đồng thuận giữa các vòng), không phải chứng minh.
- `target_bearing` cũng lấy `(100,100)` làm gốc: marker `inside` (cách tâm 20–35 px) có thể lệch hướng tới ~20°; marker `edge` (≈85 px) lệch tối đa ~9°.

Quyết định của Phase 3: giữ mặc định `CENTER=(100,100)` (theo kế hoạch/prototype; test heading ±8° so với giá trị prototype đều đạt), nhưng `camera_heading`, `heading_median`, `target_bearing` nhận tham số `center=`; có hằng `PLAYER_CENTER=(113.1,102.2)`. **Phase 4 nên quyết định dùng `PLAYER_CENTER` cho cả heading và bearing** (và kiểm lại bảng `h_err`/`h_est`); tôi không tự đổi mặc định vì sẽ làm lệch mọi số đo/kỳ vọng của Phase 4 đã viết trên `(100,100)`. Câu hỏi mở: dùng `PLAYER_CENTER` làm mặc định ngay từ Phase 4?

## API công khai

### `knock_knock_mac/quest/minimap.py`
- Hằng: `MINIMAP_RECT=(1552,153,1762,408)`, `MINIMAP_SIZE=201`, `CENTER=(100.0,100.0)`, `PLAYER_CENTER=(113.1,102.2)`, `HEADING_MAX_SPREAD=8.0`, `MARKER_STABLE_PX=6.0`, `MARKER_EDGE_RADIUS=62.0`.
- `@dataclass(frozen=True) Marker(x: float, y: float, kind: Literal['inside','edge'])`.
- `angle_delta(a, b) -> float` (−180..180).
- `crop_minimap(frame) -> np.ndarray` (201×201 **BGR**; `ValueError` nếu không phải khung ≥1920×1080 BGR), `resize_minimap(raw)`, `as_minimap(image)` (nhận khung đầy đủ, crop 210×255 hoặc 201×201).
- `camera_heading(img, center=CENTER) -> float | None` (độ, 0=phải, ngược chiều kim đồng hồ, [0,360)). Nguồn ý tưởng: Bagel `docs/heading.md` (HSV H 14..34, trọng số S·V, vòng 23/28, cửa sổ 117 điểm, ghép trung điểm, +58°, dự phòng nhiều bán kính); **không** chép mã/docstring Bagel, không import Bagel. Khác doc: trả `None` khi không đồng thuận (không lấy trung bình mọi vòng) và thêm kiểm "tập trung năng lượng ≥0.4" + "tương phản ≥1.5" để loại tường/nền đồng màu.
- `heading_median(frames, center=CENTER) -> tuple[float, float] | None` (cần ≥3 frame đọc được; `spread>8°` ⇒ `None`).
- `purple_mask(mini)`, `find_marker(img) -> Marker | None` (port từ prototype), `marker_stable(m1, m2) -> bool` (<6 px, `None` ⇒ False), `target_bearing(marker, center=CENTER) -> float` ([0,360)).
- `estimate_player_center(img) -> tuple[float, float] | None`.

### `knock_knock_mac/quest/shift.py`
- Hằng: `MOVE_THRESHOLD=3.0` (px nguyên bản), `AGREE_TOLERANCE=1.5` (tính trong toạ độ crop 201, đúng thang đo prototype), `CENTER_MASK_RADIUS=28`, `ORIG_SCALE=(210/201, 255/201)`.
- `MoveState(str, Enum)`: `MOVED`, `STILL`, `AMBIGUOUS`.
- `@dataclass(frozen=True) Shift(dx, dy, response, template_dx, template_dy, template_score=0.0, template_cluster=0)`; dx/dy/template_* là px nguyên bản.
- `measure(a, b, center_mask_radius=28) -> Shift` (nhận khung/crop 210×255/201×201), `agree(shift) -> bool` (`template_cluster<=0` ⇒ False), `classify_move(shift) -> MoveState` (không agree ⇒ `AMBIGUOUS`; `hypot>=3.0` ⇒ `MOVED`; còn lại `STILL`), `theta_move(shift) -> float | None` (`atan2(dy,-dx)`; `None` nếu `<3 px`), `rotation_angle(a, b) -> float`.

### `knock_knock_mac/quest/focus.py`
- Hằng: `LABEL_RECT=(250,220,1450,880)`, `WHITE_LEVEL=200`, `INTERACT_THRESHOLD=0.85`, `INTERACT_CENTER=(1576,801)`, `INTERACT_TOLERANCE=12`, `CLICK_STABLE_FRAMES=2`.
- `FocusState(str, Enum)`: `ARROWS`, `PLAIN`, `ABSENT`, `AMBIGUOUS`.
- `find_label(ocr_items, names) -> tuple[OcrItem | None, bool]` (khớp **đúng** tên NPC sau chuẩn hóa, bỏ ký tự mũi tên OCR; `(None, True)` nếu nhiều nhãn).
- `label_has_arrows(frame, ocr_items, names) -> FocusState`: **có thêm tham số `names`** (tên NPC lấy từ `QuestProfile.contact_name_texts`), vì chữ ký trong phase không nêu tên mà bước 5 cần "đúng tên NPC duy nhất". Nhận diện bằng cụm cột trắng trong dải ±22 px quanh nhãn rồi kiểm hình dạng hai khối mũi tên đối xứng; chữ `<`/`>` do OCR đọc chỉ để dung sai, không phải bằng chứng.
- `interact_match(frame) -> tuple[float, int, int] | None`, `interact_ready(frame) -> bool` (điều kiện cần, không đủ), `can_click_interact(frame, states) -> bool` (hai trạng thái gần nhất đều `ARROWS` + nút khớp). Đây là cách tôi hiện thực "interact_ready không đủ điều kiện click khi nhãn PLAIN": giữ `interact_ready(frame)` đúng chữ ký của phase và thêm cổng click riêng.
- `offscreen_indicator(frame, items) -> tuple[bool, float | None]` (chỉ đọc OCR `\d+(\.\d)?m`; nhiều giá trị khác nhau ⇒ `(True, None)`; không có ⇒ `(False, None)`; `frame` chưa dùng, giữ cho sau).

## Mã lý do

Phase 3 **không phát mã nào** (chỉ trả `None`/trạng thái; việc ánh xạ sang `pulse_not_moved`, `shift_ambiguous`, `focus_plain`, `heading_unreadable`... thuộc Phase 4 theo bảng plan). `PENDING_EMITTERS` trong `tests/test_quest_errors.py` giữ nguyên; các module mới không tham chiếu `ReasonCode`.

## Kết quả đo chính (đều từ fixture offline)

- Heading 7 fixture đầu: lệch ≤0.34° so với giá trị prototype (do Bagel sinh); marker 7/7 đúng loại, trong ≤3 px so với kỳ vọng.
- Shift: tổng hợp (0,0),(7,−4),(15,10) trong 0.07 px; xoay 12° ⇒ `rotation_angle`≈12.04 và `classify_move != MOVED` (kết quả `AMBIGUOUS`); 14 cặp chỉ xoay camera < 0.3 px (thực tế ≤0.09); cặp tĩnh <0.1 (0.012).
- Replay 48 cặp CSV: `hypot(dx,dy)` trùng cột `d`/`d_px` của prototype ≤0.05; 24 cặp đi (d≥3), 23 cặp phase/template khớp (96%); hàng "đo mơ hồ" trong CSV (`block_probe_log` n=2, `block2_log` n=5) cho `AMBIGUOUS`; bảng xung đi/không đi đúng như báo cáo (31.4, 15.3, 7.3, 16.7, 33.0 px; không đi <0.5 px); `theta_move` xung 3 joystick ≈ 26.1°.
- Cạnh: cặp tĩnh/camera `live7-8` cho `AMBIGUOUS` nếu bị đo (template lệch 14.9 px dù phase ~0.005); đúng kế hoạch (đo lại một lần), nhưng Phase 4 nên biết rằng cặp tĩnh vẫn có thể trả `AMBIGUOUS` (≈ 5/48 cặp).
- Bán kính mặt nạ pulse 3: 28 ⇒ 31.44 px, 36 ⇒ 31.35 px (chênh <0.5), 20 ⇒ 0.22 px (còn sót quạt, mất tín hiệu).
- Focus: 8/8 crop có mũi tên ⇒ `ARROWS`, 8/8 crop không mũi tên ⇒ `PLAIN` (ổn với độ lệch tâm OCR ±4 px); crop không nhãn ⇒ `ABSENT`; khối trắng một bên ⇒ không bao giờ `ARROWS`; `L05` + OCR `trans01.json` ⇒ `ARROWS`.
- Nút tương tác: khớp ở (1576,801) trên mọi khung thế giới (0.89–0.973), `L12`/`N12` panel 0.78, còn lại <0.33. **Nút luôn hiện trên world, không liên quan có lấy nét hay không** ⇒ tuyệt đối không dùng làm điều kiện click đơn lẻ.

## Quyết định/độ lệch so với kế hoạch

1. `crop_minimap` trả BGR (không phải RGB như prototype) để thống nhất với `QuestPorts.screenshot`; mọi chuyển màu trong module dùng `BGR2*`.
2. Thêm fixture ngoài danh sách phase (chỉ crop minimap 210×255 ngoài vùng UID): 25 crop (`init7_*` ×7, `camera_live_*` ×15, `static_*` ×2, `joy_pulse3_post_s0`) cắt từ `.od-test/nav_proto` để test "7 frame ban đầu", "14 cặp xoay camera" và "cặp tĩnh" (Phase 1 chưa chép các cặp này). Hai JSON OCR chép vào `ocr/lucia/lp3_pre.json` (22.6m) và `ocr/nangong/c2p1_post.json` (4.2m), đã lọc UID/làm tròn như MANIFEST. Ghi trong MANIFEST mục "Bổ sung Phase 3".
3. `heading_median` yêu cầu ≥3 frame; một frame đọc `None` ⇒ trả `None` ngay (không đoán).
4. `label_has_arrows` thêm tham số `names`; thêm `can_click_interact` (xem trên).
5. `offscreen_indicator` chỉ dựa OCR (`frame` chưa dùng).
6. Thêm tham số `center_mask_radius` vào `measure` chỉ để test độ nhạy.
7. Chưa kiểm được: mức tin cậy của `focus` trong cảnh nền sáng nhiều (đã bảo thủ: mơ hồ ⇒ `AMBIGUOUS`); chưa có fixture toàn khung cho nhiều ca nhãn (nhãn kiểm trên crop dán lên khung đen, trừ `L05`).

## TODO cho phase sau

- Phase 4: quyết định `PLAYER_CENTER` hay `CENTER` (xem trên) và kiểm lại `h_err`; xử lý `AMBIGUOUS` = đo lại một lần rồi `shift_ambiguous`; ánh xạ `heading_median is None` → `wait_heading`/`heading_unreadable`; `FocusState.AMBIGUOUS` coi như không lấy nét; `can_click_interact` dùng làm cổng click; xóa khỏi `PENDING_EMITTERS` mã Phase 4 phát ra.
- Phase 5/6: dùng `offscreen_indicator` làm tín hiệu "NPC ngoài màn"; các phát hiện cửa hàng/thanh toán/combat vẫn do guard/screens thô của Phase 2 (Phase 3 không làm các detector hình ảnh đó, vì phase này không yêu cầu).
- Phase 4 cần nhớ `rect` minimap 210×255 được resize không đều (hệ số 210/201, 255/201) khi đổi px↔crop.

## Ngân sách context

Ước tính đã dùng ≈ 150–190k token (đã gồm sidekick), nằm trên cận trên 140k nhưng dưới 300k; không cần handoff. Đọc ảnh: 3 crop focus (để thiết kế bộ phát hiện mũi tên) và 1 ảnh phóng 4× vùng giữa minimap (để định vị mũi tên nhân vật), không đọc ảnh nào khác.
