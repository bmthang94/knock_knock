---
title: "Phase 3: Vision primitives"
status: todo
priority: P1
effort: 7h
dependencies: [1, 2]
---

# Phase 3: Vision primitives

## Goal

Cài các phép đọc ảnh mà navigator cần, kiểm bằng fixture offline: cắt minimap, hướng camera (quạt vàng), dấu sao tím, độ dịch nền minimap, và nhận mũi tên `◀▶` (Focus arrows) quanh nhãn NPC.

## Context

- Nguồn thuật toán là chính prototype của dự án: `.od-test/nav_proto/minimap.py`, `minimap_shift.py`, `analyze_minimap_shift.py`, `test_minimap.py`, `test_minimap_shift.py` (12 test xanh), và báo cáo Bước A. Prototype `minimap.py` gọi `analyze` của Bagel. Bagel là GPL-3.0, plugin là MIT ⇒ cấm chép mã và docstring. Người viết `quest/minimap.py` không mở `minimap_angle.py`; chỉ dùng mô tả thuật toán ở `docs/heading.md` (ý tưởng và tham số số học), ghi nguồn trong docstring. `find_marker` và `minimap_shift` được port từ prototype (mã riêng của dự án). Test heading so với giá trị prototype (do Bagel sinh) chỉ là tham chiếu ±8°.
- Số đo đã có: crop `(1552,153,1762,408)` (210×255) resize không đều về 201×201; tâm (100,100) là giả định cần kiểm chứng, chưa có ground-truth pixel; marker HoughCircles bán kính 6–18, chọn vòng lớn nhất; shift = phase correlation có cửa sổ Hanning và mặt nạ: ngoài vòng, tâm bán kính 28, màu tím + chấm dẫn đường, nút tín hiệu. Hệ số quy đổi px nguyên bản = px resize × (210/201, 255/201). Camera-only: dịch ≤ 0.09 px; đứng yên ≤ 0.05 px; ~6 px/m chỉ là ước lượng một mẫu, không dùng cho logic chính.
- Minimap giữ hướng bắc cố định, KHÔNG xoay theo camera (đã chứng minh bằng 14 cặp xoay-không-đi trong giới hạn dữ liệu một ngày).

## Context: đọc / không đọc
Đọc: contract Phase 2; prototype `minimap*.py`/report prototype; MANIFEST và fixture liên quan; `trust/assets` templates.
Không đọc: mã Bagel, audit, `app.py`, ảnh không liên quan.
Ước tính context: 100–140k token.

## Files to Create / Modify

- Create: `knock_knock_mac/quest/minimap.py` (crop, heading, marker), `quest/shift.py` (độ dịch, chéo kiểm bằng template matching), `quest/focus.py` (nhãn NPC có mũi tên, nút tương tác).
- Create: `tests/test_quest_minimap.py`, `tests/test_quest_shift.py`, `tests/test_quest_focus.py`.
- Có thể dùng assets sẵn `knock_knock_mac/trust/assets/ben-interact.png` (template nút tương tác; khớp 0.97 ngay cả khi NPC chưa lấy nét, nên KHÔNG đủ làm điều kiện click).

## Tasks & Steps

