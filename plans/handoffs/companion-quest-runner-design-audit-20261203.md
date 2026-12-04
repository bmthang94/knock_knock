# Handoff: audit thiết kế Companion Quest Runner (chỉ đọc + viết báo cáo)

Bạn là reviewer độc lập (Claude Opus 5.5). Nhiệm vụ: KIỂM TOÁN thiết kế trước khi triển khai, tìm lỗi thiết kế, giả định sai, rủi ro an toàn và lỗ hổng kiểm chứng. Không sửa kế hoạch, không viết mã sản phẩm.

## Đối tượng kiểm toán

`/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/plans/261203-1212-companion-quest-runner/` : `plan.md` và `phase-01` ... `phase-07`.

## Bằng chứng/nguồn để đối chiếu (đọc thật, đừng tin kế hoạch)

- Báo cáo khảo sát live: `plans/reports/` nếu đã được sao chép, nếu chưa thì `/Users/thangbui/.orca/bots/ceo/plans/reports/prototype-261203-minimap-navigator.md`, `observation-261203-nangong-yu-companion-flow.md`, `observation-261203-lucia-trust-flow.md`.
- Dữ liệu và prototype: `.od-test/nav_proto/` (`*.py`, `*_log.csv`, `dialogue_log.jsonl`, `evidence*/`, `CHECKPOINT.md` trong `evidence_lucia/`).
- Mã hiện có của plugin (worktree gốc): `knock_knock_mac/app.py`, `config.py`, `setting_flyout.py`, `trust/` (đặc biệt `ports.py`, `profiles.py`, `decisions.py`, `encounter_runner.py`, `progress.py`, `novelty.py`, `ocr_observer.py`, `lumina.py`), `tests/` (đặc biệt `test_trust_baseline_equiv.py`, `test_trust_runner.py`).
- Bagel (chỉ đọc, tham chiếu lịch sử): `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/plugins/zzz_bagel_plugin_bmthang94/` (`docs/heading.md`, `docs/navigation.md`, `bagel_mac/route/playcover_turn.py`, `LICENSE`).
- OD controller: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/src/one_dragon/base/controller/pc_controller_base.py` (`touch_drag_hold`, `touch_down`, `TOUCH_PRESS_WAIT`) và `src/zzz_od/controller/zzz_pc_controller.py`.
- Quy tắc: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/AGENTS.local.md`, `AGENTS.md`.

## Câu hỏi phải trả lời (mỗi câu có bằng chứng dòng/tệp cụ thể)

