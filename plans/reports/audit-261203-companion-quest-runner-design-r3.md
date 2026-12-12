# Review lần 3: Companion Quest Runner (`plans/261203-1212-companion-quest-runner/`)

Ngày 2026-12-03, review độc lập, chỉ đọc. Tôi không chạm game và không sửa kế hoạch, mã, `.od-test/` hay các báo cáo trước. File duy nhất được ghi là báo cáo này.

Các lệnh đã chạy (chỉ đọc):

- `ak plan validate plans/261203-1212-companion-quest-runner` → `[OK] ... is a valid plan directory` (exit 0).
- `pytest -q -p no:cacheprovider tests` (TZ=Asia/Ho_Chi_Minh, LC_ALL=C.UTF-8, PYTHONDONTWRITEBYTECODE=1) → **591 passed**, 132 s, bằng baseline r1/r2. `git status --short` không đổi trước và sau khi chạy.
- Effort trong frontmatter: 3+4+7+13+10+6+4+4 = **51h**, khớp `plan.md:6`.
- Tra mã đối chiếu: `scripts/build_zip.py:17` và `scripts/validate_plugin.py:235-240` (đóng gói mọi file; cấm file phụ thuộc bên thứ ba). `trust/profiles.py:25-31` (`Source` chỉ có `guide|observed|unknown|od_agent`). `uv.lock:282` của OD: `jsonschema` chỉ là phụ thuộc gián tiếp, không có trong `pyproject.toml`.
- Quét các từ khóa tiêu hao (`次数` (count), `消耗` (consume), `扣` (deduct), `花费` (cost), `购买` (purchase), `钻` (gems), `¥`) trên mọi `*_analyze.json` và `dialogue_log.jsonl` trong `.od-test/nav_proto/evidence*`: **0 kết quả**. Chưa có bằng chứng lớp chặn D chặn nhầm trong thoại.

## (a) Phán quyết

**`GO_WITH_CHANGES`**

1. N1–N19 của r2: 13 mục đã sửa đúng, 2 mục là thay thế hợp lệ theo quyết định mới, 4 mục còn sửa một phần (N5, N12, N13, N18). Tám mục F "sửa một phần" của r2 nay đều đúng hoặc đã được thay thế hợp lệ.
2. Thứ tự phase sau khi tách 6/7, frontmatter, effort 51h và `ak plan validate` đều đúng. Chạy song song Phase 3 ‖ 5 vẫn an toàn.
3. Quyết định mới số 1 (thoát khi đã ở `自由同行` (Free companion) mà không cần `trust_seen`) đã được ghi nhất quán ở plan.md, phase-05 và phase-06; mã `trust_unconfirmed_free_walk` không còn ở đâu. Rủi ro còn lại là có thể thoát trước khi game ghi nhận Trust. Plugin vẫn ghi "hoàn thành" và chỉ cảnh báo, nên cần đo ở Phase 8 (N26).
4. Còn 5 lỗi HIGH nằm ở các phần mới thêm. N20: runlog ghi-trước chưa có bảng quyết định resume cho từng loại hành động, nên có thể click lại một lựa chọn. N21: ghi runlog thất bại thì không có hành vi fail-closed. N22: vòng nhiều nhiệm vụ dừng cả lượt, hoặc đánh giá sai, khi thẻ vừa làm xong vẫn còn hiện `[待办]` (To-do). N23: bộ nạp JSON thiếu nhiều chốt an toàn khi nhập file từ người khác, và không được dùng `jsonschema`. N24: chế độ dry-run mâu thuẫn giữa Phase 7 và Phase 8.
5. Các lỗi đều sửa được bằng văn bản kế hoạch, không phải đổi kiến trúc. Sau khi áp dụng mục (d) thì có thể chạy `ak-cook` từ Phase 1. Phase 1 không phụ thuộc vào mục nào trong (d), nên có thể bắt đầu ngay.

## (b) Trạng thái N1–N19 và các F của r2

