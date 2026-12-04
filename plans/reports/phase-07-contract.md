# Phase 7 contract: Runlog và resume (Companion Quest Runner)

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 7. Không chạm game, không đổi luồng Ben, không sửa `app.py`/`config.py`/`setting_flyout.py`, không sửa `runner.py`/`invite.py`/`dialogue_runner.py`/`guard.py`/`progress.py`/`errors.py`, không sửa kế hoạch.

## API công khai (`knock_knock_mac/quest/runlog.py`)

Giữ nguyên `RunResult`, `RunSummary` (Phase 2). Import `runner` là import lười trong hàm (runner import runlog nên không được import đầu file).

### Định dạng file
`quest_runs/<run_id>.jsonl`, mỗi dòng `{"flow":"quest","seq":n,"ts":..,"run_id":..,"kind":..,...}`, `ensure_ascii=False`, mỗi dòng flush + `os.fsync`. Các `kind`:
- `run_start` {dry_run, perception_probe, resume_from}
- `intent` {intent_id, input:'click'|'joystick', intent_kind, screen, x, y, text, label, options, character_id, event_id, params (joystick)}: ghi và fsync TRƯỚC khi gửi input.
- `result` {intent_id, ok, ack} với `ack` ∈ `screen_changed` | `next_input` | `run_end` | `port_failed` | `port` (joystick).
- `state`, `checkpoint`, `quest_outcome` (từ event runner `state`/`checkpoint`/`stop`+`result`).
- `resume_decision` {source, action, reason, intent_kind, character_id, event_id, note, tail_corrupt}.
- `run_result` {results[], dry_run, perception_probe, image?}: dấu hiệu "đã có RunResult" (file kết thúc).

### Writer / đường dẫn
- `RunlogUnwritable(OSError)`.
- `RunLogWriter(path, run_id, *, fsync_fn=os.fsync, clock=time.time)`: `open()`, `write(kind, **fields) -> int` (mọi OSError/ValueError ⇒ chốt `failed=True` rồi raise; sau đó mọi write raise ngay), `close()`, thuộc tính `failed`, `path`.
- `quest_runs_dir(base) -> Path`, `quest_run_path(base, run_id) -> Path` (run_id phải khớp `^[A-Za-z0-9_-]{1,64}$`, nếu không `ValueError`).
- `prune_runs(directory, keep=30, protect=None)`: N30, xóa `*.jsonl` cũ nhất và `<stem>*.png` cùng tên, không xóa `protect`, best-effort.

### Đọc
- `RunRead(events, tail_corrupt, skipped)`; `read_run(path) -> RunRead`: chỉ giữ dòng `flow=='quest'`, dòng giữa hỏng bị bỏ và đếm, dòng cuối hỏng ⇒ `tail_corrupt=True`; không bao giờ raise vì nội dung.
- `summarize(path) -> RunSummary` (chỉ đọc; ưu tiên `run_result`, nếu chưa có thì dựng từ `quest_outcome`; cờ dry_run/probe lấy từ `run_start`, fallback `run_result`; status lạ bị bỏ).
- `find_resume_source(base, exclude=None) -> Path | None`: chỉ đọc `quest_runs/` (không đọc `legacy_runs/`), bỏ file không có dòng `flow=quest`, lấy file MỚI NHẤT theo `(mtime_ns, name)`; nếu nó đã có `run_result` ⇒ `None`.
- `mask_uid(frame)`, `save_masked_frame(frame, path) -> bool`: che vùng (1380,1010)–(1920,1080).

### Ghi-trước và ack
- `IntentKind(str, Enum)`: `PULSE, ADVANCE, CLICK_OPTION, INVITE, INVITE_CONFIRM, INTERACT, EXIT_STEP, EXIT_CONFIRM, OTHER`; `classify_intent(screen, label) -> IntentKind` (label runner `interact`/`exit_hud`/`exit_button`/`exit_confirm` thắng; còn lại theo màn lúc bấm).
- `QuestRunLog(base_dir, run_id, *, keep_runs=30, fsync_fn, clock)`: `start(dry_run, perception_probe, resume_from)`, `wrap_ports(ports) -> QuestPorts`, `on_event(kind, data)`, `finish(summary) -> RunSummary`, `close()`, `failed`, `last_frame`, `path`.
  - `wrap_ports` bọc `click`/`joystick` (một điểm duy nhất, bao cả click trong `invite`), `screenshot`, `ocr`. Click: ghi `intent` (phân loại từ ảnh+OCR cuối) rồi mới gọi inner; ghi intent lỗi ⇒ chốt `failed`, trả `False`, KHÔNG gọi inner. `result` ghi khi screenshot kế tiếp có chữ ký thô khác (`screen_changed`), hoặc trước input kế (`next_input`), hoặc lúc kết thúc (`run_end`); port trả False ⇒ `port_failed`.
  - `on_event('intent')` chỉ lưu nhãn gợi ý (click bị gate chặn không phải input nên không ghi dòng).
  - `finish`: nếu `failed` thì đổi status kết quả CUỐI thành `RUNLOG_UNWRITABLE` (hoặc thêm kết quả nếu rỗng); nếu kết quả cuối thuộc nhóm C/D và có `last_frame` thì lưu `quest_runs/<run_id>-stop.png` đã che UID; ghi `run_result`.