1. **Giả định sai/không chứng minh**: mỗi tuyên bố thực tế trong kế hoạch (tọa độ nút, tên neo OCR, số liệu `d>=3 px`, `~6 px/m`, giới hạn xung, `h_est`, "joystick tương đối camera", "minimap không xoay", tên hộp xác nhận, hành vi toast Trust, resume theo màn) đã được dữ liệu chứng minh bao nhiêu lần (bao nhiêu mẫu, bao nhiêu nhân vật/ngày)? Phân loại: đã đo nhiều lần / một mẫu / suy đoán. Phát hiện chỗ kế hoạch nói chắc hơn bằng chứng.
2. **An toàn (fail-closed)**: liệt kê mọi hành động có hậu quả không đảo ngược (mời tiêu lượt, chọn đáp án, thoát đồng hành làm mất nhiệm vụ, bấm nhầm cửa hàng/thanh toán, click lặp). Với từng cái: kế hoạch có chốt chặn và kiểm chứng cho nó không? Có đường nào mà một OCR sai/NPC di chuyển/loading chậm dẫn tới click sai? Có đường nào chạy vô hạn/kẹt không có điều kiện dừng? Đánh giá riêng: quy tắc "thoát đồng hành chỉ khi đã thấy toast Trust", khóa "chạy một lần" theo `invite_id`, và resume sau khi bị ngắt.
3. **Kiến trúc**: gói `quest/` + ports có hợp lý so với `trust/` hiện có không? Có nên tái dùng `EncounterRunner`/`ProgressStore`/`NoveltyLog` hay tách? Có trùng lặp hay coupling nào với `app.py` (4324 dòng) gây rủi ro hồi quy? Có điểm nào kế hoạch yêu cầu "tái dùng hàm của app.py" mà thực tế hàm đó gắn với Ben/Windows (phím Q, truyền tống) khiến phase 5 đánh giá sai công sức? Kiểm bằng đọc code thật.
4. **Điều hướng**: thuật toán (đo `shift`, thử lại một lần, quét góc, lấy nét nudge) có lỗ hổng không (ví dụ đo shift sai khi NPC/đám đông/xe di chuyển trong minimap, tầng/cầu thang, nhiều tầng, minimap bị che, đích di chuyển, marker 'edge' không có khoảng cách, `h_est` tự củng cố sai, kẹt hành lang L)? Trình giả lập 2D Phase 4 có đủ sát thực tế để cho kết quả đáng tin không, hay sẽ cho cảm giác an toàn giả? Đề xuất kịch bản mô phỏng bổ sung nếu thiếu.
5. **Kiểm chứng**: tiêu chí xong ở mỗi phase có kiểm được bằng lệnh không? Có phase nào chỉ "tự chứng minh bằng mô phỏng do chính mình viết" mà không chạm dữ liệu thật? Fixture đủ không, đủ đa dạng không, có nguy cơ UID/dữ liệu cá nhân? Phase 7 có khả thi (3 lượt mời/ngày, thẻ `[待办]` có thể không có)?
6. **Phạm vi và thứ tự**: phụ thuộc giữa phase có đúng không (Phase 3 ‖ 5, Phase 4 cần 3, 6 cần 4+5)? Ước lượng công sức hợp lý không? Có thứ gì thừa (YAGNI) hoặc thiếu (quan sát log, cấu hình, UI, tài liệu)? Có xung đột với phạm vi Ben hiện có hoặc quy tắc `AGENTS.local.md` (không commit/push, plugin độc lập, không sửa framework `src/`)?
7. **Độc lập plugin và giấy phép**: kế hoạch cấm import Bagel và yêu cầu viết lại bộ đọc quạt vàng: kiểm `LICENSE`, mức độ tương đồng giữa prototype `.od-test/nav_proto/minimap.py` và Bagel, và quy trình kế hoạch đưa ra có đủ không.
8. **Lỗi xử lý lỗi/quan sát**: logging, tóm tắt kết quả, `novelty` lưu ảnh (UID đã che?) có đủ để chẩn đoán lần chạy thất bại thực tế không?

## Ràng buộc

- CHỈ ĐỌC. Được ghi duy nhất một file: `plans/reports/audit-261203-companion-quest-runner-design.md` trong worktree. Không sửa `plans/261203-1212-companion-quest-runner/*`, không sửa mã, không sửa `.od-test/`.
- KHÔNG chạm game: không click/joystick/key, không dùng MCP game, không Computer Use lên game, không khởi động OD/MCP.
- Không commit/push/reset/stash. Không chạy lệnh phá hủy. Chạy test hiện có được phép nếu giúp kiểm chứng (`/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python -m pytest -q tests` với `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`); không thay đổi trạng thái worktree. Có một worker khác (triển khai) có thể đang làm Phase 1 trong cùng worktree: đừng đụng tới file nó tạo; nếu thấy `tests/fixtures/quest/` hoặc `knock_knock_mac/quest/` xuất hiện, đừng coi chúng là bằng chứng của thiết kế đã được chấp nhận.
- Tiếng Việt; MỖI chữ Trung xuất hiện trong báo cáo kèm nghĩa tiếng Anh trong ngoặc.

## Đầu ra

Báo cáo gồm: (a) tóm tắt 10 dòng và phán quyết (`GO`, `GO_WITH_CHANGES`, `NO_GO`); (b) bảng phát hiện xếp hạng `BLOCKER / HIGH / MEDIUM / LOW`, mỗi dòng gồm: vị trí trong kế hoạch, bằng chứng (đường dẫn:dòng hoặc ảnh), vấn đề, hậu quả nếu bỏ qua, sửa đổi cụ thể đề xuất (văn bản thay thế hoặc bước cần thêm, đủ chi tiết để người lập kế hoạch áp dụng nguyên văn); (c) bảng "tuyên bố đã chứng minh vs suy đoán"; (d) các câu hỏi cần chủ dự án quyết; (e) danh sách thay đổi tối thiểu bắt buộc trước khi triển khai Phase 2 trở đi. Kết thúc bằng `Status` (DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT). Không khen chung chung; chỉ nêu điều có bằng chứng. Khi hoàn tất, gửi thông báo cho điều phối viên bằng `orca orchestration` theo hướng dẫn của worker.
