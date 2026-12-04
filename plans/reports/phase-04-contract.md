# Phase 4 contract: Navigator state machine (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 4. Không chạm game, không đổi luồng Ben, không sửa `app.py`/`config.py`/`setting_flyout.py`, không sửa kế hoạch.

## API công khai

### `knock_knock_mac/quest/geometry.py` (hàm thuần)
`wrap180(a)`, `wrap360(a)`, `joystick_phi(bearing, heading)` (= `wrap180(b-h)`), `drag_offset(phi, radius)` (= `R*(-sin phi, -cos phi)`, x phải, y xuống), `drag_target(center, phi, radius)`, `expected_theta(heading, phi)` (= `wrap360(h+phi)`), `heading_from_move(theta, phi)` (= `wrap360(theta-phi)`), `move_progress(distance, theta, bearing)` (= `d*cos(theta-b)`).

### `knock_knock_mac/quest/navigator.py`
- `NavStatus(str, Enum)`: `FOCUSED`, `TIMEOUT_NAV`, `USER_STOP`, `UNSAFE_SCREEN`, `LOST_TARGET`, `FOCUS_EXHAUSTED`, `LEVEL_MISMATCH`, `BLOCKED`, `NO_NET_PROGRESS`, `HEADING_UNREADABLE`, `INPUT_FAILED` (thêm so với phase: joystick trả `False`).
- `STATUS_REASON: dict[NavStatus, ReasonCode | None]` (`FOCUSED` -> `None`).
- `@dataclass(frozen=True) NavConfig`: mặc định `joy_center=(381,779)`, `joy_radius=80`, `pulse_move=0.1`, `pulse_hold=0.9`, `settle=0.8`, `short_hold=0.25`, `nudge_radius=5`, `moved_px=3`, `max_pulses=80`, `max_seconds=1500`, `max_no_progress=8`, `meters_regress=5`, `sweep_hold=0.5`, `sweep_alphas=(90,-90,45,-45,135,-135,180)`, `focus_nudges=(0,45,-45,90,-90,180)`, `max_focus_pulses=14`, `close_marker_px=14`; thêm `center=PLAYER_CENTER`, `heading_frames=3`, `heading_interval=0.15`, `heading_retries=2`, `heading_wait=0.3`, `max_heading_probes=3`, `progress_min=1.5`, `no_net_window=12`, `no_net_drop=5`, `escape_forward=3`, `escape_min_d=3`, `h_est_min_d=10`, `h_est_dev=40`, `lost_rounds=3`, `lost_wait=0.5`, `npc_wait_s=10`, `max_npc_waits=3`, `label_zone_px=30`, `level_min_m=3`, `max_unstable=3`, `ambiguous_wait=0.3`, `max_rounds=400`, `absolute_camera_dirs=(0,90,180,-90)`.
- `@dataclass(frozen=True) NavSensors` (mọi field `None` = dùng bản thật): `observe`, `heading`, `marker`, `shift`, `focus`, `can_click`, `offscreen`.
- `@dataclass(frozen=True) NavResult(status, pulses, log: tuple[dict], elapsed, reason: ReasonCode|None, signals: tuple[ReasonCode,...], focus_table: tuple[dict], note='')`.
- `Navigator(ports: QuestPorts, config: NavConfig | None = None, sensors: NavSensors | None = None)`; `navigate(profile: QuestProfile) -> NavResult`. Thiếu một trong 5 cổng `joystick, screenshot, ocr, sleep, is_stopped` ⇒ `ValueError`. Không gọi `click`, `now`.

### Quy ước cổng `joystick` (Phase 8 adapter phải theo)
`joystick(x2, y2, move_time, hold_time) -> bool`: `(x2, y2)` là toạ độ tuyệt đối của điểm cuối kéo (1920x1080); điểm đầu là `NavConfig.joy_center` (381,779), adapter lấy từ cấu hình này, không tự hard-code. `False` ⇒ Navigator dừng `input_failed`.

### Log từng xung (dict)
`pulse, kind, h, h_est, b, phi, joy_x2, joy_y2, d_px, theta_move, status, note` + `hold, radius, alpha, source`. `kind` ∈ `primary, retry, probe, sweep, forward, escape, back, focus_a, focus_b`. `status` ∈ `moved/still/ambiguous/sent`; xung lấy nét không đo shift (`d_px=None`, `status='sent'`). `focus_table`: `{family, alpha_or_dir, phi, radius, after, [note]}`.