| Mục | Trạng thái | Vị trí | Ghi chú |
|---|---|---|---|
| N1 | ĐÃ SỬA ĐÚNG | phase-02:23, :27, :30; phase-05:36; phase-06:34; plan.md:37 | `event_id` và `QuestProgressStore` nằm ở Phase 2. Nhỏ: phase-02:30 nhắc `_trust_base_dir()`, là phương thức của app, trong một module thuần; nên ghi "đường dẫn được tiêm vào" |
| N2 | ĐÃ SỬA ĐÚNG | phase-02:34 | — |
| N3 | THAY THẾ HỢP LỆ | plan.md:40; phase-05:38; phase-06:19, :32, :36 | Khớp quyết định mới. Nhỏ: phase-06:36 ghi "kiểm danh tính/checkpoint" (dấu "/" mơ hồ), trong khi phase-05:38 yêu cầu checkpoint **và** tên trong hộp thoát. Nên đổi "/" thành "và" |
| N4 | ĐÃ SỬA ĐÚNG | phase-03:32; phase-04:41, :45 | — |
| N5 | SỬA MỘT PHẦN | plan.md:52-61; phase-02:38; phase-07:29 | Bảng đã thay. Còn lại: phase-04:38-39 vẫn dùng `blocked` làm tín hiệu nội bộ để quét góc thay vì `pulse_blocked`. Tên status của `NavResult` (`timeout`, `stopped`, `interacted_ready`) không khớp mã trong bảng (`timeout_nav`, `user_stop`). phase-04:40 kết thúc bằng "`lost_target`/`blocked`" trong khi bảng đã có `focus_exhausted`. Các phần mới dùng hoặc cần mã chưa có trong bảng (N25) |
| N6 | ĐÃ SỬA ĐÚNG | phase-01:27, :34-41; phase-03:42; phase-04:17; phase-05:44 | — |
| N7 | ĐÃ SỬA ĐÚNG | phase-04:38, :43 | — |
| N8 | ĐÃ SỬA ĐÚNG | phase-03:31, :42; phase-04:38 | — |
| N9 | ĐÃ SỬA ĐÚNG | phase-04:37, :41 | — |
| N10 | ĐÃ SỬA ĐÚNG | phase-02:36, :45 | — |
| N11 | ĐÃ SỬA ĐÚNG | phase-05:21, :28 | — |
| N12 | SỬA MỘT PHẦN | phase-07:30-31; phase-08:29, :31 | Cờ đã có, nhưng ngữ nghĩa mâu thuẫn (N24) |
| N13 | SỬA MỘT PHẦN | plan.md:59, :68; phase-05:32 | Đóng pending khi thấy `[已办]` (Done) đã có. Hướng dẫn người chơi mới có cho 2 mã. Thiếu cho `exit_name_mismatch`: game bị để lại ở hộp xác nhận thoát, người chơi phải bấm `取消` (Cancel). Thiếu cả cho `companion_unknown` và `other_companion_active`. Chấp nhận để làm khi triển khai |
| N14 | ĐÃ SỬA ĐÚNG | phase-06:36 | — |
| N15 | ĐÃ SỬA ĐÚNG | phase-06:36-37 | — |
| N16 | ĐÃ SỬA ĐÚNG | phase-07:33, :41 | — |
| N17 | ĐÃ SỬA ĐÚNG | phase-02:38; phase-06:47 | — |
| N18 | SỬA MỘT PHẦN | plan.md:42, :100; phase-01:25, :33; phase-05:37; phase-06:30, :39; phase-07:34 | Các mục (a)–(h) đã xử lý. Mới: phase-02:18 vẫn ghi "import `Source` từ trust", nhưng `trust.Source` không có `imported` (N27) |
| N19 | ĐÃ SỬA ĐÚNG | phase-06 (6h), phase-07 (4h); plan.md:96 | Dependencies `[3,4,5]` → `[6]` → `[7]` đều đúng |
| F2 | ĐÃ SỬA ĐÚNG | qua N1, N13 | — |
| F3 | THAY THẾ HỢP LỆ | plan.md:40 | Quyết định mới của chủ dự án; rủi ro ghi ở N26 |
| F6 | ĐÃ SỬA ĐÚNG | qua N4 | — |
| F8 | ĐÃ SỬA ĐÚNG | qua N9 | — |
| F10 | ĐÃ SỬA ĐÚNG | qua N6 | — |
| F17 | THAY THẾ HỢP LỆ | phase-05:38 | Gộp vào quy tắc danh tính mới |
| F19 | ĐÃ SỬA ĐÚNG | qua N8 | — |
| F23 | SỬA MỘT PHẦN | qua N12 | Xem N24 |

