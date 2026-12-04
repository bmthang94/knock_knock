# Giao Dev: Phase 1 (Baseline and evidence) của Companion Quest Runner

Bạn là Dev. Dùng skill `ak-cook` để thực hiện DUY NHẤT Phase 1 của kế hoạch:

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/phase-01-baseline-and-evidence.md`

Đọc `plan.md` (mục Quyết định, Phân loại lỗi, Tuyên bố đã chứng minh) rồi `phase-01-baseline-and-evidence.md`; `CHANGES-after-audit.md` cho biết phase-01 đã được sửa theo audit (F21 kiểm UID bằng regex số và lọc OCR theo vùng; N6 fixture mở rộng: 7 CSV + `kind_norm`, crop theo hàng, JSON luồng mời/thoát, thẻ Nangong Yu ở `.od-test/evidence/`).

## Phạm vi

- CHỈ Phase 1. KHÔNG làm Phase 2 trở đi, KHÔNG tạo `knock_knock_mac/quest/`, KHÔNG sửa mã sản phẩm (`knock_knock_mac/*`), KHÔNG sửa `plans/261203-1212-companion-quest-runner/*` (người lập kế hoạch đang sửa các file này song song; nếu thấy phase-01 mâu thuẫn hoặc thiếu, ghi vào báo cáo và hỏi, đừng tự sửa kế hoạch).
- Được tạo/sửa: `plans/reports/*` (sao chép ba báo cáo khảo sát), `tests/fixtures/quest/` + `MANIFEST.md`, `docs/gameplay/knock-knock.md` (thêm mục luồng thẻ danh bạ và so sánh ba nhánh theo đúng phase-01), và một báo cáo kết quả của bạn.

## Ràng buộc bắt buộc

- Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`. Cây có sửa đổi chưa commit CÓ CHỦ ĐÍCH (luồng Ben Trust, `.od-test/`, `plans/`, `docs/gameplay/`...). Không hoàn tác, không `git checkout/reset/stash/clean`, không xóa file có sẵn. KHÔNG commit, KHÔNG push, KHÔNG bump version.
- Đọc trước `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/AGENTS.local.md`. Không sửa repo OD (`src/` v.v.), không sửa plugin Bagel hay bản upstream nguyên bản.
- KHÔNG chạm game: không click/joystick/key, không MCP game, không Computer Use lên game, không khởi động/restart OD hay game.
- Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Baseline: `pytest -q tests`, `python scripts/validate_plugin.py --repo . --strict`, `git diff --check` (audit đã đo `591 passed` ở HEAD hiện tại; ghi con số bạn thấy).
- UID/quyền riêng tư: chỉ dùng ảnh đã che UID (vùng (1380,1010)–(1920,1080)); NHÌN BẰNG MẮT từng ảnh toàn khung trước khi đưa vào repo; bỏ item OCR có tâm trong vùng đó khi sinh JSON; kiểm bằng `rg -n '[0-9]{9,}' tests/fixtures/quest` (loại trừ hash nêu trong `MANIFEST.md`) phải rỗng. Không đưa UID vào repo hay báo cáo.
- Không bịa dữ liệu: `MANIFEST.md` ghi nguồn, thời điểm, nhân vật, màn, ghi chú nhận dạng, và 'đã nhìn bằng mắt: có/không'. Điều chưa xác nhận (ví dụ lựa chọn mở đầu Nangong Yu chỉ có văn bản, chưa có ảnh đã che) ghi rõ là chưa có.
- Báo cáo/tài liệu tiếng Việt; MỖI chữ Trung xuất hiện trong văn bản nói với người dùng kèm nghĩa tiếng Anh trong ngoặc.
- Mã/bằng chứng nguồn: `.od-test/nav_proto/` (`evidence*/`, `fixtures/`, `*_log.csv`, `dialogue_log.jsonl`, `evidence_lucia/CHECKPOINT.md`) và ba báo cáo trong `/Users/thangbui/.orca/bots/ceo/plans/reports/` (`prototype-261203-minimap-navigator.md`, `observation-261203-nangong-yu-companion-flow.md`, `observation-261203-lucia-trust-flow.md`).

## Kết thúc

Sau Phase 1: cập nhật checkpoint trong chính `phase-01-baseline-and-evidence.md` là việc của người lập kế hoạch, nên KHÔNG sửa file đó; thay vào đó viết `plans/reports/verification-<timestamp>-quest-phase1.md` gồm: lệnh và kết quả (nguyên văn đuôi pytest, validate, diff --check), danh sách file tạo/sửa, số fixture và nguồn, điểm chưa xác nhận, rủi ro, và `Status` (`DONE` / `DONE_WITH_CONCERNS` / `BLOCKED` / `NEEDS_CONTEXT`). Rồi DỪNG, không bắt đầu Phase 2. Gửi thông báo hoàn tất cho điều phối viên qua `orca orchestration` (nếu được phép), nêu đường dẫn báo cáo.
