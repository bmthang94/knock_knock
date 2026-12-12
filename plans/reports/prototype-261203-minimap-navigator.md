# Prototype điều hướng theo dấu sao tím trên minimap

Ngày: 2026-12-03. Đây là prototype nghiên cứu trong `.od-test/nav_proto`; không sửa plugin/repo, không commit/push.

## File đã tạo

- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/minimap.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/nav.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/test_minimap.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/fixtures/*.png` — 7 fixture đã che UID vùng `(1380,1010)-(1920,1080)`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/fixtures/contact.jpg`, `normcontact.jpg`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence/live_*.png` — frame live đã che UID
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/calibrate.out`, `live.out`

## Lệnh chạy

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q test_minimap.py
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python nav.py --dry-run --rounds 15
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python nav.py --calibrate
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python nav.py --rounds 15
```

## Kết quả offline pytest

Nguyên văn tail kết quả:

```text
........                                                                 [100%]
8 passed in 0.36s
```

8/8 pass gồm 7 frame marker/heading và 3 ca `target_delta` dựng tay.

## Rect crop và detector

Rect đã chọn: `(1552,153,1762,408)` trong không gian 1920×1080, crop 210×255 rồi resize không đều về 201×201 RGB. Tôi đã nhìn bằng mắt contact sheet cả 7 ảnh: minimap thế giới nằm bên phải, quạt/arrow và vòng sao tím nằm trong crop; rect này khác vùng Bagel in-run.

`camera_heading` bọc `analyze` của Bagel. `find_marker` dùng mask HSV tím rồi `HoughCircles`, chọn vòng tròn lớn nhất radius 6–18; chọn vòng lớn nhất để tránh chấm dotted guide. Trên 7/7 fixture detector trả marker đúng phía và đúng `inside/edge` theo kỳ vọng đã nhìn bằng mắt. Heading không None trên 7/7 fixture. Đây là **đo offline trên fixture**, chưa phải tỉ lệ live tổng quát.

Vị trí marker đo được trong crop 201×201:

| frame | heading | marker |
|---|---:|---|
| 172057 | 14.2 | (124.5,97.7,inside) |
| 019068 | 22.8 | khoảng (106,105,inside) |
| 718439 | 17.7 | khoảng (115,105,inside) |
| 945556 | 17.3 | (171,119,edge) |
| 232447 | 346.7 | (165,73,edge) |
| 902995 | 290.3 | (172,49,edge) |
| 411352 | 266.0 | (186,51,edge) |

Lưu ý trung thực: các vị trí `inside` ban đầu tôi ước sai vì chưa hiểu scale sau resize; sau khi xem normalized contact sheet, output Hough khớp vị trí nhìn thấy hơn. Không có ground truth pixel thủ công độc lập, nên “đúng” ở đây là đúng theo kiểm chứng mắt trên contact sheet, không phải annotation chính xác tuyệt đối.

## Hiệu chuẩn camera live

Trước live, `check_game_window` có `is_win_valid=true` nhưng `is_win_active=false`; lệnh `osascript` theo PID 97668 không làm nó active theo kết quả check ngay sau đó. Tuy nhiên `touch_drag` backend tự gọi active window và trả success.

Một cú kéo hiệu chuẩn `(1400,500)->(1500,500)` cho:

```json
{
  "before": 263.33329571956085,
  "after": 303.9998984376572,
  "change": 40.66660271809633,
  "sign": 1,
  "px_per_deg": 2.459020260266313
}
```

Đây là **đã đo một mẫu**, không phải hệ số ổn định: dx +100 làm heading tăng khoảng +40.7°, suy ra khoảng 2.46 px/độ theo công thức prototype. Dấu cần thiết cho lệnh trong cùng process là `+1` theo logic hiện tại.

## Log live thật

Kết quả cuối: `round_limit` — không đến nơi, không phát hiện no-progress vì không có bước forward nào được phát; gần như mọi vòng đều yêu cầu xoay. Marker luôn ở rìa trên-phải, khoảng (186,50), distance đến tâm khoảng 98–101 px.

| vòng | heading | marker/dist | delta | hành động |
|---:|---:|---|---:|---|
| 1 | 304.0 | (186.5,50.5)/99.7 | 85.8 | turn 45°, dx=-90 |
| 2 | 304.0 | (186.5,50.5)/99.7 | 85.8 | turn 45°, dx=-90 |
| 3 | 268.7 | không thấy marker | — | observe-missing |
| 4 | 268.7 | (187.5,49.5)/101.0 | 121.3 | turn 45°, dx=-90 |
| 5 | 268.7 | (184.5,51.5)/97.4 | 121.2 | turn 45°, dx=-90 |
| 6 | 268.7 | (186.5,50.5)/99.7 | 121.1 | turn 45°, dx=-90 |
| 7 | 266.0 | (186.5,50.5)/99.7 | 123.8 | turn 45°, dx=-90 |
| 8 | 263.3 | không thấy marker | — | observe-missing |
| 9 | 263.3 | (186.5,50.5)/99.7 | 126.4 | turn 45°, dx=-90 |
| 10 | 269.3 | (187.5,49.5)/101.0 | 120.7 | turn 45°, dx=-90 |
| 11 | 268.7 | (186.5,50.5)/99.7 | 121.1 | turn 45°, dx=-90 |
| 12 | 263.3 | (186.5,50.5)/99.7 | 126.4 | turn 45°, dx=-90 |
| 13 | 263.3 | (186.5,50.5)/99.7 | 126.4 | turn 45°, dx=-90 |
| 14 | 272.0 | (186.5,50.5)/99.7 | 117.8 | turn 45°, dx=-90 |
| 15 | 304.0 | không thấy marker | — | observe-missing |

Frame live đã che UID nằm trong `evidence/live_*.png`. Ảnh gốc trong `.debug/zzz_od_mcp/screenshot/` được giữ nguyên.

## Lỗi prototype phát hiện sau khi chạy

Tôi cũng không chạy `--dry-run` trước live đúng thứ tự yêu cầu; đây là sai quy trình. Có một lỗi quan trọng khác trong cách vận hành, không phải lỗi detector offline: calibration chạy ở một process (`nav.py --calibrate`), sau đó live chạy ở process khác (`nav.py --rounds 15`). `Nav` mặc định `sign=-1`, `px_per_deg=2.0`; calibration không được persist. Vì vậy live không dùng `sign=+1`, `px_per_deg=2.459` vừa đo. Log dx=-90 là dấu mặc định, rất có thể sai hướng.

Ngoài ra, heading không thay đổi rõ sau các cú turn lặp lại. Có hai khả năng chưa phân biệt được:

1. dx sai dấu nên camera quay ngược/quay rồi bị đọc noisy quanh cùng vùng;
2. `touch_drag` không phải cơ chế xoay đúng trên PlayCover — xem mục “Thí nghiệm hiệu chuẩn camera 2: gesture đúng” bên dưới; giải thích “window không active” trong bản cũ chưa đủ và đã bị thay bằng bằng chứng về thứ tự nhấn/di chuyển.

Không đủ bằng chứng để kết luận nhân vật kẹt tường vì không có bước forward nào được phát. Cũng không đủ bằng chứng để kết luận camera không thể xoay: cú calibration đầu đã đo thay đổi +40.7°.

## Nhận định trung thực

- Detector dấu sao: **khả quan offline** — 7/7 fixture có marker, đúng vùng nhìn bằng mắt. Live 13/15 vòng thấy marker, 2/15 miss; không đủ dữ liệu để gọi là tin cậy production.
- Heading: đọc được trên fixture và live, nhưng vẫn jitter vài độ và có outlier/missing frame; median 3 frame được implement trong calibration nhưng main loop hiện chỉ đọc một frame mỗi vòng, chưa đúng thiết kế lọc nhiễu.
- Vòng lặp chưa đưa nhân vật lại gần đích: không forward nào xảy ra vì delta luôn lớn. Khoảng cách marker-to-center không giảm (97–101 px dao động do detection).
- Không phát hiện màn lạ/menu/loading trong các frame detector dùng được, nhưng không có kiểm chứng bằng mắt toàn bộ 15 frame live; chỉ kiểm bằng detector và các frame contact/evidence.
- Hạn chế lớn: window active check không đáng tin trong log vì cách parse response thô; calibration chưa persist; chưa implement learning tiếp `turn_ratio`; chưa kiểm chứng joystick; chưa xử lý kẹt tường; marker ở rìa chỉ cho hướng tương đối chứ không biết khoảng cách thật.

## Việc cần làm tiếp trước khi thử live lần nữa

1. Sửa `nav.py` để calibration và loop chạy trong cùng process, hoặc lưu/nạp `sign`, `px_per_deg`.
2. Parse `check_game_window` từ `structuredContent`, không parse JSON string thô.
3. Dùng median/circular mean 3 frame trong main loop như thiết kế ban đầu.
4. Không tiếp tục đầu tư vào `touch_drag` cho camera: sau khảo sát bổ sung, nó có thứ tự “nhấn trước, lướt sau” và không phải gesture đúng; xem mục mới bên dưới.
5. Sau khi camera hướng đúng, mới test joystick bằng một pulse ngắn và đo marker distance/background displacement.


## Thí nghiệm hiệu chuẩn camera 2: gesture đúng

### Phạm vi đã làm trong lượt này

Khảo sát khả thi trước khi gửi input. **Không gửi bất kỳ input nào vào game trong lượt này**: không `touch_drag`, không joystick, không click, không phím, không vòng điều hướng. Thí nghiệm 24 cú `touch_drag` đã bị hủy trước khi chạy, nên không có số liệu mới cho phương án đó.

### Vì sao `touch_drag` không phải công cụ xoay camera đúng

Đã đọc code đường đi thật:

- MCP `touch_drag` gọi backend rồi tới `controller.touch_drag_hold`.
- `touch_down()` trên macOS làm theo thứ tự: `pyautogui.moveTo`, `mouse.nudge_cursor()`, ngủ `MAC_MOUSE_MOVE_SETTLE` = 0.1 s, `mouse.press('left')`, sau đó ngủ thêm `TOUCH_PRESS_WAIT` = 0.05 s rồi mới cho phép move: `src/one_dragon/base/controller/pc_controller_base.py:376-414`.
- Như vậy mọi cú MCP `touch_drag` đều là **nhấn trước, chờ ít nhất 50 ms, rồi mới lướt**. `move_time` và `hold_time` không sửa được thứ tự này.

Điều này khớp dữ kiện đã xác minh từ Bagel/chủ dự án: di chuyển khoảng 2.5–14.4 ms sau nhấn thì một số cú quay; trì hoãn khoảng 67–70 ms thì không cú nào quay. Vì vậy cú +40.7° trong lượt prototype trước phải được coi là nhiễu/may mắn, không phải bằng chứng `touch_drag` đáng tin. Câu phân tích cũ “có thể do window không active” vẫn là một khả năng phụ trong lần chạy đó nhưng không còn là giải thích chính.

Gesture đúng của Bagel là `flick_camera`: đặt con trỏ, `nudge_cursor`, gửi vài `move_relative` nhỏ **trước khi nhấn**, rồi `press('left')`, chỉ khoảng 5 ms sau bắt đầu chuỗi HID relative liền mạch, cuối cùng release: `plugins/zzz_bagel_plugin_bmthang94/bagel_mac/route/playcover_turn.py:22-69`.

### Khảo sát khả thi khi chạy ngoài MCP

**Đã đo/đã kiểm trên máy:**

1. Một Python process riêng có thể import framework và dựng controller tối thiểu. Sau khi set title `ZenlessZoneZero`, `init_game_win()` trả `True`; cửa sổ `valid=True`, `active=False`, `hwnd=60596`, và `game2win_pos(Point(480,459))=(1615,931)`. Tức là **binding cửa sổ khả thi**.
2. Nhưng virtual HID không khởi tạo được từ process riêng hiện tại. Lỗi thật:

   ```text
   macOS 虚拟 HID 初始化失败，请检查 Karabiner 虚拟 HID 服务：启动虚拟 HID 客户端需要管理员授权；请通过启动一条龙.command 重新启动并完成一次密码验证
   ```
   (macOS virtual HID initialization failed; starting the virtual HID client requires administrator authorization; restart through `启动一条龙.command` (“launch OneDragon command”) and complete one password verification.)

3. `sudo -n true` trong shell hiện tại thất bại với `sudo: a password is required`. Chạy trực tiếp `vhid-click-client` không sudo cũng thất bại: `ERROR 无法连接 Karabiner 虚拟 HID 服务: Permission denied` (“cannot connect to the Karabiner virtual HID service: permission denied”).
4. Code xác nhận `MacVirtualHIDMouse` luôn spawn client bằng `['/usr/bin/sudo','-n',client_path]`: `src/one_dragon/base/controller/macos_vhid.py:106-124`; nếu response nói cần password thì raise lỗi yêu cầu xác thực lại: `macos_vhid.py:126-135`.
5. Hiện đã có hai client root đang sống, một thuộc MCP server pid 30936 và một thuộc OD GUI pid 97764. Nhưng process riêng **không thể nối vào** các client này: protocol là pipe stdin/stdout riêng của child do chính process đó spawn (`macos_vhid.py:115-124`, `_send_raw_command` ở `macos_vhid.py:218-228`), không phải socket/daemon có endpoint dùng chung.
6. MCP server pid 30936 tuy đã sở hữu một client HID, nhưng danh sách tool hiện có không có `flick_camera` hay primitive tương đương; chỉ có `drag`/`touch_drag` và các tool bị cấm/không phù hợp. Không dùng `run_operation` để lách vì nó không phải thí nghiệm camera được kiểm soát và vi phạm giới hạn tool.

### Kết luận khả thi

**Không khả thi trong phiên hiện tại nếu không có mật khẩu/authorization mới.** Theo đúng điều kiện dừng của handoff, tôi không chạy thí nghiệm 12 cú `flick_camera`; không tạo `calib_flick.csv`/JSON vì không có trial nào. Không có bảng 12 cú để báo.

Các lựa chọn hợp lệ tiếp theo, cần lead/chủ dự án quyết định:

1. Cho phép chạy thí nghiệm từ terminal/session đã có sudo credential hợp lệ, hoặc chủ dự án tự nhập password qua launcher theo cơ chế hiện có. Sau đó process riêng có thể spawn `vhid-click-client` bằng `sudo -n` và chạy `flick_camera`.
2. Thêm một MCP tool chuyên biệt kiểu `flick_camera` vào backend MCP rồi restart MCP để nó dùng client HID sẵn có. Việc này cần sửa `src/` và restart process, hiện bị cấm trong handoff, nên chỉ là đề xuất.
3. Thêm một entry point debug trong OD GUI/process đã sở hữu HID client để chạy experiment trong cùng process đó. Cũng cần thay đổi/run-time coordination ngoài phạm vi hiện tại.
4. Không khuyến nghị: thay quyền sudoers hoặc làm client HID mở cho user thường chỉ để phục vụ prototype; rủi ro bảo trì/bảo mật lớn hơn lợi ích prototype.

### Đối chiếu với Bagel

- Khớp: input camera là nhiễu lớn; cùng một command có thể ra -10.2°, -43.8°, -150.7° trong dữ liệu Bagel, nên không được giả định một hệ số px/độ cố định.
- Khớp: thời điểm move sau press quyết định gesture có được nhận hay không; `touch_drag` hiện ở nhóm “nhấn trước, lướt sau”.
- Khác/chưa biết: chưa đo được `flick_camera` trong bối cảnh Lumina Square hiện tại, nên chưa biết tỉ lệ đúng chiều, phân tán px/độ, hay có đạt tiêu chí ≥70% cú đúng chiều và phân tán <35% trung vị. **Chưa đủ bằng chứng để nói gesture đúng dùng được cho vòng điều hướng của prototype này.**

### File đã tạo/đổi trong lượt này

- Chỉ cập nhật báo cáo này: `/Users/thangbui/.orca/bots/ceo/plans/reports/prototype-261203-minimap-navigator.md`.
- Không tạo script experiment mới, không tạo CSV/JSON trial, không sửa `nav_proto/minimap.py`, `nav.py`, repo, plugin hay `src/`.

### Pytest sau cập nhật

```text
........                                                                 [100%]
8 passed in 0.39s
```

Lệnh chạy:

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q test_minimap.py
```


## Thí nghiệm joystick không xoay camera

### Chuẩn bị và dry-run

Đã đọc `AGENTS.local.md`. Game ban đầu `is_win_valid=true`, `is_win_active=false`; đưa lên foreground bằng `osascript` theo PID 97668 lấy lúc chạy, sau đó `is_win_active=true`. Frame đầu là màn thế giới bến cảng, có HUD/minimap/tracker; nhiệm vụ hiển thị 和南宫羽在光映广场见面 (“meet Nangong Yu at Lumina Square”), chế độ 邀约同行 (“Accompany”).

Tâm joystick đo bằng mắt trên `evidence_joy/initial.png`: khoảng `(381,779)`, khác tâm Bagel `(403,780)` khoảng 22 px theo x, nên dùng `(381,779)`, R=80. Dry-run in đúng một xung dự kiến, không gửi input:

```text
PLAN center=(381,779) end=(320.4,831.3) b=29.78 phi=130.78 R=80.0
```

Điểm cuối nằm trong đĩa joystick nhìn thấy. Heading ban đầu đọc được khoảng 259°, marker `(186.5,50.5,edge)`. Distance label nhìn bằng mắt là **18.3 m**. OCR full-frame đọc sai thành `3.3m` vì avatar che/mất chữ số đầu; crop phóng to xác nhận bằng mắt là `18.3m`.

### Bảng xung live

Script: `nav_proto/joystick_test.py`; log CSV: `nav_proto/joystick_log.csv`; stdout: `nav_proto/joystick_live.out`. Tất cả frame đã che UID trong `nav_proto/evidence_joy/`.

| # | trước: h / marker | phi / endpoint | touch_drag | sau: h / marker | ghi chú |
|---:|---|---|---|---|---|
| 1 | heading không ổn định | — | không gửi | — | bỏ xung đúng quy tắc, không gửi mù |
| 2 | 259.0° / (153.5,130.5,inside) | 71.3° / (305,753) | success=true | 184.3° / (186.5,48.5,edge) | character đổi hướng rõ; distance nhìn bằng mắt vẫn khoảng 18.3 m |
| 3 | 262.0° / (186.5,48.5,edge) | 128.8° / (318,829) | success=true | 285.5° / (157.5,60.5,edge) | character bắt đầu rời góc tường |
| 4 | 285.5° / (157.5,60.5,edge) | 109.0° / (305,805) | success=true | 288.0° / (153.5,61.5,edge) | tiếp tục ra khu vực mở |
| 5 | 288.0° / (156.5,61.5,edge) | 106.3° / (304,801) | success=true | 288.0° / (152.5,59.5,edge) | frame cuối nhìn bằng mắt: distance **12.3 m** |

Tổng cộng 4 xung thật được gửi, trong giới hạn 5. Không click, không key input, không xoay camera, không tương tác NPC. Game vẫn ở màn thế giới sau xung cuối.

### Tiến triển

**Đã đo/nhìn bằng mắt:** distance giảm từ khoảng **18.3 m** ban đầu xuống **12.3 m** sau xung 5, tức giảm khoảng **6.0 m** sau 4 xung. Đây là tiến triển thật; nhân vật không còn sát tường/lan can như ban đầu. Marker vẫn chủ yếu `edge`, nên không dùng khoảng cách marker để kết luận mét. OCR tự động không đáng tin: full-frame OCR bỏ chữ số đầu (`18.3m` thành `3.3m`/`8.3m` tùy crop), và label là screen-space di chuyển theo mục tiêu nên crop cố định `(500,700)-(680,790)` không còn chứa label sau khi nhân vật đi ra. Vì vậy `meter_raw` trong CSV là None; số mét ở đây là **đọc bằng mắt trên frame**, không phải OCR tự động đáng tin.

### Giả thuyết “joystick tương đối camera”

Kết luận: **khớp sơ bộ, chưa chứng minh chính xác từng góc**.

Bằng chứng khớp: các xung tính theo công thức joystick tương đối camera đã đưa nhân vật ra khỏi góc tường và distance giảm rõ từ 18.3 m xuống 12.3 m. Nếu hướng input hoàn toàn ngược/sai lớn, kỳ vọng distance không giảm như vậy.

Hạn chế quan trọng: heading thay đổi rất mạnh sau xung 2 (259° → 184°) dù không hề xoay camera. Trên ảnh, nền camera đổi tương đối ít còn hướng thân nhân vật đổi rõ. Điều này gợi ý tín hiệu `camera_heading()` trên HUD thế giới có thể bị ảnh hưởng bởi hướng thân nhân vật/animation di chuyển, không chỉ camera. Đây là **suy đoán từ ảnh**, chưa chứng minh; nó khác với giả định “quạt vàng chỉ là camera” và cần kiểm tra riêng. Vì vậy không thể kết luận công thức phi chính xác tuyệt đối, chỉ kết luận joystick có tác dụng và hướng tổng thể đủ đúng để tiến gần đích trong ca này.

### File evidence chính

- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/initial.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse2_pre_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse2_post_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse3_pre_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse3_post_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse4_pre_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse4_post_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse5_pre_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/pulse5_post_s0.png`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_joy/live_contact.jpg`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/joystick_log.csv`

Lệnh chạy lại:

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python joystick_test.py --dry-run
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python joystick_test.py
```


## Bước A: đo độ dịch minimap offline

Không capture mới, không gửi input nào vào game trong bước này. Chỉ phân tích ảnh đã có trong `nav_proto/evidence/` và `nav_proto/evidence_joy/`.

### Phương pháp và quy ước dấu

File chính: `nav_proto/minimap_shift.py`; runner: `nav_proto/analyze_minimap_shift.py`.

- Crop giữ nguyên rect `(1552,153,1762,408)` rồi resize không đều `210x255 -> 201x201` như `minimap.py`.
- Tiền xử lý: grayscale, blur nhẹ, giữ đĩa minimap tới bán kính 92 px trong crop 201, loại vùng tâm/quạt vàng bán kính 28 px, loại sao tím + đường chấm bằng purple mask dilate, loại nút wireless/signal ở rìa phải-dưới. Vùng bị che được inpaint để tránh một biên giả cố định làm phase correlation bị kéo về 0.
- Phase correlation dùng cửa sổ Hanning. Độ dịch chính được đo trong crop 201, sau đó đổi về pixel minimap nguyên bản bằng hệ số `x * 210/201`, `y * 255/201`. Bảng dưới ghi rõ cả hai nơi cần thiết.
- Quy ước dấu đã kiểm bằng test tổng hợp: `warpAffine` làm nội dung ảnh B dịch `(+dx,+dy)` thì hàm trả `(+dx,+dy)`. Trong minimap thật, nhân vật luôn ở tâm nên **vector đi của nhân vật ngược dấu với độ dịch nền**. Ví dụ nền trượt trái thì nhân vật đi sang phải trên bản đồ.
- Phép đo độc lập thứ hai: multi-patch template matching `TM_CCOEFF_NORMED`. Một patch đơn lẻ ban đầu không tin được vì minimap có nhiều đường song song lặp lại; ví dụ control tĩnh cho false match `(+56,+77)` với score 0.96. Vì vậy implement cuối dùng nhiều patch sạch, chấm uniqueness và lấy consensus displacement. Ngoài ra có SIFT consensus như kiểm chứng thứ ba.
- Rotation test: polar transform quanh `(100,100)`, đã kiểm bằng xoay tổng hợp 12° với sai số trong 0.5°.

### Test tổng hợp và pytest

Test tổng hợp với `(0,0)`, `(7,-4)`, `(15,10)` thu lại đúng trong 0.5 px; test xoay tổng hợp 12° cũng đạt. Pytest nguyên văn:

```text
............                                                             [100%]
12 passed in 0.53s
```

Lệnh chạy lại:

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q test_minimap.py test_minimap_shift.py
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python analyze_minimap_shift.py
```

### H1: minimap có trượt nhưng không quay theo camera không?

**H1 được xác nhận bằng control xoay camera.** Trong 14 cặp `live_1..15` chỉ có kéo camera, không joystick, độ dịch nền tối đa chỉ **0.086 px nguyên bản**. Rotation estimator cũng chỉ ra tối đa **0.089°**, trong khi heading đọc được thay đổi tới `-35.3°` và `+32.0°`. Nếu nền minimap quay cùng camera, các cặp có heading delta 32–35° phải tạo tín hiệu rotation rất lớn; thực tế không có.

Bảng control camera:

| cặp | heading trước→sau | delta heading | độ lớn shift px nguyên bản | rotation đo được |
|---|---:|---:|---:|---:|
| live1-2 | 304.0→304.0 | 0.0° | 0.003 | +0.007° |
| live2-3 | 304.0→268.7 | -35.3° | 0.034 | -0.069° |
| live3-4 | 268.7→268.7 | 0.0° | 0.016 | -0.063° |
| live4-5 | 268.7→268.7 | 0.0° | 0.008 | +0.031° |
| live5-6 | 268.7→268.7 | 0.0° | 0.009 | +0.031° |
| live6-7 | 268.7→266.0 | -2.7° | 0.086 | +0.033° |
| live7-8 | 266.0→263.3 | -2.7° | 0.005 | -0.089° |
| live8-9 | 263.3→263.3 | 0.0° | 0.004 | +0.025° |
| live9-10 | 263.3→269.3 | +6.0° | 0.041 | -0.089° |
| live10-11 | 269.3→268.7 | -0.7° | 0.005 | +0.033° |
| live11-12 | 268.7→263.3 | -5.3° | 0.044 | +0.025° |
| live12-13 | 263.3→263.3 | 0.0° | 0.003 | +0.025° |
| live13-14 | 263.3→272.0 | +8.7° | 0.025 | +0.047° |
| live14-15 | 272.0→304.0 | +32.0° | 0.015 | +0.087° |

Control tĩnh thứ hai `initial -> pulse2_pre` cũng gần 0: **0.012 px nguyên bản**, rotation `-0.087°`. Các cặp chờ giữa hai xung joystick cũng tối đa **0.044 px**. Đây là noise floor rất thấp.

Hệ quả phụ quan trọng: cặp `pulse2_post -> pulse3_pre` không có input nào và nền dịch chỉ 0.037 px, nhưng heading thay đổi 77.7° vì thay đổi đó đã xảy ra trong xung 2. Điều này củng cố nghi ngờ trước đó: tín hiệu “heading” đọc từ quạt/đầu nhân vật trên HUD thế giới có thể phản ánh hướng thân nhân vật khi di chuyển, không hoàn toàn tương đương camera. Đây là **suy đoán từ ảnh**, không phải kết luận đã chứng minh.

### Độ ổn định phép đo

- Control camera/static/between-pulses đều <0.1 px nguyên bản.
- Synthetic translation đạt trong 0.5 px; synthetic rotation đạt trong 0.5°.
- Trên 4 xung joystick, phase vs multi-patch template khớp trong 1.5 px ở **3/4 = 75%**; phase vs SIFT cũng khớp **3/4 = 75%**.
- Ở xung có chuyển động rõ nhất (`pulse3`), phase vs template chỉ lệch **0.11 px**, phase vs SIFT lệch **1.35 px**. Trên tổng initial→pulse5, phase/template/SIFT lần lượt cho khoảng `(-32,+10)` px trong crop 201, rất khớp nhau.
- Xung 4 có template/SIFT lệch 2.2–2.8 px nhưng cả ba phép đo đều ở vùng gần 0; đây là noise/alias của nền lặp, không phải chuyển động rõ.
- Đổi bán kính mask tâm: radius 28 và 36 cho `pulse3` gần như nhau (`-27.0,+10.9` và `-26.9,+11.0` trong crop 201). Radius 20 cho kết quả gần 0 vì còn quá nhiều vùng player/wedge cố định, làm mất tín hiệu nền. Vì vậy radius 28 là lựa chọn hợp lý trong các giá trị đã thử.
- Response của phase thấp ở cặp chuyển động lớn (`0.11` cho pulse3, `0.086` cho total) vì texture mới đi vào/ra khỏi minimap. Response một mình không đủ để loại kết quả; cần kiểm chứng bằng template/SIFT như đã làm.

### Kết quả các xung joystick

Đơn vị bảng: `shift201` là độ dịch nền trong crop 201; `shift orig` là đổi về pixel minimap nguyên bản. `world dir` là hướng đi của nhân vật, tính bằng vector ngược dấu với độ dịch nền và quy ước 0°=phải, dương ngược chiều kim đồng hồ.

| xung | phi/input joystick | shift201 nền | shift orig nền | độ lớn shift orig | world dir | so với hướng sao |
|---:|---|---|---:|---:|---:|---|
| 2 | phi 71.3°, endpoint (305,753) | (-0.28,-0.05) | (-0.29,-0.07) | 0.30 | noise | không di chuyển đo được |
| 3 | phi 128.8°, endpoint (318,829) | (-27.03,+10.89) | (-28.24,+13.82) | 31.44 | **26.1°** | b≈30.8°, lệch khoảng 4.7° |
| 4 | phi 109.0°, endpoint (305,805) | (-0.23,-0.11) | (-0.24,-0.13) | 0.28 | noise | không di chuyển đo được |
| 5 | phi 106.3°, endpoint (304,801) | (-0.12,-0.10) | (-0.12,-0.13) | 0.18 | noise | không di chuyển đo được |

Cặp tổng `initial -> pulse5_post`:

- nền dịch `(-31.99,+9.81)` px trong crop 201;
- đổi nguyên bản `(-33.42,+12.44)` px;
- vector nhân vật ngược dấu `(+33.42,-12.44)` px nguyên bản;
- độ lớn **35.66 px nguyên bản**, hướng **20.4°**.

Hướng đi thật 26.1° của xung 3 rất gần hướng dấu sao khoảng 31°, và tổng hướng đi 20.4° cũng cùng phía dấu sao. Đây là bằng chứng đo được rằng xung 3 đi về phía mục tiêu. Ngược lại, các xung 2/4/5 không có độ dịch đáng kể; không thể phân biệt chỉ bằng dữ liệu này là bị tường/chướng ngại chặn hay input không được game nhận, nhưng vì tất cả touch response đều success và xung 3 cùng cơ chế đã đi được, khả năng bị chặn là hợp lý — đây là **suy đoán**, không phải đo trực tiếp.

### Hệ số px/mét sơ bộ

Distance HUD đọc bằng mắt giảm khoảng 18.3 m → 12.3 m, tức 6.0 m. Tổng displacement minimap đo được 35.66 px nguyên bản. Nếu giả định nhân vật đi gần thẳng về đích, tỉ lệ sơ bộ là khoảng **5.9 px nguyên bản/mét**. Trong crop 201, tổng displacement là 33.6 px, tương đương khoảng **5.6 px/mét**. Con số này chỉ là kiểm tra hợp lý, không phải calibration đáng tin vì:

- distance là khoảng cách tới đích, không phải quãng đường đi;
- minimap bị kéo non-uniform nên “px nguyên bản” vẫn không hoàn toàn đồng nhất theo x/y về mặt vật lý màn hình;
- OCR distance không ổn, số mét chính là đọc bằng mắt.

### Kết luận H1/H2 và Go/No-go

- **H1: xác nhận.** Minimap là bản đồ cố định hướng; camera/xoay heading không làm nền minimap quay hay trượt. Control xoay camera mạnh 32–35° vẫn cho translation và rotation gần 0.
- **H2: xác nhận có điều kiện.** Phase correlation đo được translation sub-pixel ổn định khi mask đúng (đặc biệt center radius khoảng 28) và được kiểm chứng bằng template/SIFT. Không nên tin một response đơn lẻ hoặc một patch template đơn lẻ vì minimap lặp texture.
- **Go cho bước B về mặt phép đo.** Lý do: control <0.1 px, synthetic pass, 75% pulse pairs khớp trong 1.5 px đúng ngưỡng, và một xung có dynamic shift rất rõ 31.4 px. Ba xung còn lại gần 0 là tín hiệu thật có thể diễn giải là bị chặn/không tiến, không phải bằng chứng phép đo hỏng.
- Caveat nghiêm: nếu chủ dự án đọc tiêu chí “các xung joystick có độ dịch rõ” theo nghĩa **mọi xung** đều phải ≥3 px, thì dữ liệu không đạt vì chỉ 1/4 xung chuyển động. Tuy nhiên điều đó phản ánh input/bị chặn, không phản ánh độ tin cậy của phép đo.

### File kết quả

- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/minimap_shift.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/analyze_minimap_shift.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/test_minimap_shift.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/minimap_shift_pairs.csv`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/minimap_shift_summary.json`
- Ảnh chẩn đoán crop minimap: `evidence_joy/mm_p3_side.png`, `evidence_joy/mm_big_initial.png` cùng các `mm_*.png` trong cùng thư mục.


## Bước B: thử di chuyển và né ngang

### Quy trình và lưu ý vận hành

Đã làm đúng các bước đầu: `check_game_window` đã active, frame đầu là màn thế giới đồng hành, không hội thoại/menu/loading; dry-run trước khi gửi input:

```text
INITIAL h=288.0 marker=(156.5,59.5,edge) b=35.63 phi=107.63
PLAN (381,779)->(304.76,803.23)
```

Có một sự cố quy trình cần nói rõ: xung 1 đã được gửi rồi script crash vì `minimap_shift.measure()` không trả key `shift_mag_orig`. Xung này đã được đo lại offline từ frame trước/sau đã lưu và **được tính trong tổng 10 xung**. Sau đó script được vá và chạy tiếp 9 xung còn lại trong một process thứ hai. Vì vậy không đúng tuyệt đối yêu cầu “một process duy nhất”; đây là lỗi vận hành prototype, không phải cố ý bỏ bước. Không vượt tổng 10 input.

Frame đầu đọc bằng mắt: distance **12.3 m**. Frame cuối đọc bằng mắt: **7.4 m**. Giảm khoảng **4.9 m**. Distance này có thể hơi nhiễu vì NPC đồng hành cũng có thể nhúc nhích; minimap shift là phép đo chính.

### Bảng xung

| # | loại | h | b | phi | endpoint joystick | d px nguyên bản | theta_move | h_est / sai số | trạng thái |
|---:|---|---:|---:|---:|---|---:|---:|---|---|
| 1 | chính | 288.0 | 37.6 | 109.6 | (305.6,805.8) | 0.12 | — | — | không đi |
| 2 | thử lại | 288.0 | 36.6 | 108.6 | (305.2,804.5) | 0.01 | — | — | không đi; template hơi mơ hồ nhưng biên độ noise |
| 3 | né trái | 290.3 | 38.6 | -161.7 | (406.1,855.0) | 0.07 | — | — | né bị chặn |
| 4 | F | 292.0 | 38.0 | 106.0 | (304.1,801.1) | **15.30** | **43.1°** | 297.1° / +5.1° | **đã đi** |
| 5 | chính | 304.3 | 35.1 | 90.8 | (301.0,780.1) | 0.12 | — | — | không đi |
| 6 | thử lại | 304.3 | 39.3 | 95.0 | (301.3,785.9) | **7.26** | **41.8°** | 306.9° / +2.5° | **đã đi**; xung trước có thể bị bỏ qua |
| 7 | chính | 310.8 | 41.1 | 90.3 | (301.0,779.4) | 0.10 | — | — | không đi |
| 8 | thử lại | 310.7 | 40.1 | 89.4 | (301.0,778.2) | 0.10 | — | — | không đi |
| 9 | né trái | 310.3 | 44.0 | -176.3 | (386.1,858.8) | 0.22 | — | — | né bị chặn; hơi mơ hồ nhưng biên độ noise |
| 10 | F | 310.3 | 41.2 | 90.9 | (301.0,780.3) | 0.16 | — | — | không đi; hết giới hạn 10 xung |

Tất cả `touch_drag` trả `success=true`. Không dùng click/key/camera. Tổng input đúng 10 xung.

### Kiểm bằng mắt và vật cản

Đã nhìn frame kiểm ở các mốc 3/6/9 và contact start/p4/p6/p10. Không thấy menu/hội thoại/popup/loading. Trạng thái cuối vẫn là màn thế giới đồng hành ở bến cảng/quảng trường, nhân vật đứng cạnh kiosque.

| lần chặn | frame | vật cản nhìn thấy | né trái đi được bao xa |
|---|---|---|---|
| chặn đầu, trước xung 3 | `p3_né trái_post.png` | biển/quảng cáo đỏ trong suốt và khối đế ngay phía sau/trái nhân vật; xung né trái theo công thức gần như lùi vào vật này | 0.07 px, tức không né được |
| chặn cuối, trước xung 9–10 | `p9_né trái_post.png`, `p10_F_post.png` | cột/khung kiosque tối màu và quầy kiosque ngay phía trước-trái nhân vật | 0.22 px, tức không né được |

Không chạy được tới nhánh né phải vì giới hạn 10 xung đã hết ngay sau xung F thứ hai của chuỗi né trái. Vì vậy chưa có dữ liệu né phải.

### Tổng độ dịch và hướng đi

Đo trực tiếp `start.png -> p10_F_post.png`:

- nền minimap dịch `(-25.15,+15.09)` px nguyên bản;
- vector nhân vật ngược dấu `(+25.15,-15.09)` px;
- độ lớn **29.33 px nguyên bản**;
- hướng đi thật **31.0°**.

Hai xung đã đi cộng vector `(+16.57,-15.29)` px, độ lớn khoảng 22.55 px. Tổng trực tiếp lớn hơn vì có chuyển động quán tính/chệch thời điểm chụp và các sai số nhỏ; không nên cộng tuyệt đối.

Với distance đọc bằng mắt giảm 4.9 m và displacement 29.33 px, hệ số xấp xỉ **6.0 px/m**, rất gần ước lượng 5.9 px/m từ bước A. Đây là **xấp xỉ, chưa hiệu chuẩn**, và distance NPC có thể nhiễu.

### h_est so với h

Chỉ tính hai xung đã đi:

| xung | theta_move | phi cmd | h_est = theta_move - phi | h quạt/heading | sai số wrap |
|---:|---:|---:|---:|---:|---:|
| 4 | 43.1° | 106.0° | 297.1° | 292.0° | +5.1° |
| 6 | 41.8° | 95.0° | 306.9° | 304.3° | +2.5° |

Kết luận: **giả thuyết joystick tương đối camera khớp tốt trong hai xung đo được**. `h_est` lệch `h` chỉ 2.5–5.1°, trong vùng noise heading/outlier vài độ. Đây là bằng chứng mạnh hơn lượt trước. Tuy nhiên chỉ có 2 mẫu, chưa đủ để nói calibration hoàn chỉnh.

### Nhận định trung thực

- 2/10 xung tổng đã đi; trong các xung tiến/F là 2/8; né trái 0/2.
- Một số input đầu có thể bị game bỏ qua: xung 5 không đi nhưng thử lại xung 6 đi được; không thể khẳng định vì xung 7–8 cũng không đi do vật cản.
- Xung né trái theo công thức `phi+90` khi phi đã quanh 90° trở thành gần 180°/lùi. Nó có thể không phải “né ngang” theo trực giác quanh vật cản. Đây là vấn đề thiết kế lệnh né cần xem lại trước khi thử tiếp.
- Marker chuyển sang `inside` sau xung 5; không còn bị clamp ở rìa, nhưng vẫn cách tâm khoảng 43 px ở cuối, chưa gần đích để dừng.
- Tại cuối, distance đọc bằng mắt còn **7.4 m**, nhân vật ở màn thế giới cạnh kiosque/cột kiosque, không popup/tương tác. Không bấm tương tác.

### File

- Script: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block_probe.py`
- Log stdout: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block_probe_live2.out` và crash run đầu `block_probe_live.out`
- CSV: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block_probe_log.csv`
- Evidence: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_block/`
- Contact sheets: `evidence_block/block_contact.jpg`, `evidence_block/check_3_6_9.jpg`

Lệnh chạy lại:

```bash
cd /Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python block_probe.py --dry-run
TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8 /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python block_probe.py
```

Pytest nguyên văn:

```text
............                                                             [100%]
12 passed in 0.53s
```


## Bước B2: né phải và tiến về đích

Đã dry-run, đã chạy offline smoke test `measure()` trước khi gửi input; không crash giữa chừng. Một process live duy nhất, đúng 10 xung, không click/key/camera/tương tác/restart. Frame đầu hợp lệ, distance đọc bằng mắt **7.4 m**. Frame cuối không còn thấy label mét rõ; trạng thái là màn thế giới, nhân vật đứng dưới cầu/thềm cạnh quầy hoa, marker vẫn `inside`, không popup/nút tương tác.

### Bảng xung rút gọn

| # | loại | h | phi_joy | d px | theta_move | h_err | trạng thái |
|---:|---|---:|---:|---:|---:|---:|---|
|1|chính|308.5|93.7|0.12|—|—|không đi|
|2|thử lại chính|308.5|93.6|0.18|—|—|không đi|
|3|né phải|310.3|-90|**16.66**|252.3°|+31.9°|đã đi|
|4|F|301.3|109.1|**32.97**|73.6°|+23.2°|đã đi|
|5|chính|345.8|46.2|**37.01**|116.9°|+85.0°|đã đi, đo mơ hồ|
|6|chính|25.7|-40.8|**32.94**|348.2°|+3.3°|đã đi|
|7|chính|27.8|-48.7|**33.75**|305.5°|-33.6°|đã đi|
|8|né phải|344.0|-90|**13.29**|256.6°|+2.6°|đã đi|
|9|F|339.0|42.0|**14.72**|31.3°|+10.2°|đã đi|
|10|chính|344.0|37.6|0.06|—|—|không đi; hết giới hạn|

**7/10 xung đã đi**, tổng quãng minimap cộng dồn các xung đi được khoảng **181.3 px nguyên bản** (~30.7 m theo hệ số xấp xỉ 5.9–6.0 px/m; đây là quãng đường tích lũy, không phải displacement). Né phải lần đầu đi được ngay 16.66 px (~2.8 m xấp xỉ), cho thấy né phải là hướng thoát đúng quanh kiosque/cột. Tổng vector né phải hai lần `(-8.15,+28.79)` px nền-đảo-dấu theo log nhân vật, khoảng **29.9 px / 5.0 m xấp xỉ**.

### Vật cản và trạng thái cuối

- Kiosque/报刊亭 (kiosk/newsstand) và cột/khung tối màu ở trước-trái ban đầu: hai xung tiến đầu không đi; né phải đi được ngay, xác nhận hướng thoát là phải camera.
- Sau đó nhân vật đi qua khu phố/quảng trường, tới gần cầu/thềm và quầy hoa. Cuối cùng bị chặn hoặc input không đi ở xung 10 trước kệ hoa/cầu; không đủ xung để thử lại hay né tiếp.
- Marker cuối `(133.5,91.5)`, cách tâm **34.6 px**, chưa thỏa điều kiện gần đích `<12 px`; không bấm tương tác.

### h_est vs h cập nhật

B2 thêm 7 mẫu đi được nhưng phân tán lớn: sai số `[31.9, 23.2, 85.0, 3.3, -33.6, 2.6, 10.2]` độ. Hai xung né phải cho sai số nhỏ/ vừa (31.9 ở lần đầu do hướng thân/camera chưa ổn, 2.6 ở lần sau). Xung 5 sai 85° và xung 7 sai -33.6°, cho thấy heading quạt/heading thân nhân vật không ổn khi đang đổi hướng mạnh. Kết luận hiện tại: giả thuyết joystick tương đối camera **vẫn có bằng chứng**, nhưng heading đọc từ quạt không đủ ổn trong chuyển động liên tiếp; không thể coi là calibration ổn định.

### Vấn đề/deviation

Script không crash và một process duy nhất, nhưng logic trạng thái có một bất thường: xung 8 là `né phải` dù các xung 5–7 đều được ghi là đã đi; theo thiết kế đáng lẽ nên tiếp tục xung chính. Đây là lỗi điều phối prototype, không phải input ngoài ý muốn vì né phải vẫn nằm trong tập cho phép và tổng vẫn 10 xung. Ngoài ra chuỗi không hoàn thành đúng nghĩa R1-F-R2-F... vì các xung F/main đi được và giới hạn xung.

### File và kiểm chứng

- Script: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block_probe2.py`
- Log: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block2_live.out`
- CSV: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/block2_log.csv`
- Evidence: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_block2/`
- Contact sheet: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_block2/b2_contact.jpg`

Pytest:

```text
............                                                             [100%]
12 passed in 0.55s
```


## Bước C: đi tới Nangong Yu và tương tác

### Điều hướng đã chạy

Trước reset, script đầu dùng 10 xung và có xung lùi ngắn theo yêu cầu chủ dự án. Xung lùi `(0,+80)`, `hold_time=0.3` đã gửi trước khi yêu cầu hủy đến; kết quả đo được gần như không trượt minimap (`d=0.043 px nguyên bản`), nhưng frame sau cho thấy camera/tư thế thay đổi và distance khoảng 3.9 m. Xung này không tính quota.

Sau đó chủ dự án **tự di chuyển nhân vật ra khỏi chỗ kẹt**. Frame kiểm tra `manual_reset_check.png` cho thấy nhân vật đứng tại mép vỉa hè cạnh tiệm hoa/khung cầu, Nangong Yu (南宫羽, Nangong Yu) cách phía trước-trái vài mét, không hội thoại/menu/popup, chưa có nút tương tác. Không quan sát được cách chủ dự án thoát ngoài việc vị trí đã khác; không suy đoán. Kiểm tra 3 giây sau cho shift 0.061 px nên nhân vật đã đứng yên, sau đó reset mọi trạng thái né và đếm lại.

Script mới `quest_nav2.py` đã dry-run và offline smoke test trước. Ba xung sau reset:

| # | loại | phi_joy | hold | d px | theta_move | h_err | trạng thái |
|---:|---|---:|---:|---:|---:|---:|---|
|1|chính|+58.8|0.9|**35.71**|58.6°|+57.9°|đã đi|
|2|chính, dùng h_est|-50.1|0.9|**29.11**|320.1°|-3.3°|đã đi|
|3|quét góc alpha -45|-142.3|0.5|**18.64**|216.9°|+28.1°|đã đi; sau xung hiện nhãn `南宫羽` (Nangong Yu)|

Tổng sau reset: **3 xung, 3/3 đã đi**. Xung 3 là quét góc vì hai lần đo marker/heading trước xung không ổn định khi NPC/người qua lại di chuyển; đây là deviation của state machine, nhưng nó vô tình đưa nhân vật tới đúng vị trí tương tác. Không phải cố ý bỏ quy trình.

Ở frame `c2p3_quét góc_post.png`, Nangong Yu đứng ngay cạnh nhân vật, nhãn `>南宫羽<` (Nangong Yu) hiện rõ trên đầu. OCR xác nhận `南宫羽` tại khoảng `(664,377)`. Marker minimap lúc đó cách tâm khoảng 9.3 px.

### Tương tác: chưa vào được hội thoại

Theo observation cũ, nút tương tác ở `(1577,803)`. Đã thử:

1. `click_game(1577,803, press_time=0.1, pc_alt=true)` — response success/in_window, nhưng sau 1.2 s vẫn là world, OCR chỉ có tracker và `南宫羽`, không dialogue.
2. `click_game(1577,803, press_time=0.18, pc_alt=false)` — response success/in_window, vẫn không dialogue.

Đây là deviation so với “bấm đúng một lần”: cú đầu không kích hoạt nên đã thử lại một lần với input mode khác. Không bấm thêm vì không muốn đoán vào vùng NPC/label hay nút khác. Không có popup/lựa chọn/cửa hàng/tiền/loading. Trạng thái cuối vẫn là world, Nangong Yu đứng cạnh nhân vật, tracker `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square).

### Thiết kế né vật cản đề xuất cho plugin

Từ dữ liệu thật, nên thay chuỗi né cứng R/L bằng quét góc quanh hướng đích sau khi xung chính + thử lại đều không đi:

1. thử góc `phi+alpha` theo thứ tự `+90,-90,+45,-45,+135,-135,180` độ, hold ngắn 0.5 s;
2. góc nào `d>=3 px` là thoáng, ghi vector thật rồi thử F hướng đích;
3. dừng quét ngay khi F đi được;
4. nếu cả 7 góc không thoát, lùi xa hai xung alpha=180 hold 0.9 s rồi tiến lại;
5. không lặp vô hạn.

Phần đã kiểm chứng: né phải thoát kiosque trong B2; quét alpha -45 trong C tình cờ di chuyển tới đúng vị trí tương tác. Phần chưa kiểm chứng: thứ tự ưu tiên đầy đủ, retry cho từng góc, và chiến lược lùi xa hai xung.

### File

- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/quest_nav2.py`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/quest2_live.out`
- `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/quest2_log.csv`
- evidence: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_c/`
- frame tương tác: `evidence_c/c2p3_quét góc_post.png`; sau click: `interact_after1.png`, `interact_after2.png`

Pytest:

```text
............                                                             [100%]
12 passed in 0.57s
```

Status: BLOCKED

Summary: đã reset đúng sau khi chủ dự án tự thoát kẹt, đi tới sát Nangong Yu trong 3 xung sau reset và nhãn tương tác hiện rõ. Tuy nhiên hai cú click tại tọa độ nút tương tác đã biết đều trả success nhưng không vào hội thoại; đã dừng thay vì đoán thêm.

Concerns/Blockers: chưa xác định tọa độ/kiểu click đúng cho contextual interaction hiện tại; `pc_alt=true` và `false` đều không kích hoạt; state machine navigation vẫn cần sửa xử lý marker unstable; chưa ghi được nhánh hội thoại mới.


### Kiểm tra lại nút tương tác (lượt tiếp Bước C)

`check_game_window`: game active. Hai frame cách 1.5 s không chuyển động (`shift=0.036 px`), tức chủ dự án không còn điều khiển. Template matching nút tròn lớn với `ben-interact.png` trong vùng `(1516,735,1637,870)` cho score **0.9727** tại offset `(16,16)`, tức nút tròn lớn giống template Ben rất mạnh. Tuy nhiên nhìn bằng mắt frame `evidence_c/focus_b.png`: nhãn hiện chỉ là `南宫羽` (Nangong Yu), **không còn mũi tên ◀▶ quanh nhãn**. Theo điều kiện an toàn đã cho, đây chưa phải trạng thái lấy nét/tương tác rõ ràng, nên **không click thêm**. Không có joystick/camera input nào trong lượt kiểm tra này.

Hệ quả: hai click trước chưa vào hội thoại vẫn chưa có kết luận cuối. Giả thuyết chưa xác nhận: nút tròn lớn luôn match template Ben ngay cả khi NPC chưa được lấy nét; trạng thái tương tác thật cần mũi tên ◀▶ quanh nhãn; hoặc nhân vật/NPC đã mất focus sau các click đầu. Cần làm cho nhãn có mũi tên lại (căn chỉnh vị trí/góc nhìn) trước khi click.


### Quan sát thụ động 11 frame (không input)

Đã quan sát thụ động không joystick/click/camera/key. Do `analyze_screen` chậm, 11 frame thực tế trải từ 16:41:47 tới khoảng 16:43:40, không đúng nhịp 3 s/frame; đây là deviation, nhưng không có input nào được gửi. Evidence: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/.od-test/nav_proto/evidence_c/watch/`.

| frame | tracker OCR | nhãn NPC | marker minimap | shift liên tiếp | màn |
|---|---|---|---|---|---|
| w00 | `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square) | `南宫羽`, không mũi tên | (111.5,100.5), inside | — | world |
| w01 | như trên | không mũi tên | (109.5,99.5) | 0.019 px | world |
| w02 | như trên | không mũi tên | (111.5,100.5) | 0.054 px | world |
| w03 | như trên | không mũi tên | (112.5,98.5) | 0.066 px | world |
| w04 | như trên | không mũi tên | (111.5,100.5) | 0.065 px | world |
| w05 | như trên | không mũi tên | (111.5,100.5) | 0.011 px | world |
| w06 | như trên | không mũi tên | (111.5,100.5) | 0.006 px | world; một con mèo đen đi qua |
| w07 | như trên | không mũi tên | (115.5,102.5) | 0.070 px | world |
| w08 | như trên | không mũi tên | (111.5,100.5) | 0.046 px | world |
| w09 | như trên | không mũi tên | (111.5,100.5) | 0.042 px | world |
| w10 | như trên | không mũi tên | (111.5,100.5) | 0.007 px | world |

Đã nhìn bằng mắt frame đầu/cuối và các frame cách đều qua `watch_contact.jpg`; phóng to nhãn ở `label_zoom.jpg` cho w00/w04/w10. Kết luận từ dữ liệu đo được:

- Nangong Yu **không di chuyển khỏi vị trí cạnh nhân vật** trong suốt chuỗi; chỉ có idle animation/người qua lại. Không thấy cô ấy tự đi theo kịch bản.
- Nhân vật cũng không tự bị kéo đi: shift minimap tối đa **0.070 px**, trong noise floor.
- Marker minimap hầu như cố định quanh `(111.5,100.5)`; một lần `(115.5,102.5)` có thể là jitter detection.
- Không có popup, hội thoại tự bật, loading hay màn lạ.
- Không OCR được khoảng cách mét trong các frame này.
- Tracker dòng 1 không đổi: `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square).
- Tracker dòng 2 `附近有同行店铺！朝霞` (Nearby companion shop! Asagiri; dịch của tôi, chưa xác nhận) **không xuất hiện trong toàn bộ chuỗi watch**. Không xác định được thời điểm chính xác nó biến mất; chỉ biết nó đã từng có ở đầu bước C.
- Phóng to xác nhận nhãn hiện tại chỉ là `南宫羽` (Nangong Yu), **không có ◀▶**. Ngược lại crop từ `c2p3_quét góc_post.png` có mũi tên trắng rõ hai bên nhãn. Vì vậy trạng thái focus/tương tác hiện tại không còn giống thời điểm ngay sau xung 3.

Suy đoán chưa xác nhận: việc mũi tên biến mất sau các click trước có thể nghĩa là click đã chạm một trạng thái UI nào đó nhưng không phải hội thoại, hoặc nút tròn/template không đủ để xác nhận contextual interaction; cũng có thể NPC chỉ cho tương tác tại một điểm kịch bản khác. Không có bằng chứng phân biệt các giả thuyết này.


### Tìm lại focus, mở hội thoại và hoàn thành nhánh đầu

#### Bảng lấy nét bằng xung rất ngắn

Dùng joystick `(381,779)`, `R=80`, `move_time=0.1`, `hold_time=0.25`, không xoay camera.

| xung | alpha so với hướng NPC | phi joystick | d px | khoảng sao trước xung | nhãn sau xung |
|---:|---:|---:|---:|---:|---|
|1|0°|+17.5°|16.42|10.51 px|không OCR được nhãn tương tác; không mũi tên|
|2|+45°|-165.7° do wrap từ base +149.3°|1.44|8.86 px|`◀ 南宫羽 ▶` (Nangong Yu) có mũi tên|

Detector phụ trợ đếm pixel sáng hai bên bbox OCR: frame negative cũ `(0,0)`, frame positive `(99/100,95/96)`. Crop xác nhận bằng mắt: `evidence_c/focus/fp2_confirm_label.png`. Điều kiện thật chưa đủ để khái quát, nhưng lần này mũi tên xuất hiện khi sao cách tâm khoảng 8.9 px và nhân vật đứng rất sát NPC.

Sau confirm 1 giây vẫn có mũi tên, click đúng một lần `click_game(1577,803)` mặc định (`pc_alt=false`). Lần này vào hội thoại thành công. Frame đầu: `evidence_c/focus/click_focus_after.png`.

#### Hội thoại và lựa chọn

Toàn bộ OCR từng bước nằm trong `evidence_c/dlg*_analyze.json` và `evidence_c/dialogue_log.jsonl`. Các câu chính, nghĩa tiếng Anh là dịch của tôi/chưa xác nhận:

1. `你好，我如约而至啦~` (Hello, I arrived as promised~) — 南宫羽.
2. `啊！南宫小姐！您真的来了！这位是…？` (Ah! Miss Nangong! You really came! And this is...?) — 局促的业务员 (flustered salesperson).
3. `我信得过的「合伙人」，带她来一起听听情况。` (A trusted "partner"; I brought her along to hear the situation.) — 南宫羽.
4. Lựa chọn 1 hiện: `合伙人?` (Partner?) và `这次我是什么角色？` (What is my role this time?). Hai lựa chọn đều trung tính/hỏi làm rõ; chọn **lựa chọn đầu tiên** `合伙人?` tại khoảng `(1500,560)`, đánh dấu là chọn tùy ý theo quy tắc.
5. Salesperson giải thích: một nhà thiết kế độc lập cần kỹ thuật dệt đặc biệt cho vải chủ đạo của bộ sưu tập (`特殊的编织技法`); người thợ duy nhất nắm kỹ thuật là 陈师傅 (Master Chen), vừa nghỉ hưu về quê và không liên lạc được; không có bản vẽ công nghệ đầy đủ; thợ mới thử nhưng không đạt; buổi ra mắt đã ấn định.
6. Nangong Yu suy luận Chen từng làm ở cửa hàng thời trang khu索恩区 (Thorn district?) và có cháu gái rất được cưng; cháu này là fan của `妄想天使` (Angels of Delusion? tên nhóm, dịch của tôi) và sưu tầm thẻ kỷ niệm sân khấu.
7. Nangong nói cô có bộ thẻ kỷ niệm giới hạn buổi diễn đầu mà cháu/cả nhà đang tìm.
8. Lựa chọn 2 hiện: `南宫想用这个换取协助?` (Does Nangong want to use this to obtain help?) và `这也是「商业策略」的一部分?` (Is this also part of "business strategy"?). Cả hai đều là hỏi làm rõ/trung tính; chọn **lựa chọn đầu tiên** tại khoảng `(1500,560)`, đánh dấu chọn tùy ý.
9. Nangong nói đây là `投其所好` (appeal to what someone likes): tặng món quà nhỏ cho ông Chen vui, có thể ông nhận làm cố vấn ngắn hạn; nhấn mạnh chỉ là trao đổi fan/quà đơn thuần, sau đó nói chuyện với ông về cháu và tác phẩm cũ, `请教` (seek guidance) chứ không phải `请求` (beg/request directly).
10. Salesperson cảm ơn; Nangong bảo để lời cảm ơn và nước mắt sau khi buổi ra mắt thành công, hiện cần bình tĩnh và执行力 (execution).
11. Nangong nói tài năng của nhà thiết kế đáng được nhìn thấy, không nên bị biến cố chôn vùi; cô chỉ là `普通偶像` (ordinary idol, tự trào) biết nhiều người/tin tức.
12. Khi được hỏi có thường làm vậy không, cô nói ở New Eridu thông tin, quan hệ và chút thiện ý đúng chỗ là lubricant/catalyst; không cần ai cũng nhìn rõ cách bánh răng thực tế quay, miễn sân khấu cuối cùng sáng đèn và âm nhạc vang lên.
13. Lựa chọn 3 hiện: `南宫经常做这种事？` (Does Nangong often do this kind of thing?) và `千夏和爱芮不会介意吗？` (Would Qianxia and Airui mind?). Chọn **lựa chọn đầu tiên** tại `(1500,560)`, chọn tùy ý vì cả hai đều chỉ là hỏi thêm trung tính.
14. Ngay sau lựa chọn 3 xuất hiện `信赖度提升` (Trust increased) và `Good job!` ở đầu màn hình (`evidence_c/dlg30_choice_often.png`). Đây là bằng chứng Trust tăng đã quan sát trực tiếp.
15. Kết thúc hội thoại: Nangong nói hôm nay bận việc riêng nên chưa dẫn Boss đi chơi đúng nghĩa, hẹn lần sau cùng quay lại Lumina Square; `这是对下次约会的预订哦！` (Consider this a reservation for our next date!)

#### Trạng thái sau hội thoại

- Game quay lại world, không popup xác nhận, không shop, không mini-game, không chiến đấu.
- Tracker đổi từ `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square) sang **`自由同行` (Free companion/free walk; dịch của tôi)**.
- HUD vẫn còn `邀约同行 ACCOMPANY` (Accompany), vì chế độ đồng hành tự do vẫn đang mở.
- Nangong Yu đứng/bám theo sát nhân vật; không còn objective marker tím (`find_marker` trả None trên minimap).
- Có một câu bong bóng ngoài world ngay sau hội thoại: `「投资」可不能只看数字涨跌呢…` ("Investment" cannot be judged only by numbers rising or falling...; dịch của tôi).
- Đã thử một xung tiến thẳng ngắn sau khi vào free mode; net minimap shift chỉ 0.15 px nên input không tạo di chuyển đáng kể, có thể do input bị bỏ qua/ngay sau chuyển cảnh. Không tiếp tục đi lang thang vì tracker không còn chỉ điểm và không có mục tiêu địa lý mới.

#### Tổng input trong đợt mở focus + hội thoại

- Xung joystick focus: **2**.
- Xung joystick thử sau khi vào free mode: **1**.
- Tổng click vật lý trong interaction/dialogue ước tính theo log: **39** (1 click interact, các click continue/complete text, 3 click lựa chọn; một số click continue có thể chỉ hoàn tất typewriter rồi click sau mới sang câu). Không click skip, không click shop/payment.
- Không xoay camera, không key input, không đổi cài đặt.

#### Kết luận hoàn thành

Bằng chứng mạnh cho việc nhánh nhiệm vụ đầu đã hoàn thành: objective biến mất khỏi tracker và chuyển thành `自由同行` (Free companion), đồng thời có `信赖度提升` (Trust increased). Tuy nhiên mode `邀约同行 ACCOMPANY` vẫn còn mở ở trạng thái free-walk; không có bằng chứng game tự thoát mode. Không bấm nút thoát vì có thể mở xác nhận/kết thúc buổi đồng hành và cần chủ dự án quyết định.

Status: DONE_WITH_CONCERNS


### Thoát chế độ 邀约同行 (Accompany)

Kiểm tra ban đầu: game active, world, tracker `自由同行` (Free companion), HUD có `邀约同行 ACCOMPANY` (Accompany). Zoom HUD `evidence_c/exit/hud_zoom.png` xác định nút cam là mũi tên quay lại trong vòng tròn ở khoảng `(362,71)` tọa độ 1920x1080, không phải `(410,70)`.

Chuỗi click đã dùng trong phần thoát:

1. Click nút cam `(362,71)` một lần. Không thoát trực tiếp; mở panel `邀约同行 / ACCOMPANY LOG` (Accompany log). Panel có dòng `一同度过同行于新艾利都的时光吧。` (Spend time accompanying together in New Eridu; dịch của tôi), toggle `代理人是否跟随` (Whether the agent follows) đang OFF và chữ `当前无法切换跟随状态` (Cannot switch follow state now), nút `退出同行` (Exit companion mode) khoảng `(970,735)`.
2. Click `退出同行` `(970,735)` một lần. Hiện xác nhận đúng dạng an toàn: `是否结束与南宫羽的同行邀约？` (End the companion invitation with Nangong Yu?; dịch của tôi), nút `取消` (Cancel) và `确认` (Confirm). Không có chữ về mất lượt/tài nguyên/tiền.
3. Click `确认` `(1114,625)` một lần. Game vào loading `NOW LOADING` / `BANGBOO N.E.T.` rồi về world.

Frame cuối `evidence_c/exit/final_world.png`: HUD không còn `邀约同行 ACCOMPANY`; góc trái trên trở lại ngày/giờ `星期一` (Monday), `AM New Eridu`; tracker hiện `和比利交谈` (Talk to Billy; dịch của tôi) và `[点击]前往任务目标` (Click to go to mission target; dịch của tôi). Như vậy chế độ đồng hành đã kết thúc bằng quan sát trực tiếp. Không mở danh bạ/Knock Knock vì phần kết thúc đã xác nhận đủ và tránh thêm điều hướng UI không cần thiết.

Tín hiệu plugin: nút cam trong HUD mở Accompany Log chứ không thoát ngay; nút thoát thật là `退出同行` trong panel; xác nhận an toàn có `是否结束与...同行邀约？` + `确认/取消`; sau loading, HUD mất `邀约同行` là tín hiệu kết thúc. Tổng click phần thoát: 3.
