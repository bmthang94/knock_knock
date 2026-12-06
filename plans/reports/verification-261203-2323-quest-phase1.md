# Xác minh Phase 1 (Baseline and evidence) của Companion Quest Runner

Ngày 2026-12-03 ~23:23 ICT. Người làm: Dev (CTO bot). Phạm vi: CHỈ Phase 1 của `plans/261203-1212-companion-quest-runner/phase-01-baseline-and-evidence.md`. Không chạm game, không commit/push, không sửa mã sản phẩm, không sửa file kế hoạch.

**Status: DONE_WITH_CONCERNS** (xem mục Điểm chưa xác nhận và Rủi ro).

## Lệnh và kết quả (nguyên văn đuôi)

Môi trường: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`, Python `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`, worktree `knock-trust-ben`, HEAD `5caab7c`.

Baseline (trước khi tạo gì) và sau Phase 1 cho cùng kết quả:

```
$ python -m pytest -q tests
591 passed, 5 warnings in 137.27s (0:02:17)     # trước
591 passed, 5 warnings in 134.49s (0:02:14)     # sau
$ python scripts/validate_plugin.py --repo . --strict
PASS file README / PASS file LICENSE / PASS id knock_knock_mac / PASS versionCode 9
PASS risk automation,ocr,process / PASS file knock_knock_mac/factory.py / PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac / PASS file knock_knock_mac/__init__.py
rc=0
$ git diff --check
(rc=0, không có đầu ra)
```

`git status --short`: trước = 26 dòng; sau = cùng tập dòng (`diff` rỗng, vì các thư mục `plans/`, `docs/gameplay/`, `tests/fixtures/` vốn đã là untracked ở mức thư mục). Các file đã sửa-chưa-commit có chủ đích (`knock_knock_mac/app.py`, `config.py`, `setting_flyout.py`, `tests/test_contact_traversal.py`) không đổi.

Quét quyền riêng tư trên `tests/fixtures/quest`:

```
$ rg -n '[0-9]{9,}' tests/fixtures/quest      -> rỗng
$ rg -n -i '/Users/|/Volumes/|<chuỗi UID thật>' tests/fixtures/quest -> rỗng
```

Chương trình: cả 30 ảnh toàn khung trong `frames/` có vùng (1380,1010)–(1920,1080) đen (độ sáng tối đa ≤ 8); từng ảnh được kiểm điểm ảnh sau khi lưu bằng so sánh với ảnh nguồn (bằng nhau từng điểm). Bằng mắt: đã xem cả 30 ảnh toàn khung (bảng 2 cột, mỗi ảnh 960×540) và bảng tổng hợp 98 crop minimap; crop nhãn đã xem từng cái. Không thấy UID.

## File tạo/sửa

Tạo:

- `tests/fixtures/quest/MANIFEST.md` (nguồn, thời điểm, nhân vật, màn, ghi chú nhận dạng, "đã nhìn", bảng `kind_norm`, chỉ mục crop và OCR, điều chưa có)
- `tests/fixtures/quest/frames/` 30 ảnh (15 Lucia `L01–L15`, 15 Nangong Yu `N01–N15`)
- `tests/fixtures/quest/minimap/` 98 ảnh (96 crop pre/post cho 48 hàng CSV + 2 crop minimap sau hội thoại)
- `tests/fixtures/quest/focus/` 19 crop nhãn NPC (8 có mũi tên, 9 không mũi tên, 2 không có nhãn)
- `tests/fixtures/quest/nav_csv/` 7 CSV làm sạch (thêm `kind_norm`, `crop_pre`, `crop_post`; bỏ `pre/post/resp/response`)
- `tests/fixtures/quest/ocr/` 94 JSON OCR đã lọc (33 Lucia, 61 Nangong Yu) + `dialogue_log_lucia.jsonl` (22 dòng) + `dialogue_log_nangong.jsonl` (30 dòng)
- file báo cáo này

Sửa: `docs/gameplay/knock-knock.md` (thêm mục "Luồng thẻ danh bạ `邀约同行` (Accompany invitation)": chuỗi 14 bước kèm tọa độ và độ chắc, phát hiện phụ, so sánh ba nhánh, điều chưa chắc). Không sửa phần cũ của file.

Ba báo cáo khảo sát: đã `cmp` với nguồn `/Users/thangbui/.orca/bots/ceo/plans/reports/` và giống hệt, nên theo phase-01 KHÔNG chép lại.

Tổng dung lượng `tests/fixtures/quest/`: ~58 MB (frames ~48 MB).

## Số fixture và nguồn

| Loại | Số lượng | Nguồn |
|---|---|---|
| Ảnh toàn khung | 30 | `.od-test/nav_proto/evidence_lucia/`, `evidence_c/`, `evidence_c/exit/`, `fixtures/`, và `.od-test/evidence/ben_lumina_kk0_masked_20261203_141445.png` |
| Crop minimap | 96 + 2 | ảnh pre/post trong 7 CSV; 2 crop có sẵn `evidence_c/*_mm.png` |
| CSV | 7 (48 hàng: 4+10+10+11+3+8+2) | `.od-test/nav_proto/*_log.csv`; 44 hàng không tính `joystick_log`, khớp "44 xung" của `plan.md` |
| Crop nhãn | 19 | 13 có sẵn + 6 sinh từ khung theo bbox OCR `南宫羽` (Nangong Yu) |
| OCR JSON | 94 + 2 JSONL | `*_analyze.json`, `dialogue_log.jsonl`, `ben_lumina_kk0_ocr_filtered_*.json`; lọc theo vùng che và theo chữ |

Ánh xạ `kind_norm`: `chính`→`primary`; `thử lại*`→`retry`; `né trái`/`né phải`/`quét góc`→`sweep`; `F`/`F sau quét`→`forward_after_sweep`; `joystick_log`→`primary`; `focus_probe_log`→`focus`; `manual` không có hàng nào.

## Điểm chưa xác nhận (ghi rõ trong MANIFEST)

1. Nangong Yu: hộp xác nhận mời `是否向南宫羽发出邀约同行？` (Send a companion invitation to Nangong Yu?) và hai lựa chọn mở đầu (`今天有什么计划？` (What is the plan today?), `那就出发吧` (Then let us set off)): CHỈ có văn bản trong báo cáo observation, KHÔNG có ảnh đã che, KHÔNG có JSON OCR. Phase 2/6 phải ghi giới hạn replay (Q4 của phase-01 vẫn mở, cần chủ dự án cung cấp ảnh đã che).
2. Toast `信赖度大幅提升` (Trust greatly increased) của Lucia: chỉ có trong OCR (`ocr/lucia/dlg22.json`); không ảnh nào hiển thị toast (đã phóng to vùng trên giữa dlg20–23). Mẫu thị giác của toast chỉ có ở Nangong Yu (`N09`, `信赖度提升` (Trust increased)).
3. Intertitle Lucia thứ hai (`和卢西娅一起去了咖啡铺。` (Went to the coffee shop with Lucia)): ảnh gốc là khung đen hoàn toàn nên không đưa vào; chỉ có OCR. Intertitle `和卢西娅一起在澄辉坪逛了好几个小时...` (Spent several hours shopping...) chỉ có trong `CHECKPOINT.md`.
4. Tên tệp trong `.od-test/nav_proto/` KHÔNG khớp nội dung ở nhiều ảnh (ví dụ `exit_hud.png` là panel Accompany log, `exit_button.png` là hộp xác nhận, `exit_confirm.png` là loading; `choice01.png` không có lựa chọn). Fixture đặt tên theo nội dung đã nhìn. Ảnh và OCR cùng tên cũng có thể lệch thời điểm.
5. Tọa độ: chỉ (1577,803) được xác nhận thành công ở hai nhân vật; các tọa độ còn lại (mời, xác nhận, thoát) mới có tọa độ từ Nangong Yu, Lucia chỉ xác nhận trình tự. Nút `...` ~(1417,901) lệch ~8 px so với (1425,892) trong ghi chú cũ.
6. Mục 6 của phase-01 có cụm "lựa chọn khi cô ấy đứng giữa phố": mơ hồ; tôi hiểu là hành vi khi NPC đứng ở lối đi/chân cầu thang (Lucia `level_mismatch`) và ghi là chưa có quan sát. Nếu ý khác, cần người lập kế hoạch cho biết.
7. Thời điểm từng khung lấy từ mtime tệp hoặc tên tệp, chỉ mang tính tham khảo.
8. Không có thẻ `已过期` (Expired), bộ đếm, cuộn danh bạ, `already_completed` (xem `TODO-next-live-session.md`).

## Rủi ro

- Dung lượng ~58 MB (PNG không mất dữ liệu) cộng 25 MB fixture hiện có; nếu muốn nhẹ hơn cần chọn lại tập con hoặc dùng JPEG cho khung chỉ dùng OCR. Việc commit là của chủ dự án.
- Số thực trong CSV làm tròn 6 chữ số thập phân để qua kiểm `[0-9]{9,}`; sai khác < 5e-7, dưới nhiễu 0.07 px đã đo; Phase 4 replay cần dung sai, không so khớp từng bit với log gốc.
- Crop minimap giữ nguyên 210×255, chưa resize về 201×201 như prototype; Phase 3 tự resize.
- Hàng 1 của `joystick_log` có ảnh pre nằm trong `.debug/zzz_od_mcp/screenshot/` (ảnh gốc ngoài worktree); chỉ vùng minimap được cắt, không có UID.
- Mâu thuẫn/thiếu của phase-01 để người lập kế hoạch cân nhắc (không tự sửa): (a) phase nói "6 CSV" nhưng liệt kê 7 và `plan.md` nói "44 xung trong 6 CSV" (44 = 48 − 4 của `joystick_log`); (b) yêu cầu `rg '[0-9]{9,}'` rỗng buộc phải làm tròn số thực CSV và `confidence` OCR, nên fixture không phải bản sao nguyên văn log gốc.

Đã dừng sau Phase 1; không bắt đầu Phase 2.
