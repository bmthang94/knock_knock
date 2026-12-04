---
title: "Phase 4: Navigator state machine"
status: todo
priority: P1
effort: 13h
dependencies: [2, 3]
---

# Phase 4: Navigator state machine

## Goal

Cài `Navigator`: vòng đo → xung joystick → đo độ dịch → né vật cản → lấy nét NPC, thuần Python qua `QuestPorts`, kiểm bằng trình giả lập thế giới 2D (không cần game) và replay quyết định trên CSV thật.

## Context

Thành phần đã có bằng chứng live: công thức `phi`, đo shift, `h_est` (23 mẫu), một lần quét α=−45 và một lần α=+90 đi được, hai lần lấy nét thành công. Chưa có bằng chứng: máy trạng thái đầy đủ (quét 7 góc → F → đi tiếp 2–3 xung → lùi), chưa từng chạy liền mạch tới NPC mà không có người can thiệp. Số liệu: `plans/reports/prototype-261203-minimap-navigator.md`, 7 CSV đầu vào (`joystick_log.csv`, `block_probe_log.csv`, `block2_log.csv`, `quest_nav_log.csv`, `quest2_log.csv`, `lucia_nav_log.csv`, `focus_probe_log.csv`), trong đó 6 CSV có số đo chuyển động (44 xung). Bài học phải mã hóa:

- Joystick tương đối camera; `phi = wrap180(b - h)`; vector kéo `off = R * (-sin(phi), -cos(phi))` (x phải, y xuống); tâm joystick `(381,779)`, `R = 80`, `move_time = 0.1`, `hold_time = 0.9`, chờ 0.8 s rồi chụp. Tâm Bagel `(403,780)` lệch 22 px: dùng giá trị đã đo ở đây.
- Heading quạt lệch tới 85° sau khi đổi hướng mạnh. 23 mẫu, |h_err| > 40° ở 2/23 (+85.0, +57.9). Chỉ dùng `h_est` khi xung trước là xung chính (không quét), `d >= 10 px`, phase/template `agree`, và |theta_move − hướng lệnh dự kiến theo h quạt| > 40°. Ngược lại đo lại quạt 3 frame; spread > 8° ⇒ gửi một xung thăm dò ngắn (hold 0.25) để lấy `h_est` mới. Luôn ghi cả `h`, `h_est`, `theta_move`.
- Game đôi khi bỏ qua cú nhấn (xung gốc không đi, gửi lại đi được) → thử lại đúng một lần trước khi coi là bị chặn.
- Đường thẳng tới sao có thể xuyên tường/cầu thang: sau một lần thoát thành công, đi tiếp 2–3 xung cùng hướng thoáng khi mỗi xung vẫn `d >= 3 px` rồi mới tính lại.
- Lấy nét: khi nhãn NPC chỉ là chữ trắng, một cú đẩy joystick rất nhỏ có thể xoay nhân vật và làm hiện `◀NPC▶` (NPC focus arrows). Nhãn có mũi tên chỉ ổn định ở một tầm/góc.
- Click tương tác `(1577,803)` đúng một lần khi nhãn `ARROWS` ổn định 2 frame; không đổi biến thể nếu không vào thoại.
- Khi marker `None` sau khi đã đứng cạnh NPC, đó có thể là dấu hiệu nhiệm vụ đổi hoặc NPC đang chạy kịch bản; không được vội coi là lỗi.
- Bảng phân loại lỗi/dừng an toàn trong `plan.md` là hợp đồng bắt buộc; Navigator chỉ dùng mã/nhóm từ `quest/errors.py`.