`CHANGES-after-audit.md` (dòng 38-77) khớp với vị trí thực tế trong các file phase.

## (c) Phát hiện mới

| # | Mức | Vị trí | Bằng chứng | Vấn đề | Hậu quả | Sửa đề xuất (áp dụng nguyên văn) |
|---|---|---|---|---|---|---|
| N20 | HIGH | phase-06:38 (d), :46; plan.md:48, :115 | `resume_decision` chỉ nói "`intent` không có `result` = có thể đã gửi input", rồi chọn `resume_at` hoặc `stop`. Không có quy tắc cho từng loại hành động. Ngoài ra plan.md:52 cấm thử lại click, và phase-06:30 ghi "không bấm lại" | Khởi động lại mà thấy cùng màn `CHOICE`, `decide_dialogue` sẽ chọn lại đáp án `preferred`, tức là click lại một lần click chưa được xác nhận. Tương tự cho hộp `确认` (Confirm) thoát và nút tương tác | Có thể chọn đáp án hai lần hoặc bấm xác nhận hai lần. Đây chính là điều bảng lỗi cấm | Thêm vào phase-06 bước 10: "Bảng `resume_decision` theo loại `intent` cuối không có `result`: (1) xung joystick ⇒ đo lại rồi tiếp tục (nhóm A). (2) `ADVANCE` ⇒ quan sát lại; được ra quyết định mới từ frame mới, không coi là thử lại. (3) `CLICK_OPTION` ⇒ nếu vẫn thấy đúng `CHOICE` đó thì `STOP('unacknowledged_click')`, không click; nếu màn đã qua thì khớp bước theo neo. (4) click `开始邀约同行` (Start inviting companion)/`确认` (Confirm) mời ⇒ theo khóa pending: `WORLD_COMPANION` của đúng nhân vật ⇒ tiếp tục, ngược lại `STOP('possible_prior_invite')`. (5) nút tương tác ⇒ `DIALOGUE` ⇒ tiếp tục; còn ở world ⇒ `STOP('interact_no_effect')`. (6) `确认` (Confirm) thoát ⇒ `EXIT_CONFIRM` còn hiện ⇒ `STOP('unacknowledged_click')`; loading/world thường ⇒ `mark_completed`. Dòng cuối bị cắt dở (JSON hỏng) ⇒ coi là `intent` không có `result`." Thêm test cho từng dòng (1)–(6) |
| N21 | HIGH | phase-06:38; plan.md:48 | Ghi-trước bắt buộc `intent` + fsync trước input, nhưng không nói làm gì khi ghi lỗi (đĩa đầy, quyền, file bị khóa). Bảng lỗi không có mã cho trường hợp này | Nếu vẫn gửi input khi không ghi được `intent` thì nhật ký mất ý nghĩa đúng lúc cần nó nhất | Khởi động lại không biết input nào đã gửi | Thêm: "Ghi `intent` (write + flush + `os.fsync`) thất bại ⇒ không gửi input, `STOP('runlog_unwritable')` (nhóm C). `summarize` chịu được dòng cuối hỏng. Thứ tự nguồn sự thật khi resume: `QuestProgressStore` cho pending/completed; runlog cho `intent` cuối; nếu hai nguồn mâu thuẫn ⇒ `STOP('progress_unreadable')`. Resume đọc file `quest_runs/*.jsonl` mới nhất chưa có dòng `RunResult`." Thêm `runlog_unwritable` vào nhóm C |
| N22 | HIGH | phase-06:34-35; plan.md:47 | Nhiệm vụ 1 xong thì `mark_completed`, nhưng pending của nó chỉ đóng khi thấy `[已办]` (Done). Nếu danh bạ chưa cập nhật (vẫn `[待办]` (To-do)), vì game trễ hoặc vì Trust chưa được tính (N26), thì phase-05:36 trả `STOP('possible_prior_invite')`, tức dừng nhóm C cho **cả lượt**. Ngoài ra, cách ánh xạ hàng → hồ sơ (`card_title` → `(character_id, event_id)`) và yêu cầu `card_title` không trùng đều chưa được ghi. Yêu cầu của chủ dự án "quét danh sách từ trên xuống" có ở bản r2 (phase-05:19 cũ) nhưng đã mất | Vòng nhiều nhiệm vụ dừng ngay sau một nhiệm vụ thành công, hoặc chọn hồ sơ không xác định | Mất tính năng nhiều nhiệm vụ; trái với sở thích chủ dự án đã nêu | Thêm vào phase-06 bước 7: "Duyệt hàng theo thứ tự từ trên xuống (chủ dự án đã chốt). Ánh xạ hàng → hồ sơ bằng `card_title` sau chuẩn hóa; loader từ chối hai hồ sơ trùng `card_title`. Với mỗi hàng `[待办]` (To-do): đã có `completed` cho `(character_id, event_id)` ⇒ bỏ qua, ghi `already_completed`, sang hàng kế; có pending mà chưa có `completed` ⇒ `STOP('possible_prior_invite')`; không có hồ sơ hợp lệ ⇒ `skipped_no_profile`. Kết thúc lượt: hết hàng hợp lệ ⇒ `no_pending_card`; đủ `max_quests_per_run` ⇒ `max_quests_reached`." Thêm hai mã này vào hàng "Kết quả/cảnh báo". Thêm câu "quét danh sách từ trên xuống" vào phase-05 Context |
| N23 | HIGH | phase-02:23, :28-29; plan.md:46 | `scripts/validate_plugin.py:235-240` cấm file phụ thuộc bên thứ ba. `jsonschema` chỉ là phụ thuộc gián tiếp của OD (`uv.lock:282`, không có trong `pyproject.toml`). Kế hoạch dùng từ vựng JSON Schema (`additionalProperties: false`) và cho nhập file "từ ngoài" | Chưa nói (i) chỉ dùng stdlib; (ii) kiểm kích thước trước khi parse; (iii) cách xử lý khóa trùng, `NaN`, độ sâu lồng nhau, ký tự điều khiển, ký tự vô hình hoặc đảo chiều (U+200B, U+202E); (iv) tên file khi nhập (path traversal, symlink, ghi đè hồ sơ đi kèm plugin); (v) `exit_confirm_patterns` là regex hay chuỗi (ReDoS, khớp mọi thứ); (vi) hồ sơ nhập có được bấm ngay không, và bằng nguồn nào | Một file nhập độc hại hoặc lỗi có thể cho phép bấm đáp án tùy ý hay nhận nhầm hộp thoát. Lớp chặn D vẫn đứng sau, nhưng D không biết ngữ cảnh hồ sơ | Bề mặt tấn công khi nhập chưa được đóng | Thêm phase-02 bước 3: "Validator viết tay bằng stdlib (không `jsonschema`). Đọc tối đa 65 536 byte + 1; vượt ⇒ từ chối trước `json.loads`. `json.loads(..., object_pairs_hook=<từ chối khóa trùng>, parse_constant=<từ chối NaN/Infinity>)`; độ sâu ≤ 6; số duy nhất được phép là `schema_version`. Chuỗi: UTF-8, ≤ 200 ký tự, không ký tự điều khiển, không U+200B–U+200F, U+202A–U+202E, U+2066–U+2069. `character_id`/`event_id` khớp `^[a-z0-9_]{1,40}$`. `exit_confirm_patterns` là chuỗi literal có đúng một chỗ `<name>`, so sánh bằng `textnorm`, không regex. Nhập: tên file đích = `<character_id>__<event_id>.json` (không dùng tên nguồn), ghi nguyên tử vào thư mục người dùng, từ chối symlink, không ghi đè hồ sơ đi kèm plugin. Hồ sơ nhập giữ nguồn `imported` cho mọi đáp án (không nâng thành `observed`) và chỉ chạy khi `character_id` có trong `quest_character_ids`; `RunResult` thêm cảnh báo `imported_profile`. Danh sách từ khóa cấm D cố định trong mã, hồ sơ không ghi đè được. Hồ sơ không hợp lệ ⇒ bỏ qua với `profile_invalid`." Thêm test cho từng chốt |
| N24 | HIGH | phase-07:28, :31; phase-08:31 | phase-07:31: dry-run làm `click/joystick` trả `False`. phase-07:28: `touch_drag_hold` trả `False` ⇒ `STOP('input_failed')`. phase-07:31 còn ghi "runner dừng ở quyết định đầu tiên cần input", trong khi phase-08:31 ghi "in quyết định dự kiến mỗi vòng" | Dry-run sẽ ra `input_failed` hoặc `unacknowledged_click` thay vì `dry_run`; và chỉ thấy một quyết định thay vì từng vòng | Phase 8 bước 3 không làm được như mô tả | Thay phase-07 bước 4: "Runner kiểm `dry_run` **trước** khi gọi cổng input: ghi `intent` với `dry_run=true` rồi trả `RunResult('stopped','dry_run')`, không gọi adapter." Thay phase-08 bước 3: "Chủ dự án tự đưa game tới từng màn (danh bạ/thẻ, hộp mời, world đồng hành, thoại, lựa chọn, free-walk, panel thoát). Ở mỗi màn chạy dry-run một lần, so quyết định đầu tiên với màn nhìn bằng mắt." Ghi thêm: bật `quest_dry_run` cùng `quest_perception_probe` ⇒ `config_conflict` |
| N25 | MEDIUM | plan.md:56-61; phase-02:38 | Mã được dùng hoặc cần mà bảng chưa có: `runlog_unwritable` (N21), `no_pending_card`, `max_quests_reached` (N22), `profile_invalid`, `imported_profile` (N23). Tên status của `NavResult` không phải mã trong bảng (N5) | Test AST ở phase-02:38 sẽ đỏ, hoặc các phase sau phải sửa `errors.py` | Trái plan.md:52 | Thêm vào nhóm C: `runlog_unwritable`. Vào hàng Kết quả/cảnh báo: `no_pending_card`, `max_quests_reached`, `profile_invalid`, `imported_profile`. Thêm vào phase-04 bước 2: "`NavResult.status ∈ {focused, pulse_budget_exhausted→timeout_nav, user_stop, unsafe_screen, lost_target, focus_exhausted, level_mismatch, blocked, no_net_progress, heading_unreadable}`; bỏ `interacted_ready` (Navigator không click)." Đổi "vẫn không đi → `blocked`" và "Né khi `blocked`" ở phase-04:38-39 thành `pulse_blocked`. Đổi "`lost_target`/`blocked`" ở phase-04:40 thành `focus_exhausted` |
| N26 | MEDIUM | plan.md:40, :105; phase-06:32 | Quyết định mới: thoát khi đã `自由同行` (Free companion) và hội thoại đã xong. Bằng chứng "`自由同行` chỉ hiện sau khi xong" mới có 2/2 trong cùng một ngày. "Hội thoại đã kết thúc" chưa được định nghĩa thành điều kiện kiểm được | Rủi ro còn lại: thoát trong khi Trust chưa được ghi nhận, nhưng runner vẫn ghi `completed` (chỉ kèm cảnh báo). Khi resume không có checkpoint thì không biết hội thoại đã xong hay chưa | Có thể đánh dấu xong nhầm; vòng lặp N22 sẽ bỏ qua vĩnh viễn | Thêm vào phase-06 bước 4: "'Hội thoại đã kết thúc' = checkpoint có `main_done=true` (mọi bước bắt buộc của MAIN đã có `result`) **và** `QuestScreen == WORLD_FREE` ổn định 2 frame. Thiếu checkpoint ⇒ `companion_unknown` (đã có ở phase-05:38). Khi `trust_not_observed`: `RunResult.status='completed'` kèm cảnh báo; không ghi `completed` vào store cho tới khi thấy `[已办]` (Done) ở lần đọc danh bạ kế tiếp." Thêm vào phase-08 bước 7: "chỉ số: số lần `trust_not_observed` và số thẻ vẫn còn `[待办]` (To-do) sau khi thoát" |
| N27 | MEDIUM | phase-02:18, :29 | `trust/profiles.py:25-31`: `Source` = `guide/observed/unknown/od_agent`, không có `imported`; kế hoạch lại cấm sửa `trust/*` | Không thể dùng `trust.Source` cho nguồn `imported` | Agent phải tự chọn cách: sửa file Ben hoặc tạo enum mới | Thay phase-02:18: "Định nghĩa `QuestSource(str, Enum)` = `observed|guide|imported|unknown` trong `quest/profiles.py`; không import `Source` của trust." |
| N28 | MEDIUM | phase-07:29 | `deny_click(frame) -> reason \| None` cần phát hiện "tên lệch", nhưng chữ ký hàm không có hồ sơ hay đích kỳ vọng | Không kiểm được `confirm_name_mismatch`/`exit_name_mismatch` ở lớp chặn | Lớp D không đủ như kế hoạch nói | Thay: "`deny_click(frame, expect: ClickExpectation(screen, target_text, full_names)) -> reason \| None`; từ khóa tiêu hao chỉ xét trong vùng hộp xác nhận/thẻ, không xét chữ thoại, để tránh chặn nhầm (hiện chưa có bằng chứng chặn nhầm)." |
| N29 | MEDIUM | phase-02 (4h); phase-06 (6h) | Phase 2 nay gồm JSON schema, loader, nhập/xuất, progress store, observer + template, classify, errors, dialogue và 4 file test. Phase 6 gồm runner, dialogue runner, runlog, vòng nhiều nhiệm vụ và test ngắt "ở mọi bước". Effort không đổi so với trước khi thêm việc | Ước lượng thấp (suy luận từ khối lượng, không đo) | Hết thời gian giữa phase; dễ cắt test | Hoặc nâng Phase 2 lên 6h và Phase 6 lên 8h (tổng 55h), hoặc giữ 51h và chuyển phần "nhập/xuất hồ sơ" sang một phase con 2b không chặn v1. Cần chủ dự án chọn |
| N30 | LOW | phase-06:38; plan.md:48 | Mỗi lượt sinh một `quest_runs/<run_id>.jsonl` mới, kèm ảnh (theo F20, mỗi xung có crop minimap trước/sau) | Thư mục lớn dần không giới hạn | Tốn đĩa | "Giữ tối đa 30 lượt gần nhất; file cũ hơn xóa khi bắt đầu lượt mới (chỉ trong `quest_runs/`)." |
| N31 | LOW | phase-07:32-33 | Node `同行-运行` (Companion-run) chưa có cạnh kết thúc | Agent phải đoán node kế tiếp | — | "Từ `同行-运行` (Companion-run) đi tới `结束` (End) với mọi status; không quay lại luồng Ben." |
| N32 | LOW | phase-06:35; `AGENTS.local.md` (repo OD) | Cuộn bằng chuột trong UI cảm ứng trên macOS chưa được kiểm chứng; `scan_list` cần một hàm `scroll` | Danh sách dài hơn một màn có thể không đọc hết | Bỏ sót thẻ | "Phase 5: nếu chưa có cách cuộn đã kiểm chứng, chỉ đọc các hàng đang thấy; ghi `list_truncated` vào `RunResult`." |