### Resume
- `ResumeAction(CONTINUE|STOP)`, `ResumeVerdict(action, reason, intent_kind, character_id='', event_id='', note='')`.
- `plan_resume(run: RunRead, profiles, store, observe: Callable[[], QuestObservation]) -> ResumeVerdict`; chỉ gọi `observe()` (chỉ đọc) khi có intent chưa `result` thuộc loại cần màn.
  - Nhất quán: `store.load_error`/`ProgressUnreadable` ⇒ `progress_unreadable`; checkpoint cuối trong log mâu thuẫn store (không có khóa, đã `CLOSED_*`, log `main_done` mà store không, log `completed` ⊄ bước trong stage của store) ⇒ `progress_unreadable`.
  - Bảng: (1) `PULSE` ⇒ tiếp tục đo lại; (2) `ADVANCE` ⇒ tiếp tục quan sát lại; (3) `CLICK_OPTION`: còn đúng `CHOICE` (cùng tập đáp án) ⇒ `unacknowledged_click`, màn đã qua ⇒ khớp theo neo (đúng 1 bước ⇒ ghi checkpoint thêm `step_id`, `unknown_choice` nếu 0/>1); (4) `INVITE`/`INVITE_CONFIRM`: đúng `WORLD_COMPANION` và `tracker_owner` ra một hồ sơ ⇒ `mark_in_progress` (nếu `INVITE_UNCONFIRMED`) rồi tiếp tục, còn lại `possible_prior_invite`; (5) `INTERACT`: DIALOGUE/CHOICE/INTERTITLE ⇒ tiếp tục, world ⇒ `interact_no_effect`, khác ⇒ `unexpected_screen`; (6) `EXIT_CONFIRM`: còn `EXIT_CONFIRM` ⇒ `unacknowledged_click`, `LOADING`/`WORLD_PLAIN` ⇒ tiếp tục (runner `_entry` áp quy tắc sau EXIT), khác ⇒ `unexpected_screen`; `EXIT_STEP`: cùng màn như lúc bấm ⇒ `unacknowledged_click`, khác ⇒ tiếp tục. `OTHER` ⇒ tiếp tục.
  - Dòng cuối hỏng: intent được fsync trước khi gửi input nên intent đứt dở nghĩa là input chưa gửi (không có intent chưa result ⇒ tiếp tục, note `tail_corrupt`); result đứt dở thì intent cuối tự nhiên "chưa result".
- `run_logged(ports, profiles, store, *, base_dir, run_id, config=None, in_knock_knock=None, navigate=None, keep_runs=30, fsync_fn=os.fsync, clock=time.time) -> RunSummary`: điểm vào để Phase 8 gọi. Mở log trước (lỗi ⇒ `RunSummary` `runlog_unwritable`, không chạm port); bọc port; nếu không dry-run/probe thì tìm nguồn resume, `plan_resume`, ghi `resume_decision`; `STOP` ⇒ không chạy runner; `CONTINUE` ⇒ `QuestRunner.run()`. Exception (kể cả `BaseException` giả lập crash) ⇒ chỉ `log.close()` rồi raise tiếp, không ghi thêm.

## Mã lý do

- Phase 7 phát: `runlog_unwritable` (đã xóa khỏi `PENDING_EMITTERS`; dict hiện RỖNG). Test mới `test_phase_seven_emitters_present`.
- Reserved còn lại: `closed_expired`, `imported_profile`.
- Mã resume dùng lại các mã đã có emitter: `unacknowledged_click`, `possible_prior_invite`, `interact_no_effect`, `unexpected_screen`, `unknown_choice`, `companion_unknown`, `progress_unreadable`.

## Quyết định / độ lệch so với kế hoạch

