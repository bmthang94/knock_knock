---
title: "Phase 9: Live verification"
status: todo
priority: P2
effort: 4h
dependencies: [8]
---

# Phase 9: Live verification

## Goal

Kiểm chứng quest runner trên game thật qua GUI OD, phân biệt rõ hai kiểu chạy: **quest-only** (vào thẳng khi đã có thẻ `[待办]` (To-do), không phụ thuộc luồng legacy) và **một-lượt-đủ** (dọn → mời → quest → xác nhận, chỉ chạy sau khi seam/luồng mời được ghép nối xong).

## Context

- Quest-only không gọi `Transport`, không đọc `剩余邀约` (Remaining invitations), và yêu cầu đã có thẻ `[待办]` (To-do).
- Một-lượt-đủ dùng luồng legacy: vẫn `Transport` và đọc `剩余邀约` (Remaining invitations). Luồng mời hiện thiếu click xác nhận chọn nhân vật, nên không được đánh dấu kiểu chạy này là đã kiểm chứng trước khi ghép nối xong.
- Chạy mời thật tiêu lượt trong ngày; phải hỏi chủ dự án trước theo `AGENTS.local.md`.
- `zzz_od` MCP không nạp plugin bên thứ ba; chỉ dùng để chụp ảnh, OCR, đối chiếu khung hình mốc và quan sát độc lập. Chạy plugin thật phải dùng computer-use (`orca computer`) điều khiển GUI OD ở trang OneDragon, nút Run cạnh app. `click_game`/`touch_drag` của MCP chỉ dùng khi MCP có quyền virtual input sau khi khởi động lại theo `AGENTS.local.md`. Mỗi thao tác game cần chủ dự án đồng ý; dừng khi ngoài danh sách cho phép; lưu ảnh/log đã che UID theo quy ước.

## Context: đọc / không đọc
Đọc: contract các phase; `TODO-next-live-session.md`; log/ảnh live mới; báo cáo verification mới.
Không đọc: audit, toàn bộ ảnh cũ, `app.py`.
Ước tính context: 100–200k token.

## Files to Create / Modify

- Create: `plans/reports/verification-<timestamp>-quest-runner-live.md`.
- Create: ảnh/log đã che UID trong `.od-test/quest_live/`.
- Modify nếu cần: `docs/gameplay/knock-knock.md`, hồ sơ JSON, fixture bổ sung.

Trước khi chạy, đọc checklist `TODO-next-live-session.md` trong thư mục kế hoạch và đánh dấu mục nào đã thu được. Đồng thời theo mục “Dữ liệu cần theo dõi khi chạy thật để nghiệm thu” trong file đó để ghi đủ chỉ số/log/ảnh.

## Tasks & Steps

1. `perception-live`: chủ dự án tự đi bằng tay trong world; plugin chỉ chụp/đo shift/heading/marker bằng `quest_perception_probe`; chạy khô bộ phân loại màn trên màn thường ngày. Ghi riêng kết quả `perception-live`.
2. Kiểm điều kiện quest-only: game ở world bình thường bất kỳ; đã có thẻ `[待办]` (To-do); chủ dự án đồng ý; `quest_runner_enabled=True`; các cờ Ben/học/đồng hồ tắt.
3. Chạy khô: chủ dự án tự đưa game tới từng màn (danh bạ/thẻ, hộp mời, world đồng hành, thoại, lựa chọn, free-walk, panel thoát). Ở mỗi màn chạy `quest_dry_run` một lần, so quyết định đầu tiên với màn nhìn bằng mắt; dừng nếu sai.
4. Chạy quest-only có giám sát: một nhân vật mỗi vòng, tối đa 3 nhiệm vụ nếu còn thẻ hợp lệ; ghi xung/click/màn lạ; chụp mốc sau mời, lúc lấy nét, trước/sau tương tác, toast Trust, panel thoát, world cuối. Che UID.
5. Một-lượt-đủ: chỉ chạy sau khi luồng mời legacy đã được sửa và seam nối xong, và chỉ khi chủ dự án đồng ý tiêu lượt mời trong ngày. Quy trình: dọn hết hạn → mời tối đa 3 → quest runner → `同行-确认` (Companion-confirm). Ghi số thẻ `[已办]` (Done), `pending_verify`, `awaiting_done`, `skipped_no_profile`.
6. Quan sát riêng: nếu thấy `剩余邀约` (Remaining invitations) hoặc bộ đếm đổi sau khi bắt đầu đồng hành thì chụp/ghi; chỉ là dữ liệu, không thay đổi quest core.
7. Thử đóng ngang có chủ đích khi chủ dự án đồng ý: tắt OD ở bước an toàn, mở lại, đối chiếu `quest_runs/<run_id>.jsonl` và `resume_decision`; không thử ở màn xác nhận có hậu quả.
8. So sánh khảo sát: tổng xung, tỉ lệ xung đi được, vật cản, màn lạ, lựa chọn ngoài hồ sơ, số lần `trust_not_observed`, số thẻ vẫn `[待办]` (To-do) sau khi thoát.
9. Màn lạ/lựa chọn ngoài hồ sơ: chỉ thêm dữ liệu khi có bằng chứng quan sát, thêm fixture + test, chạy lại lượt sau.
10. Review diff bằng `ak-code-review`; sửa phát hiện nghiêm trọng.
11. Chốt: test, validate, `git diff --check`; cập nhật `plan.md`, tài liệu, báo cáo cuối với phần đã kiểm chứng quest-only/perception và phần một-lượt-đủ còn chờ ghép nối. `DONE_WITH_CONCERNS` được chấp nhận khi không có thẻ `[待办]` (To-do) hoặc một-lượt-đủ chưa thể chạy vì luồng legacy chưa sửa.
12. Không commit, không push, không bump version.

## Verification

- Báo cáo live có lệnh chạy, cờ cấu hình, thời gian, số xung/click, bảng sự kiện, ảnh mốc, kết luận.
- `perception-live`, dry-run, quest-only, và (nếu đủ điều kiện) một-lượt-đủ đều có bằng chứng riêng.
- Toàn bộ test và `validate_plugin --strict` xanh.

## Success Criteria

- [ ] `perception-live` hoàn thành và ghi riêng.
- [ ] Quest-only chạy hết ít nhất một thẻ trên game thật, hoặc blocker được ghi rõ.
- [ ] Một-lượt-đủ được kiểm chứng nếu seam/luồng mời đã xong; nếu chưa, báo cáo ghi rõ là chưa kiểm chứng vì điều kiện tiên quyết.
- [ ] Không click nào ngoài danh sách cho phép; không click lặp khi không có hiệu lực.