## (c2) Đánh giá các phần mới

- **Bảng lỗi A/A′/B/C/D**: không còn chồng lấn về nhóm. Câu "A không áp dụng cho click" giải quyết được rủi ro click lặp trong vòng chạy bình thường, nhưng chưa phủ trường hợp resume (N20). Đường gửi input ở C/D: tôi không thấy đường nào trong luồng chạy thường. Còn hai chỗ hở: (1) resume `CLICK_OPTION` (N20); (2) lớp D không có ngữ cảnh để kiểm tên (N28).
- **Q1 mới (bỏ `剩余邀约` (Remaining invitations))**: nhất quán ở plan.md:38, phase-05:19 và phase-08:17, :33. Không còn đọc hay chặn ở đâu. Lớp chặn D vẫn bắt chữ `次数` (count) hoặc chữ về lượt bị trừ nếu chúng hiện trong hộp xác nhận. Không có rủi ro mới.
- **Knock Knock mở mọi nơi**: nhất quán (plan.md:45, phase-05:13, :18, phase-07:18, phase-08:18). Nguồn là lời chủ dự án và quan sát ngày 12-03. Đã có `unexpected_screen` để dừng an toàn nếu sai.
- **Phase 7**: `quest_runner_enabled` mặc định tắt; `config_conflict` được kiểm trước `_clock_mode()`; allow-list `同行-` (Companion-) chỉ sửa một dòng; test cổng cờ so với luồng cũ. Còn thiếu N24, N28, N31.
- **Khả thi**: sau khi áp dụng mục (d), một agent không còn phải đoán ở các chỗ sau: kiểu dữ liệu, mã lỗi, thứ tự resume, ánh xạ hàng → hồ sơ, validator. Phase 4 (13h) vẫn liền mạch, không cần tách.