1. `crop_minimap(frame)`, `camera_heading(img) -> float | None` (độ; 0 = phải, ngược chiều kim đồng hồ; trả `None` khi không tin cậy), `heading_median(frames) -> (h, spread) | None` (trung vị vòng 3 frame, spread >8° → không tin cậy). Input frame là BGR 1920×1080 như `QuestPorts.screenshot`; test dùng `cv2.imread`.
2. `find_marker(img) -> Marker(x, y, kind in {'inside','edge'}) | None`, `marker_stable(m1, m2)` (lệch < 6 px). `target_bearing(marker)` = `atan2(-(my-100), mx-100)`.
3. `shift.measure(a, b) -> Shift(dx, dy, response, template_dx, template_dy)`; `classify_move(shift) -> MoveState ∈ {MOVED, STILL, AMBIGUOUS}`: `AMBIGUOUS` khi `agree` sai; `MOVED` khi `hypot >= 3.0` (px nguyên bản); còn lại `STILL`; `theta_move(shift)` = hướng đi thật theo bắc (ngược dấu độ dịch nền; kiểm bằng fixture xung 3: 26.1° khi `phi=128.8`, `h=262`); `agree(shift)` khi phase và template lệch ≤ 1.5 px (mặt nạ khác nhau 20/28/36 chỉ để kiểm độ nhạy trong test).
4. `focus.offscreen_indicator(frame, items) -> (visible: bool, meters: float | None)` đọc chuỗi dạng `\d+(\.\d)?m`; fixture: `tests/fixtures/quest/ocr/nangong/owner_back.json` (chuỗi mét thật). Nếu cần thêm ca `22.6m`/`4.2m`, Phase 3 được chép (chỉ JSON, đã lọc vùng UID như MANIFEST) `.od-test/nav_proto/evidence_lucia/lp3_chính_pre_analyze.json` và `.od-test/nav_proto/evidence_c/c2p1_chính_post_analyze.json` vào `tests/fixtures/quest/ocr/{lucia,nangong}/` và ghi vào MANIFEST.
5. `focus.label_has_arrows(frame, ocr_items) -> FocusState`: OCR tìm nhãn đúng tên NPC duy nhất trong vùng nhãn, rồi xác nhận mũi tên bằng crop hai bên chữ (OCR đã đọc được `>南宫羽<` (Nangong Yu with arrows) nhưng dễ nhầm; so crop có/không mũi tên với fixture). `FocusState` = `ARROWS | PLAIN | ABSENT | AMBIGUOUS`; `AMBIGUOUS` coi như không lấy nét.
6. `focus.interact_ready(frame)`: dùng template nút (điều kiện cần, không đủ). Click chỉ khi `ARROWS` ổn định hai frame liên tiếp và nút khớp template.
7. Ghi vào docstring các hằng số đã đo kèm nguồn (rect, tâm joystick thuộc Phase 4, ngưỡng); không đặt hằng số lẻ rải rác.

## Verification

- `pytest -q tests/test_quest_minimap.py tests/test_quest_shift.py tests/test_quest_focus.py`
- Phải có test: synthetic shift `(0,0)`, `(7,-4)`, `(15,10)` thu lại trong 0.5 px; xoay tổng hợp 12° không bị nhầm là dịch; 14 cặp xoay-camera dịch < 0.3 px; cặp tĩnh < 0.1 px; 7 frame ban đầu có marker 7/7 và heading không `None` (so với giá trị prototype ±8°); các cặp xung có `classify_move` đúng như bảng báo cáo (xung đi được: `d` khoảng 31.4, 15.3, 7.3, 16.7, 33.0 px; không đi: < 0.5 px); `ARROWS` cho `fp2_confirm_label`/`focus14_confirm_label`, `PLAIN` cho nhãn không mũi tên.
- Test tâm minimap: tâm quạt ước lượng từ 7 fixture lệch (100,100) < 3 px, nếu không thì ghi offset.
- Trên mọi cặp có đi trong 6 CSV có số đo (≥ 20 cặp), phase/template khớp ≤ 1.5 px ở ≥ 75%; cặp không khớp thì `classify_move` phải trả `AMBIGUOUS`, và Navigator coi `AMBIGUOUS` là đo lại một lần, không tính là đi.
- Ca âm: ảnh nền tối làm quạt vàng giả (tường); marker bị che; nút tương tác khớp nhưng nhãn `PLAIN` thì `interact_ready` không đủ điều kiện click.
- `python scripts/validate_plugin.py --repo . --strict`

## Success Criteria

- [ ] Mọi phép đo trên fixture đạt ngưỡng nêu trên.
- [ ] Không import Bagel; không dùng ảnh còn UID.
- [ ] Mọi hàm trả `None`/trạng thái mơ hồ thay vì đoán.
