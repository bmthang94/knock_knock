# Handoff: implement Companion Quest Runner (Phases 1-6)

Dùng skill `ak-cook` để thực hiện kế hoạch:

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/plan.md`

(đọc `plan.md` rồi từng `phase-NN-*.md`; mỗi phase tự chứa bối cảnh, file, bước, lệnh kiểm tra và tiêu chí xong).

## Phạm vi giao

- Làm Phase 1 → 6 (offline hoàn toàn). Thứ tự: 1, 2, rồi 3 và 5 (độc lập, sửa file khác nhau), 4, 6.
- Phase 7 chỉ làm các phần KHÔNG chạm game: chạy `ak-code-review` trên diff `quest/` + chỗ nối, chạy toàn bộ test và `validate_plugin --strict`, cập nhật `plan.md` và viết báo cáo cuối. KHÔNG chạy live: không gửi bất kỳ click/joystick/key nào vào game, không khởi động/restart OD, MCP hay game, không dùng Computer Use lên cửa sổ game. Phần live cần chủ dự án.

## Ràng buộc bắt buộc

- Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`, HEAD `5caab7c`. Cây có sửa đổi chưa commit CÓ CHỦ ĐÍCH (luồng Ben Trust: `app.py`, `config.py`, `setting_flyout.py`, `trust/`, `tests/test_trust_*`, `docs/gameplay/`, `plans/`, `.od-test/`). Không hoàn tác, không `git checkout/reset/stash/clean`, không xóa file có sẵn.
- Không commit, không push, không bump version. (`AGENTS.local.md` của repo OD: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/AGENTS.local.md` phải đọc trước; không sửa repo OD, không sửa `src/`, không sửa plugin Bagel hay các bản upstream nguyên bản.)
- Không sửa luồng Ben: mọi file mới nằm trong `knock_knock_mac/quest/` và `tests/test_quest_*`; chỉ chỉnh `app.py`, `config.py`, `setting_flyout.py` ở chỗ nối mỏng được kế hoạch cho phép và chứng minh bằng test cũ không đổi (`tests/test_trust_baseline_equiv.py`, `tests/test_contact_traversal.py`).
- Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Kiểm tra: `pytest -q tests`, `python scripts/validate_plugin.py --repo . --strict`, `git diff --check`.
- Phong cách mã: giống file hiện có trong `knock_knock_mac/trust/` (import tương đối, kiểu đầy đủ, docstring/comment tiếng Trung như file lân cận). Plugin phải tự chứa: không import Bagel.
- Báo cáo/tài liệu tiếng Việt; MỖI chữ Trung xuất hiện trong văn bản nói với người dùng phải kèm nghĩa tiếng Anh trong ngoặc. Báo cáo vào `plans/reports/`, ghi checkpoint (đã xong gì, bước tiếp theo, lệnh resume) vào từng file phase sau mỗi phase.
- Fixture/ảnh: chỉ dùng ảnh đã che UID (vùng (1380,1010)-(1920,1080)); kiểm bằng mắt từng ảnh toàn khung trước khi đưa vào repo; không đưa UID vào repo hay báo cáo.
- Nguồn bằng chứng: `.od-test/nav_proto/` trong worktree (`evidence*/`, `*_log.csv`, `dialogue_log.jsonl`, script prototype) và ba báo cáo trong `/Users/thangbui/.orca/bots/ceo/plans/reports/` (`prototype-261203-minimap-navigator.md`, `observation-261203-nangong-yu-companion-flow.md`, `observation-261203-lucia-trust-flow.md`).
- Không bịa dữ liệu game: đáp án/neo chưa quan sát thì để `Source.UNKNOWN` và để runner dừng; ghi rõ chỗ chưa xác nhận (ví dụ lựa chọn mở đầu của Nangong Yu: xác nhận từ `dialogue_log.jsonl` và ảnh, không đoán).
- Nếu gặp mâu thuẫn giữa kế hoạch và code/dữ liệu thực tế, ghi lại trong phase và chọn phương án an toàn (fail-closed); đừng mở rộng phạm vi. Không thêm registry/plugin system.

## Kết thúc

Báo cáo cuối (tiếng Việt) trong `plans/reports/verification-<timestamp>-quest-runner-offline.md`: phase nào xong, lệnh và kết quả test (số test đạt, nguyên văn đuôi pytest), danh sách file tạo/sửa, các điểm chưa kiểm chứng live, rủi ro, và `Status` (`DONE`, `DONE_WITH_CONCERNS`, `BLOCKED`, `NEEDS_CONTEXT`). Gửi thông báo hoàn tất cho điều phối viên qua `orca orchestration` theo hướng dẫn của worker.