## Hành vi chính
- Mỗi vòng: 3 khung cách 0.15 s (kiểm màn mỗi khung), heading median, marker ổn định 2 khung, trạng thái nhãn từng khung, chỉ báo ngoài màn. FOCUSED khi hai khung cuối `ARROWS` và `can_click_interact` đúng (nút không khớp ⇒ coi như chưa lấy nét, ghi note `interact_missing`).
- Màn khác `WORLD_COMPANION` (kể cả `WORLD_FREE`/`WORLD_PLAIN`/`UNKNOWN`, hoặc không có khung) ⇒ `unsafe_screen`; `_send` luôn chụp+kiểm khung mới ngay trước `joystick`.
- Heading: `h_est` chỉ dùng cho vòng kế khi xung trước là primary/retry, `d>=10`, shift `agree`, lệch >40° so với h quạt; ngược lại đo quạt; không đọc được: `wait_heading` x2 rồi tối đa 3 xung thăm dò (hold 0.25) rồi `heading_unreadable`.
- Không đi: `pulse_not_moved` + retry đúng một lần; vẫn không: `pulse_blocked` rồi quét 7 góc, forward, đi tiếp tối đa 3 xung, lùi 2 xung, thử lại một lần, cuối cùng `blocked`. `AMBIGUOUS`: phát `shift_ambiguous`, đo lại một lần (khung mới), vẫn mơ hồ ⇒ coi là không đi.
- Bộ đếm `max_no_progress` chỉ đếm primary/retry/forward/escape liên tiếp (progress<1.5), cộng cửa sổ 12 xung `no_net_progress` (marker `inside` không giảm ≥5 px), cộng nhánh `meters_regress`.
- Lấy nét: vùng zone = marker `inside` <14 px hoặc (nhãn hiện và marker `inside` <30 px); họ A 6 góc tương đối NPC (R=80, hold 0.25) rồi họ B 4 hướng camera tuyệt đối (R=5, hold 0.25); hết: `level_mismatch` chỉ khi nhãn `ABSENT` + chỉ báo ngoài màn >3 m, còn lại `focus_exhausted` (note ghi bảng góc đã thử). `FocusState.AMBIGUOUS` coi như không lấy nét (không phát `focus_plain`).
- Marker `None`: có nhãn hoặc chỉ báo ngoài màn ⇒ chờ thụ động 10 s (`wait_npc_scripted`) tối đa 3 lần rồi `lost_target`; không thấy gì ⇒ `lost_target` sau 3 vòng.
- Giới hạn: `max_pulses`, `max_seconds`, vòng `max_rounds`; `TIMEOUT_NAV` khi chạm.

## Quyết định về `PLAYER_CENTER` (bắt buộc từ Phase 3)
**Quyết định: `NavConfig.center = PLAYER_CENTER = (113.1, 102.2)` dùng cho CẢ heading (`heading_median(frames, center=...)`) và bearing (`target_bearing(marker, center=...)`).** Không đổi mặc định trong `minimap.py` (`CENTER` vẫn (100,100) cho tương thích Phase 3).

Lý do và mức tin cậy:
1. Hình học: nhân vật thật sự ở khoảng (113,102) trên crop (Phase 3 đo bằng tâm mũi tên cam, độ lệch chuẩn 1.7/1.0 px). Bearing từ tâm đó là hướng đúng nhân vật -> marker; lấy (100,100) lệch tới ~20° ở marker `inside`.
2. Heading: Phase 3 cho đồng thuận hai vòng 7/7 ở PLAYER_CENTER so với 1/7 ở CENTER.
3. Kiểm độc lập bằng hướng đi thật (test `test_player_center_heading_against_measured_h_est`, 15 xung đi sạch `d>=10`, `agree`, từ 6 CSV): lỗi trung vị `|h - h_est|` là **13.35° ở PLAYER_CENTER** so với **11.66° ở CENTER**; hai bên đều nhiễu, không phân định (không có sai số hệ thống rõ). Nên bằng chứng ngoài chỉ nói "không tệ hơn đáng kể" (test chặn: ≤20° và không tệ hơn CENTER quá 5°), không chứng minh "tốt hơn". `h_est` bản thân nhiễu (trượt tường, camera trôi trong xung 1 s).
4. Số crop `pre` đọc được heading: 46/46 ở cả hai tâm (không khác biệt về khả năng đọc).
5. Hệ quả vận hành: cơ chế `h_est` (khi lệch >40°) và thăm dò vẫn che sai số heading còn lại; replay CSV dùng marker giả theo bearing `b` đã ghi nên tách vấn đề tâm khỏi quyết định loại xung. Chưa kiểm được trực tiếp trên game rằng PLAYER_CENTER tốt hơn; Phase 9 (live) nên ghi `h`, `h_est` cả hai tâm để quyết định cuối. Có thể đổi về `CENTER` chỉ bằng `NavConfig(center=CENTER)`.

