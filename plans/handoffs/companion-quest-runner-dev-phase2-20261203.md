# Giao Dev: Phase 2 (Quest profiles and contracts) của Companion Quest Runner

Bạn là Dev (cùng người đã làm Phase 1). Dùng skill `ak-cook` để thực hiện DUY NHẤT Phase 2:

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/phase-02-quest-profiles-and-fixtures.md`

## Đọc (và chỉ đọc)

1. `plan.md` các mục: Quyết định thiết kế, Phân loại lỗi và trạng thái dừng an toàn (cả bảng phụ mã lý do), Khóa pending và hết hạn, Ngân sách context, Cờ cấu hình.
2. `phase-02-quest-profiles-and-fixtures.md` (toàn bộ, kể cả mục 'Context: đọc / không đọc': làm đúng danh sách đó).
3. `tests/fixtures/quest/MANIFEST.md` và các fixture mà phase-02 chỉ định theo TÊN (đừng duyệt cả thư mục).
4. Mẫu cần theo trong mã hiện có: `knock_knock_mac/trust/profiles.py`, `ports.py`, `decisions.py` (chỉ các kiểu cần import), `progress.py`, `ocr_observer.py`, `textnorm.py`.
5. Phase-01 report của bạn: `plans/reports/verification-261203-2323-quest-phase1.md`.

## KHÔNG đọc

Báo cáo audit r1–r6 (`plans/reports/audit-*`), `app.py` nguyên file (Phase 2 không cần), các `tests/test_trust_*.py` lớn, ảnh trong `.od-test/`, và ảnh trong `tests/fixtures/quest/` ngoài những cái phase-02 nêu tên. Không xem ảnh trừ khi phase yêu cầu.

## Phạm vi

- CHỈ Phase 2. KHÔNG làm Phase 3 trở đi. KHÔNG sửa luồng Ben (`knock_knock_mac/trust/*`, `app.py`, `config.py`, `setting_flyout.py`). KHÔNG sửa file trong `plans/261203-1212-companion-quest-runner/` (người lập kế hoạch sửa chúng); nếu thấy phase-02 mâu thuẫn hoặc thiếu thông tin, ghi vào báo cáo và hỏi, đừng tự đoán rồi sửa kế hoạch.
- Tạo: gói `knock_knock_mac/quest/` (các file mà phase-02 liệt kê) và các test `tests/test_quest_*.py` mà phase-02 liệt kê. Quy ước mã theo `trust/` (import tương đối, kiểu đầy đủ, docstring/comment tiếng Trung như file lân cận). Không import Bagel. Không thêm dependency (validator JSON viết tay bằng stdlib, KHÔNG `jsonschema`).

## Ràng buộc bắt buộc

- Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`. Cây có sửa đổi chưa commit CÓ CHỦ ĐÍCH. Không `git checkout/reset/stash/clean`, không xóa file có sẵn. KHÔNG commit, KHÔNG push, KHÔNG bump version.
- Đọc trước `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/AGENTS.local.md`. Không sửa repo OD (`src/`), Bagel hay bản upstream.
- KHÔNG chạm game: không click/joystick/key/MCP game/Computer Use lên game; không khởi động/restart OD hay game.
- Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Chạy test bằng `pytest -q <file> | tail -n 30` (không in cả log). Kiểm cuối: `pytest -q tests | tail -n 15` (baseline 591 passed; số mới phải ≥ 591 + test mới, không test cũ nào đỏ), `python scripts/validate_plugin.py --repo . --strict`, `git diff --check`.
- Không bịa dữ liệu game: bước/đáp án chưa quan sát để `unknown`; theo hồ sơ JSON và bảng mã lý do trong kế hoạch; mọi mã lý do phát ra ở phase sau nằm trong `PENDING_EMITTERS` như phase-02 quy định.
- Tiếng Việt cho báo cáo/tài liệu; mỗi chữ Trung kèm nghĩa tiếng Anh trong ngoặc.

## Ngân sách context (bắt buộc)

- Dự kiến 110–150k token. Nếu bạn đã dùng quá khoảng 300k token: DỪNG và dùng skill `ak-handoff` để viết handoff vào `plans/handoffs/` (đã làm gì, bước tiếp theo, lệnh kiểm tra để resume, file đã tạo/sửa, rủi ro), rồi báo điều phối viên. Đừng tự cố làm hết.

## Kết thúc

1. Viết `plans/reports/phase-02-contract.md`: API công khai (tên file/hàm/lớp/enum và chữ ký) đã tạo, danh sách mã lý do đã có nơi phát và còn trong `PENDING_EMITTERS`, đường dẫn hồ sơ JSON, giới hạn validator, TODO cho Phase 3–7.
2. Viết `plans/reports/verification-<timestamp>-quest-phase2.md`: lệnh và kết quả (nguyên văn đuôi pytest, validate, diff --check), file tạo/sửa, điều chưa xác nhận, rủi ro, `Status` (`DONE` / `DONE_WITH_CONCERNS` / `BLOCKED` / `NEEDS_CONTEXT`).
3. DỪNG, không bắt đầu Phase 3. Gửi thông báo hoàn tất cho điều phối viên qua `orca orchestration` (nếu được phép), nêu đường dẫn hai báo cáo.