1. `runner.py` KHÔNG sửa. Quyết định resume đứng TRƯỚC runner (trong `run_logged`); với (3) và (4) bước quyết định tự ghi store (checkpoint theo neo / `mark_in_progress`) rồi để `_entry` của runner xử lý CONTINUE. Hai heuristic Phase 6 (RESUMED + `INVITE_UNCONFIRMED` ⇒ `possible_prior_invite`; WORLD_PLAIN + EXIT ⇒ finalize) vẫn là lưới an toàn phía sau, chưa bị thay thế.
2. "File mới nhất chưa có RunResult": dấu kết thúc là event `run_result` (một dòng gồm mọi `RunResult` của lượt). Kết quả từng nhiệm vụ giữa chừng ghi là `quest_outcome`, không phải `run_result`.
3. Nghĩa của `result` ("sau ack"): ack là tín hiệu thô, không phải ack ngữ nghĩa. Với world có hoạt ảnh, `screen_changed` gần như luôn đúng ngay ở screenshot kế, nên cửa sổ "intent chưa result" thực tế là từ lúc gửi click tới screenshot kế tiếp. Click đã trả về nhưng crash trước screenshot kế vẫn được bảo vệ; crash sau đó thì resume dựa vào quan sát màn của runner. Đây là rủi ro còn lại, ghi ở báo cáo xác minh.
4. Resume chỉ thấy lock/log của lượt chạy dở gần nhất; không dùng `run_seq`.
5. Intent không có nhãn của invite (`start_invite`, `confirm_invite`, `open_contacts`...) được phân loại theo màn lúc bấm (CARD ⇒ INVITE, INVITE_CONFIRM ⇒ INVITE_CONFIRM, WORLD_PLAIN/CONTACT_LIST ⇒ OTHER).
6. Ảnh dừng: chỉ lưu một ảnh `<run_id>-stop.png` lúc `finish` khi kết quả cuối thuộc nhóm C/D (không lưu ảnh cho từng event `stop`). "Novelty" của mục 3 được hiểu là ảnh che UID; chưa làm lưu ảnh màn lạ riêng.
7. Ca crash k=18 chế độ 'after' của test crash-matrix: click mở knock-knock ở `after_world` không có transition trong harness (artefact fixture); assertion không-lặp-click chỉ xét click trúng transition thật. Không phải lỗi runner/invite.
8. Lượt Lucia replay sạch kết thúc với kết quả thứ hai `('', unacknowledged_click)`: hành vi sẵn có của runner (vòng mời thứ hai trong `after_world` không có dây), không phải Phase 7.

## Test

- `tests/test_quest_runlog.py` (40 test, 758 dòng): writer/fsync/failed, read/summarize, find_resume_source (kể cả `legacy_runs/` và dòng flow=legacy), prune/mask, ghi-trước trên `lucia_full_game()`, ảnh dừng, fsync chết giữa chừng/từ đầu (0 click / 0 screenshot), bảng resume (1)–(6) × (đuôi hỏng | không result), ca âm (progress hỏng, mâu thuẫn runlog↔store), crash matrix 19 click × {before, after}.
- `tests/test_quest_errors.py`: `PENDING_EMITTERS` rỗng + `test_phase_seven_emitters_present`.
- `tests/quest_harness.py`: `runlog_module` thêm vào patch `build_observation`.

## TODO cho phase sau

- Phase 8: gọi `run_logged` làm điểm vào duy nhất của luồng quest (adapter port; `base_dir` = thư mục trust/dữ liệu cạnh `quest_progress.json`); ánh xạ `RunSummary`; dry-run/probe đầy đủ (hiện `run_logged` chỉ ghi `run_start`/`run_result`, runner trả ngay, không đọc màn); node `同行-确认` có thể dùng `confirm_contacts`.
- Phase 9 (live): kiểm độ nhạy của ack `screen_changed` trên khung thật; xem log thật để chỉnh `classify_intent`.
- Phase 11: writer legacy riêng `legacy_runs/` (không dùng `RunLogWriter` vì fsync/stop khác); resume quest không đọc nó (đã có test).
- Có thể cân nhắc: bọc thêm resume cho trường hợp intent đã có `result` nhưng crash trong loading sau `confirm_invite` (hiện đi qua `possible_prior_invite` của runner, an toàn).

## Ngân sách context

Ước tính ≈ 140–170k token ở điều phối viên (đọc runner/invite ~45k, phần lớn code/test do sidekick); vượt cận trên 100k nhưng dưới 300k; không cần handoff.