## Context: đọc / không đọc
Đọc: contract Phase 2/3; CSV `tests/fixtures/quest/nav_csv/`; báo cáo prototype; file navigator/vision mới.
Không đọc: audit, `app.py`, ảnh toàn khung không cần, test trust lớn.
Ước tính context: 150–220k token; cân nhắc tách 4a/4b nếu vượt 250k.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/navigator.py`, `quest/geometry.py` (wrap180, tạo vector kéo).
- Create: `tests/sim_world.py` (giả lập), `tests/test_quest_navigator.py`, `tests/test_quest_geometry.py`, `tests/test_quest_replay_nav_csv.py`.

## Tasks & Steps

1. `NavConfig` (dataclass, mặc định là giá trị đã đo): `joy_center=(381,779)`, `joy_radius=80`, `pulse_move=0.1`, `pulse_hold=0.9`, `settle=0.8`, `short_hold=0.25`, `nudge_radius=5`, `moved_px=3.0`, `max_pulses=80`, `max_seconds=1500`, `max_no_progress=8`, `meters_regress=5.0` (nếu đọc được mét), `sweep_hold=0.5`, `sweep_alphas=(+90,-90,+45,-45,+135,-135,180)`, `focus_nudges=(0,+45,-45,+90,-90,180)`, `max_focus_pulses=14`, `close_marker_px=14`.
2. `Navigator.navigate(profile) -> NavResult(status, pulses, log)`; `NavResult.status ∈ {focused, timeout_nav, user_stop, unsafe_screen, lost_target, focus_exhausted, level_mismatch, blocked, no_net_progress, heading_unreadable}`; bỏ `interacted_ready` vì Navigator không click. Mỗi bước kiểm `is_stopped()`; mỗi vòng kiểm màn hình còn là `WORLD_COMPANION` (không hội thoại/menu/loading) trước khi gửi xung. Màn lạ → `unsafe_screen`, không gửi xung.
3. Đo: heading trung vị 3 frame cách 0.15 s; spread > 8°: `wait_heading`, đo lại tối đa 2 lần; vẫn > 8° ⇒ một xung thăm dò (hold 0.25) để lấy `h_est`; tối đa 3 lần thăm dò liên tiếp ⇒ `STOP('heading_unreadable')`; marker ổn định 2 frame (lệch < 6 px) nếu không thì đo lại; không có marker và không có nhãn NPC → `lost_target` sau 3 vòng.
4. Xung chính: `phi`, `off`, gửi, chờ, chụp, `shift.measure`; `classify_move == MOVED` → ghi `theta_move`, `h_est`, tiếp vòng. Không đi → phát `pulse_not_moved` và thử lại một lần (đo lại h và marker); vẫn không đi → tín hiệu nội bộ `pulse_blocked`. Thêm: `progress = d * cos(theta_move - b)`. Bộ đếm `max_no_progress` tính các xung có `progress < 1.5 px` (gồm cả xung `MOVED` nhưng đi sai hướng). Ngoài ra, sau 12 xung mà khoảng cách marker (khi `inside`) không giảm ≥ 5 px ⇒ `no_net_progress`. Nếu `classify_move` là `AMBIGUOUS` thì phát `shift_ambiguous` và đo lại một lần, không tính là đi. `max_no_progress` chỉ đếm xung chính và F, đếm **liên tiếp**, reset khi một xung có `progress ≥ 1.5`. Xung quét, lùi, thăm dò heading và lấy nét không tính vào bộ đếm này; chỉ tính vào `max_pulses`.
5. Né khi `pulse_blocked`: lần lượt `alpha ∈ sweep_alphas`: góc joystick thật = `phi + alpha`, xung `sweep_hold`; góc nào `MOVED` thì gửi một xung F hướng đích (tính lại); F đi được → thoát, đi liên tục 2–3 xung cùng hướng; hết 7 góc mà F vẫn không đi → lùi hai xung (`alpha=180`, hold 0.9) rồi thử lại hướng đích một lần; vẫn không → trả `blocked` (mã dừng cuối). Mọi xung đều tính vào `max_pulses`.
6. Lấy nét: khi `marker` `inside` cách tâm < 14 px hoặc nhãn NPC xuất hiện: nếu `ARROWS` → xác nhận hai frame; nếu `PLAIN` → tín hiệu nội bộ `focus_plain` rồi xung `short_hold`. Lấy nét gồm hai họ: (A) R=80 hold 0.25 theo `focus_nudges` tương đối NPC; (B) R=5 hold 0.25 theo 4 hướng camera tuyệt đối (lên trước). Xung lấy nét không tính vào `max_no_progress`; chỉ tính vào `max_focus_pulses=14` và `max_pulses`. Hết mà không có mũi tên → `focus_exhausted` (ghi bảng góc đã thử).
7. Bước 6a: chỉ kết luận `level_mismatch` khi đã chạy hết họ lấy nét (A) và (B) mà `FocusState` vẫn `ABSENT`, **và** chỉ báo ngoài màn hình vẫn hiện với khoảng cách > 3 m. Khi vừa tới nơi mà marker < `close_marker_px` và nhãn `ABSENT`, việc đầu tiên là chạy họ (A). Trả `level_mismatch`; v1 không tự tìm cầu thang. Bước 3a: marker `None` mà nhãn/chân dung NPC vẫn thấy: chờ thụ động tối đa 10 s (`wait_npc_scripted`, NPC đang chạy kịch bản), không gửi xung, rồi đo lại; tối đa 3 lần chờ 10 s liên tiếp ⇒ `lost_target`.
8. Không xoay camera, không gọi bất cứ cổng nào ngoài `joystick`, `screenshot`, `ocr`, `sleep`, `is_stopped`.
9. Dừng và lỗi: chặn vô hạn bằng ba bộ đếm (số xung, thời gian, 8 xung liên tiếp không tiến về đích). Không dùng đệ quy; không `while True` không có điều kiện thoát tường minh. Mọi lỗi dùng nhóm A/B/C/D trong `quest/errors.py`.
10. Log từng xung dạng dict giống cột CSV đã dùng (`pulse, kind, h, h_est, b, phi, joy_x2, joy_y2, d_px, theta_move, status, note`) để diễn dịch và để Phase 9 so với dữ liệu thật.
11. Replay quyết định trên 44 xung thật: với mỗi hàng CSV, dựng quan sát trước xung (h, marker, kết quả xung trước) và kiểm Navigator ra đúng loại xung đã ghi (chính/thử lại/quét) hoặc ghi lý do khác. Bắt buộc có các kịch bản: trượt tường chéo; hành lang L dao động; hai tầng (NPC ở ô trên, chỉ nối qua cầu thang); NPC đi theo tuyến kịch bản rồi dừng; NPC sau lưng camera phải kết thúc `focused`, không được ra `level_mismatch`; marker mất 10 s; sai số heading +60..+85° ngay sau mỗi lần đổi hướng >60° (tương quan, không ngẫu nhiên); quán tính (dịch thêm 20% vào xung sau). Bỏ chỉ tiêu 95%; thay bằng: mọi kịch bản kết thúc với status đúng loại và trong giới hạn.
12. Trình giả lập `sim_world.py`: lưới 2D có tường/cột/quầy/cầu thang (hành lang hẹp), NPC cố định hoặc di chuyển chậm; camera tự xoay theo hướng đi (trôi); input bị bỏ ngẫu nhiên p=0.25 ở xung đầu tiên; heading nhiễu ±5° và ngoại lệ tương quan sau rẽ; trả minimap tổng hợp để `shift` đo được hoặc inject `Shift` giả qua cổng đo để tách khỏi Phase 3.

## Verification

- `pytest -q tests/test_quest_navigator.py tests/test_quest_geometry.py tests/test_quest_replay_nav_csv.py`
- Bộ kịch bản mô phỏng và replay CSV: mọi kịch bản kết thúc với status đúng loại và trong giới hạn; 100% các kịch bản không có đường dừng đúng điều kiện; không bao giờ vượt `max_pulses`, `max_seconds`, `max_no_progress`; ca "màn lạ giữa chừng" dừng ngay, không gửi xung nào nữa.
- Test hình học: công thức xung khớp các hàng log thật (ví dụ `phi=128.8` → hướng đi 26.1° theo bắc với `h=262`).
- `pytest -q tests` và `python scripts/validate_plugin.py --repo . --strict`.

## Success Criteria

- [ ] Navigator vượt các kịch bản mô phỏng đại diện cho kiosque, tường, tượng, cầu thang/level mismatch, NPC chạy kịch bản, và tôn trọng mọi giới hạn.
- [ ] Không có đường dẫn nào gửi xung khi màn hình không phải thế giới đồng hành.
- [ ] Log đủ để so với CSV thật.
