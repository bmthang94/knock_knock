# Giao Dev: Phase 8 của Companion Quest Runner

Bạn là Dev (Devin). Dùng skill `ak-cook` để thực hiện DUY NHẤT Phase 8:

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/phase-08-app-integration.md`

## Đọc (và chỉ đọc)
1. `plan.md` các mục: Quyết định thiết kế, Phân loại lỗi và trạng thái dừng an toàn (cả bảng phụ mã lý do), Khóa pending và hết hạn, Ngân sách context, Điều kiện chạy thật.
2. `phase-08-app-integration.md` (toàn bộ, kể cả mục 'Context: đọc / không đọc': làm đúng danh sách đó; mục này thắng mọi danh sách khác).
3. Hợp đồng phase trước: `plans/reports/phase-07-contract.md` (API công khai đã có; đừng đọc lại mã trừ khi hợp đồng thiếu) và `plans/reports/phase-NN-contract.md` của các phase phụ thuộc được ghi trong frontmatter `dependencies` của phase này.
4. `tests/fixtures/quest/MANIFEST.md` và các fixture mà phase chỉ định theo TÊN (đừng duyệt cả thư mục; kiểm tên thật bằng `ls`).

## KHÔNG đọc
Báo cáo audit (`plans/reports/audit-*`), `CHANGES-after-audit.md`, `app.py` nguyên file (chỉ đọc khoảng dòng do phase chỉ định), các `tests/test_trust_*.py` lớn, ảnh trong `.od-test/`, và ảnh trong `tests/fixtures/quest/` ngoài những cái phase nêu tên. Không xem ảnh trừ khi phase yêu cầu.

## Phạm vi và ràng buộc
- CHỈ Phase 8. KHÔNG làm phase khác. KHÔNG sửa luồng Ben (`knock_knock_mac/trust/*`) và `app.py`/`config.py`/`setting_flyout.py` trừ khi phase này tường minh yêu cầu. KHÔNG sửa file trong `plans/261203-1212-companion-quest-runner/` (người lập kế hoạch sửa chúng); nếu phase mâu thuẫn/thiếu thông tin, ghi vào báo cáo và hỏi, đừng tự đoán rồi sửa kế hoạch.
- Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`. Cây có sửa đổi chưa commit CÓ CHỦ ĐÍCH: không `git checkout/reset/stash/clean`, không xóa file có sẵn. KHÔNG commit, KHÔNG push, KHÔNG bump version.
- Đọc trước `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/AGENTS.local.md`. Không sửa repo OD (`src/`), Bagel hay upstream. Không import Bagel; không thêm dependency.
- KHÔNG chạm game: không click/joystick/key/MCP game/Computer Use lên game; không khởi động/restart OD hay game.
- Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Test: `pytest -q <file> | tail -n 30`; kiểm cuối `pytest -q tests | tail -n 15` (không test cũ nào đỏ), `python scripts/validate_plugin.py --repo . --strict`, `git diff --check`.
- Không bịa dữ liệu game; theo hồ sơ JSON, bảng mã lý do và `PENDING_EMITTERS` (xóa khỏi dict các mã phase này phát ra, kèm test). Quy ước mã theo `trust/` và các file `quest/` đã có. Tiếng Việt cho báo cáo/tài liệu; chữ Trung kèm nghĩa tiếng Anh trong ngoặc.

## Ngân sách context (bắt buộc)
Dự kiến 120–180k token. Quá cận trên nhưng dưới 300k: ghi cảnh báo vào contract và tiếp tục. Tới khoảng 300k: DỪNG và dùng skill `ak-handoff` viết handoff vào `plans/handoffs/` (đã làm gì, bước tiếp theo, lệnh resume, file đã tạo/sửa, rủi ro), rồi báo điều phối viên. 400k là giới hạn cứng.

## Kết thúc
1. Viết `plans/reports/phase-08-contract.md` (hoặc `phase-8-contract.md` nếu n≥10): API công khai (file/hàm/lớp/enum, chữ ký), mã lý do đã phát và còn trong `PENDING_EMITTERS`, quyết định/độ lệch so với kế hoạch, TODO cho phase sau.
2. Viết `plans/reports/verification-<timestamp>-quest-phase8.md`: lệnh và kết quả (nguyên văn đuôi pytest, validate, diff --check), file tạo/sửa, điều chưa xác nhận, rủi ro, `Status` (`DONE` / `DONE_WITH_CONCERNS` / `BLOCKED` / `NEEDS_CONTEXT`).
3. DỪNG, không bắt đầu phase sau. Gửi thông báo hoàn tất cho điều phối viên qua `orca orchestration` (nếu được phép), nêu đường dẫn hai báo cáo.

## Lưu ý riêng từ Phase 7 (bắt buộc)
Contract Phase 7 báo: quyết định resume đứng TRƯỚC runner trong `run_logged`, nên node `同行-运行` (Companion-run) PHẢI gọi `run_logged`, KHÔNG gọi `QuestRunner` trực tiếp. `PENDING_EMITTERS` hiện rỗng; Phase 8 không được thêm mã mới vào dict. Dry-run và `quest_perception_probe` đầy đủ thuộc phạm vi Phase 8 theo phase-08: hoàn thiện đúng yêu cầu phase.