## (d) Thay đổi tối thiểu bắt buộc trước `ak-cook` (Phase 2 trở đi)

1. N20: bảng `resume_decision` theo loại `intent` + test (1)–(6).
2. N21: `runlog_unwritable` fail-closed; thứ tự nguồn sự thật khi resume; cách chọn file runlog.
3. N22: quy tắc duyệt hàng từ trên xuống, ánh xạ `card_title`, nhánh `already_completed`, và các mã kết thúc lượt.
4. N23: validator stdlib + các chốt nhập file + giữ nguồn `imported` + danh sách từ khóa D cố định trong mã.
5. N24: dry-run kiểm trước cổng; sửa phase-08 bước 3.
6. N25 + N5 còn lại: bổ sung mã vào bảng; chuẩn hóa status của `NavResult`; `pulse_blocked`/`focus_exhausted` ở phase-04.
7. N26: định nghĩa "hội thoại đã kết thúc" (`main_done`) và chính sách `completed` khi `trust_not_observed`.
8. N27, N28: `QuestSource`; chữ ký `deny_click` có đích kỳ vọng.

Làm khi triển khai (không chặn): N13 còn lại, N29 (chờ chủ dự án chọn), N30–N32.

## (e) Câu hỏi cho chủ dự án

1. Khi thoát mà **không thấy toast Trust**: ghi `completed` ngay (chỉ cảnh báo), hay chỉ ghi khi lần đọc danh bạ sau thấy `[已办]` (Done)? Tôi đề xuất cách sau (N26).
2. Hồ sơ nhập từ người khác: cho chạy khi đã có trong `quest_character_ids`, hay bắt buộc thêm một cờ riêng như `quest_allow_imported`?
3. Effort: nâng lên 55h, hay chuyển nhập/xuất hồ sơ sang một phase con không chặn v1 (N29)?
4. `event_id` theo tiêu đề thẻ, không kèm ngày (r2(e)1 vẫn đang "mặc định chờ xác nhận"): nếu cùng thẻ xuất hiện lại vào ngày khác thì bản ghi `completed` sẽ khiến plugin bỏ qua thẻ đó vĩnh viễn. Có chấp nhận không?
5. Danh sách Knock Knock có thể dài hơn một màn không? Trên macOS chưa kiểm chứng cuộn (N32).

## Status

`DONE_WITH_CONCERNS`

Concerns: review chỉ dựa trên kế hoạch, mã và dữ liệu đã thu; không chạy live. N26 và N22 dựa trên giả định chưa được đo: game có thể cập nhật `[已办]` (Done) trễ, hoặc chưa tính Trust khi đã ở chế độ `自由同行` (Free companion). N29 là suy luận từ khối lượng việc, không phải số đo.
