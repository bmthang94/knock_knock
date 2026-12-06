---
title: "Phase 1: Baseline and evidence"
status: todo
priority: P1
effort: 3h
dependencies: []
---

# Phase 1: Baseline and evidence

## Goal

Khóa lại trạng thái xuất phát (test xanh, cây làm việc nguyên vẹn) và chuyển bằng chứng live ngày 2026-12-03 thành fixture/tài liệu nằm trong repo, để mọi phase sau chỉ cần chạy offline.

## Context

- Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`, HEAD `5caab7c`. Cây có sửa đổi chưa commit **có chủ đích** (luồng Ben Trust); không được hoàn tác, không commit.
- Repo OD `AGENTS.local.md` bắt buộc đọc. Báo cáo tiếng Việt; chữ Trung kèm tiếng Anh.
- Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`.
- Quyết định Q4: cần chủ dự án cung cấp ảnh đã che UID cho hai lựa chọn mở đầu của Nangong Yu và hộp xác nhận mời; nếu thiếu, Phase 2/6 phải ghi giới hạn replay thay vì đoán.
- Điều kiện xuất phát đã chốt cho quest-only: Knock Knock mở được từ world bình thường bất kỳ; không cần `录像店` (Video store). Nguồn: chủ dự án + quan sát live 2026-12-03 ở Lumina Square/Chenghui Ping.

## Files to Create / Modify

- Create/verify: `plans/reports/prototype-261203-minimap-navigator.md`, `observation-261203-nangong-yu-companion-flow.md`, `observation-261203-lucia-trust-flow.md` (kiểm `cmp`; nếu đã giống thì bỏ qua, không chép lại).
- Create: `tests/fixtures/quest/` (ảnh/crop đã che UID + JSON OCR chọn lọc, xem Tasks) và `tests/fixtures/quest/MANIFEST.md`.
- Create: `tests/fixtures/quest/nav_csv/` chứa 7 CSV đã làm sạch.
- Modify: `docs/gameplay/knock-knock.md` (thêm mục luồng thẻ danh bạ và so sánh ba nhánh Ben / Nangong Yu / Lucia).

## Tasks & Steps

1. Chạy baseline: `pytest -q tests`, `python scripts/validate_plugin.py --repo . --strict`, `git diff --check`; ghi số test đạt vào `MANIFEST.md` để so sánh sau này. Ghi `git status --short` hiện tại.
2. Kiểm ba báo cáo đã có trong `plans/reports/` bằng `cmp`; nếu đã giống nguồn thì bỏ qua, nếu khác/thiếu mới sao chép.
3. Chọn fixture từ `.od-test/nav_proto/` và `.od-test/evidence/` (nguồn là ảnh đã che UID vùng (1380,1010)–(1920,1080); kiểm lại bằng mắt trước khi đưa vào repo, và bỏ ảnh nào còn UID):
   - Minimap crop cho mọi hàng của 7 CSV (`joystick_log`, `block_probe_log`, `block2_log`, `quest_nav_log`, `quest2_log`, `lucia_nav_log`, `focus_probe_log`) có ảnh pre/post.
   - Chép 7 CSV vào `tests/fixtures/quest/nav_csv/`, bỏ cột `pre/post/resp` có đường dẫn tuyệt đối, thêm cột `kind_norm ∈ {primary, retry, sweep, forward_after_sweep, focus, manual}` theo bảng ánh xạ ghi trong MANIFEST; `joystick_log`/`focus_probe` không có `kind` ⇒ `primary`/`focus`.
   - Crop nhãn NPC có/không mũi tên `◀▶` (Focus arrows): `evidence_c/focus/fp2_confirm_label.png`, `evidence_c/watch/label_zoom.jpg`, `evidence_lucia/focus14_confirm_label.png`, `evidence_c/c2p3_*` và các frame không mũi tên.
   - Toàn khung 1920×1080 chỉ cho các màn nhận dạng: thẻ danh bạ, hộp xác nhận mời, loading, lựa chọn hội thoại, màn đen kể chuyện (intertitle), toast `信赖度提升` (Trust increased) / `信赖度大幅提升` (Trust greatly increased), HUD đồng hành, panel `退出同行` (Exit companion mode), hộp xác nhận thoát, world sau thoát. Đặt tên theo bước.
   - `.od-test/evidence/ben_lumina_kk0_masked_20261203_141445.png` (+ JSON đã lọc UID) cho thẻ Nangong Yu; mọi `*_analyze.json` của luồng mời/thoát Lucia và `evidence_c/exit/`.
   - JSON OCR (từ `dlg*_analyze.json`, `dialogue_log.jsonl`) tối thiểu để dựng replay: bỏ mọi trường chứa UID.
4. Ghi `MANIFEST.md`: mỗi fixture gồm nguồn, thời điểm, nhân vật, màn, ghi chú nhận dạng, bảng ánh xạ `kind_norm`, và đã nhìn bằng mắt (có/không). Riêng hai lựa chọn mở đầu/hộp mời Nangong Yu phải ghi rõ là có fixture ảnh hay chỉ có nguồn văn bản.
5. Cập nhật `docs/gameplay/knock-knock.md` bằng dữ liệu đã quan sát (không suy đoán): bước theo thứ tự, vị trí nút (`...` ~(1417,901), `确认` (Confirm) mời ~(1151,650), tương tác (1577,803), tiếp tục thoại ~(1524,960), thoát đồng hành ~(362,71) → ~(970,735) → ~(1114,625)), đánh dấu rõ tọa độ nào đã xác nhận hai lần. Ghi rõ điều đó áp dụng cho quest-only; luồng legacy vẫn giữ hành vi hiện có.
6. Trong tài liệu ghi các điều chưa chắc: một lần chạy mỗi nhân vật; điểm hẹn/vật cản có thể đổi; lựa chọn khi cô ấy đứng giữa phố; Ben không có chế độ `自由同行` (Free companion) theo báo cáo Ben cũ.

## Verification

- `pytest -q tests` (cùng số test với baseline, cộng không đổi).
- `rg -n "UID" tests/fixtures/quest` không có số UID thật; nhìn bằng mắt từng ảnh toàn khung.
- `rg -n '[0-9]{9,}' tests/fixtures/quest` không có kết quả (loại trừ hash đã liệt kê trong MANIFEST); khi sinh JSON fixture, bỏ mọi item OCR có tâm trong (1380,1010)–(1920,1080), không chỉ lọc theo chữ.
- `git diff --check`; `git status --short` chỉ thêm file mới và `docs/gameplay/knock-knock.md`.

## Success Criteria

- [ ] Baseline ghi lại, không test nào đỏ vì phase này.
- [ ] Fixture + MANIFEST đủ để dựng replay Phase 2/3/6 mà không cần game.
- [ ] Không có UID trong repo.
