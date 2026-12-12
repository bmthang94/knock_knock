# Verification: Companion Quest Runner, Phase 3 (Vision primitives)

Ngày: 2026-12-04 ICT. Worktree `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`. Không commit, không push, không bump version, không chạm game/OD. Môi trường: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`, Python `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` (OpenCV 4.13.0).

Status: **DONE_WITH_CONCERNS** (concern chính: tâm minimap `(100,100)` lệch nhân vật ≈13 px, xem `phase-03-contract.md`).

## Lệnh và kết quả (nguyên văn đuôi)

Chạy bởi tôi sau khi hoàn tất:

```text
pytest -q tests/test_quest_minimap.py tests/test_quest_shift.py tests/test_quest_focus.py tests/test_quest_errors.py | tail -n 5
........................................................................ [ 77%]
.....................                                                    [100%]
93 passed in 13.42s
```

`git diff --check` ⇒ không in gì, exit 0.

Chạy bởi worker phụ, lưu ở `plans/handoffs/phase3-sidekick-verification.txt`:

```text
pytest -q tests | tail -n 15
...
745 passed, 5 warnings in 130.55s (0:02:10)

python scripts/validate_plugin.py --repo . --strict
PASS file README
PASS file LICENSE
PASS id knock_knock_mac
PASS versionCode 9
PASS risk automation,ocr,process
PASS file knock_knock_mac/factory.py
PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac
PASS file knock_knock_mac/__init__.py

git diff --check  -> exit 0
rg -n '[0-9]{9,}' tests/fixtures/quest  -> rỗng (exit 1)
ruff check <3 file test mới>  -> All checks passed!
```

Ghi chú: lần chạy 745 test diễn ra trước một lần dọn lint chỉ đổi thứ tự import và `zip` → `pairwise` trong ba file test mới; sau đó ba file được chạy lại (88 passed, và 93 passed khi thêm `test_quest_errors.py` do tôi chạy). Baseline Phase 1 là 591 passed, nay 745 (không test cũ nào đỏ). Test AST của `PENDING_EMITTERS` vẫn xanh (không mã lý do mới phát).

## File tạo/sửa

Tạo:
- `knock_knock_mac/quest/minimap.py`, `knock_knock_mac/quest/shift.py`, `knock_knock_mac/quest/focus.py`
- `tests/test_quest_minimap.py` (20 test), `tests/test_quest_shift.py` (20), `tests/test_quest_focus.py` (48)
- `tests/fixtures/quest/minimap/`: `init7_<hhmmss>.png` ×7, `camera_live_01..15.png`, `static_initial.png`, `static_pulse2_pre.png`, `joy_pulse3_post_s0.png` (crop 210×255 ngoài vùng UID)
- `tests/fixtures/quest/ocr/lucia/lp3_pre.json`, `tests/fixtures/quest/ocr/nangong/c2p1_post.json` (đã lọc UID)
- `plans/reports/phase-03-contract.md`, báo cáo này, `plans/handoffs/phase3-sidekick-verification.txt`

Sửa: `tests/fixtures/quest/MANIFEST.md` (thêm mục "Bổ sung Phase 3"). Không sửa `app.py`, `config.py`, `setting_flyout.py`, `trust/*`, hay file nào trong `plans/261203-1212-companion-quest-runner/`.

## Đối chiếu tiêu chí phase

- Synthetic shift (0,0),(7,−4),(15,10) trong 0.5 px: đạt (≈0.07 px). Xoay 12° không bị coi là dịch: đạt (`rotation_angle`≈12.04, `classify_move` = `AMBIGUOUS`).
- 14 cặp xoay camera <0.3 px: đạt (≤0.09). Cặp tĩnh <0.1: đạt (0.012).
- 7 frame đầu: marker 7/7, heading không `None`, lệch ≤0.34° so với prototype (yêu cầu ±8°): đạt.
- Các cặp xung `classify_move` đúng bảng báo cáo (31.4, 15.3, 7.3, 16.7, 33.0 px đi; <0.5 px không đi): đạt.
- ≥20 cặp có đi, phase/template khớp ≤1.5 px ≥75%: đạt (23/24 = 96%); cặp không khớp ⇒ `AMBIGUOUS`: đạt.
- `ARROWS` cho 8/8 crop có mũi tên (gồm `fp2_confirm`, `focus14_confirm`), `PLAIN` cho 8/8 crop không mũi tên: đạt.
- Ca âm: nền tối giả quạt vàng (tường đồng màu/nhiễu), marker bị che, khối trắng một bên, nút tương tác khớp nhưng nhãn `PLAIN` ⇒ `can_click_interact` False: đạt.
- Không import Bagel (chỉ nhắc tên trong docstring làm nguồn ý tưởng), không ảnh còn UID (`rg` rỗng): đạt.
- Test tâm minimap: **không đạt ngưỡng <3 px**: tâm nhân vật đo được ≈(113.1, 102.2) lệch ≈13 px; theo phase đã ghi offset (hằng `PLAYER_CENTER`, docstring, contract) và có test ghi nhận.

## Điều chưa xác nhận

- Hướng camera thật không có ground-truth ngoài hệ thống: kết luận "tâm đúng là `PLAYER_CENTER`" dựa vào đồng thuận giữa các vòng bán kính (7/7 so với 1/7) và ảnh phóng to, chưa kiểm bằng thực nghiệm xoay camera có độ đo độc lập.
- Nhãn `focus` chỉ kiểm trên crop dán vào khung đen (trừ một khung đầy đủ `L05`); chưa có khung toàn cảnh cho cảnh nền sáng; hành vi mặc định là `AMBIGUOUS` (không click).
- Ngưỡng nút tương tác 0.85 suy ra từ 30 khung; nút này luôn hiện ở world nên không phản ánh lấy nét.
- `offscreen_indicator` chỉ dựa OCR; vị trí chỉ báo chưa được ràng buộc.
- Cặp tĩnh vẫn có thể ra `AMBIGUOUS` (≈5/48 cặp; `live7-8` có template lệch 14.9 px): Phase 4 xử lý bằng đo lại một lần.

## Rủi ro

- Nếu Phase 4 giữ `CENTER=(100,100)` cho heading/bearing, `phi = wrap180(b − h)` có thể lệch hàng chục độ (đã đo heading khác nhau 16–43° giữa hai tâm); nên quyết định trước khi viết navigator.
- Thêm 25 crop (~1.6 MB) + 2 JSON vào fixture; MANIFEST đã cập nhật.
- Ngân sách context: ≈150–190k token (đã gồm worker phụ), vượt cận trên 140k nhưng dưới 300k; không cần handoff.