## Mã lý do
- Phát ra (đã xóa khỏi `PENDING_EMITTERS`): `pulse_not_moved`, `shift_ambiguous`, `pulse_blocked`, `focus_plain`, `wait_npc_scripted`, `wait_heading`, `level_mismatch`, `blocked`, `no_net_progress`, `lost_target`, `focus_exhausted`, `heading_unreadable`, `timeout_nav`.
- Cũng xóa khỏi `PENDING_EMITTERS` vì Navigator phát qua `STATUS_REASON`: `user_stop`, `unsafe_screen` (kế hoạch ghi phase 6/7; phase 6/7 vẫn có thể tham chiếu tiếp). `input_failed` đã có emitter ở `guard.py`.
- Còn trong `PENDING_EMITTERS`: các mã phase 5/6/7 khác (xem `tests/test_quest_errors.py`); `wait_loading`, `timeout_loading`... không thuộc phase này.
- Test mới: `test_phase_four_emitters_present` trong `tests/test_quest_errors.py`.

## File tạo/sửa
Tạo: `knock_knock_mac/quest/geometry.py`, `knock_knock_mac/quest/navigator.py`, `tests/sim_world.py`, `tests/test_quest_geometry.py`, `tests/test_quest_navigator.py`, `tests/test_quest_replay_nav_csv.py`. Sửa: `tests/test_quest_errors.py`.

## Quyết định/độ lệch so với kế hoạch
1. Thêm `NavStatus.INPUT_FAILED` (phase không liệt kê; joystick trả `False` cần một trạng thái dừng).
2. Đồng hồ ảo: `max_seconds` so với Σ sleep + Σ(move+hold) vì phase cấm gọi cổng `now`; Navigator chặn trước khi sleep/xung vượt giới hạn. Phase 6 runner vẫn phải áp `timeout_run` bằng đồng hồ thật.
3. Retry (gửi lại xung chính) được tính là "xung chính" cho điều kiện dùng `h_est` và bộ đếm `max_no_progress`.
4. Zone lấy nét mở rộng: nhãn hiện nhưng marker `inside` cách <30 px (`label_zone_px`), để nhãn nhìn thấy từ xa không làm cạn các góc lấy nét sớm. Chưa có dữ liệu thật để hiệu chỉnh 30 px.
5. "Chân dung NPC" không có detector; dùng chỉ báo ngoài màn (`offscreen_indicator`) làm bằng chứng NPC còn hiện khi marker `None`.
6. FOCUSED yêu cầu thêm `can_click_interact` (như hợp đồng Phase 3); nút không khớp thì không kết luận FOCUSED.
7. Simulator: camera trôi 25% mỗi xung (không snap 100%), NPC chặn xuyên qua trong ngưỡng 5 px; ghi trong `tests/sim_world.py`.
8. Replay CSV (phần a) là chain replay thật qua Navigator với cảm biến theo hàng CSV: 44 xung chấm (loại 2 hàng thủ công: `block_probe_log:1`, `quest_nav_log:10`); **18 match, 26 diverge**, mọi diverge có lý do trong tập đóng (`manual_experiment` 13, `other:kind_sequence` 9, `sweep_alpha_offset` 4). Phát hiện: `block_probe_log:3` (sweep) là STILL (d=0.074) nên theo thiết kế Navigator phát sweep thứ hai, không phải forward như thí nghiệm thủ công (kế hoạch/brief mô tả chuỗi primary→retry→sweep→forward chỉ đúng với `block2_log`). Sweep `block2_log:3` khớp alpha 180° (sai số 1.7°), `block_probe_log:3` khớp 90°. Bỏ chỉ tiêu 95% như phase quy định.

## TODO cho phase sau
- Phase 5: dùng `NavResult` ở runner quest: status `focused` ⇒ kiểm lại `focus.can_click_interact` trước khi click (cổng click là của runner, Navigator không click); ánh xạ status khác sang `RunResult.status` qua `NavResult.reason`.
- Phase 6/8: adapter `joystick` theo quy ước ở trên; trước mỗi xung đã có khung mới + kiểm màn trong Navigator, adapter không cần kiểm lại nhưng `False` phải trả đúng.
- Phase 9 (live): ghi `h`/`h_est` ở cả `CENTER` và `PLAYER_CENTER`; hiệu chỉnh `label_zone_px`, `close_marker_px`, thời gian `settle`; kiểm chuỗi quét thật; kiểm tracker/HUD không rơi `UNKNOWN` khi đi (Navigator dừng ngay `unsafe_screen` nếu màn không phải `WORLD_COMPANION`).
- Chưa có: tự tìm cầu thang (v1 dừng `level_mismatch`), xoay camera.

## Ngân sách context
Ước tính đã dùng ≈ 130–170k token cho điều phối viên (phần lớn code do sidekick làm), dưới cận trên 220k; không cần handoff.
