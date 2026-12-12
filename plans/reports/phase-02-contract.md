# Phase 2 contract: Companion Quest Runner

Ngày: 2026-12-04 ICT. Phạm vi: chỉ Phase 2. Chưa có điều hướng, chưa tích hợp app, chưa chạm game.

## API công khai

### `knock_knock_mac/quest/profiles.py`

- `QuestSource(str, Enum)`: `OBSERVED`, `GUIDE`, `IMPORTED`, `UNKNOWN`.
- `QuestStepKind(str, Enum)`: `CHOICE`, `SINGLE`, `ADVANCE`.
- `@dataclass(frozen=True) QuestContactName`: `text: str`, `source: QuestSource`, `origin: str`.
- `@dataclass(frozen=True) QuestAnswer`: `text: str`, `preferred: bool`, `source: QuestSource`, `origin: str`.
- `@dataclass(frozen=True) QuestStep`: `step_id: str`, `kind: QuestStepKind`, `prompt_anchors: tuple[str, ...]`, `answers: tuple[QuestAnswer, ...]`, `notes: str = ''`.
- `@dataclass(frozen=True) QuestProfile`:
  - `character_id: str`, `event_id: str`
  - `contact_names: tuple[QuestContactName, ...]`, `full_names: tuple[QuestContactName, ...]`
  - `card_title: str`, `meet_tracker_anchors: tuple[str, ...]`, `arrival_intertitles: tuple[str, ...]`
  - `steps: tuple[QuestStep, ...]`, `exit_confirm_patterns: tuple[str, ...]`, `notes: str = ''`
  - properties `contact_name_texts`, `full_name_texts`.

### `knock_knock_mac/quest/profile_schema.py`

- `validate_profile_data(data: Any) -> None`; không hợp lệ thì raise `ProfileValidationError`.
- Hằng giới hạn: `MAX_PROFILE_BYTES=65536`, `MAX_PROFILE_READ_BYTES=65537`, `MAX_DEPTH=6`, `MAX_STEPS=100`, `MAX_STRING_CHARS=200`, `MAX_LIST_ITEMS=100`, `SCHEMA_VERSION=1`.

Validator viết tay bằng stdlib, không dùng `jsonschema`. Kiểm tra: khóa bắt buộc/khóa lạ, kiểu, độ sâu, độ dài chuỗi và mảng, `schema_version` là số nguyên 1 và là số duy nhất dạng JSON number, ID theo `^[a-z0-9_]{1,40}$`, không ký tự Unicode loại C, không URL/path/đoạn giống code/đoạn giống tọa độ, bước `choice`/`single` có neo và answer không rỗng, bước `advance` không có answer, `exit_confirm_patterns` có đúng một placeholder `<name>`.

### `knock_knock_mac/quest/profile_loader.py`

- `ProfileInvalid(ValueError)`: có `path`, `errors`, và `reason = ReasonCode.PROFILE_INVALID`.
- `parse_profile_bytes(raw: bytes, path: str = '<bytes>') -> dict[str, Any]`.
- `profile_from_data(data: dict[str, Any]) -> QuestProfile`.
- `load_profile(path: Path) -> QuestProfile`.
- `load_profiles(paths: list[Path] | tuple[Path, ...]) -> dict[str, QuestProfile]`.
- `load_profile_directory(directory: Path) -> dict[str, QuestProfile]`.
- `load_bundled_profiles() -> dict[str, QuestProfile]`.

Loader đọc tối đa 65537 byte và từ chối trước parse khi đạt mức đó; từ chối khóa trùng, `NaN`, `Infinity`, lỗi UTF-8/JSON/schema. Khi nạp nhiều hồ sơ, `event_id` trùng hoặc `card_title` trùng sau chuẩn hóa đều làm cả batch thất bại.

### Hồ sơ JSON đi kèm

- `knock_knock_mac/quest/profiles/lucia.json`: `character_id='lucia'`, `event_id='lucia_special_recipe'`.
  - contact `卢西娅` (Lucia), full name `卢西娅·艾洛温` (Lucia Alowen), card `特供食谱` (Special-supply recipe), tracker `和卢西娅在澄辉坪雕塑处见面` (Meet Lucia at the Chenghui Ping sculpture), intertitle `和卢西娅在澄辉坪随便观门口见面了` (Met Lucia at the Suibianguan entrance in Chenghui Ping).
  - answers: `我们大城市是这样的` (Our big city is like this), `是什么?` (What is it?), `还有「夜魔使者」专属饮品食谱！` (Still the Night Demon Envoy exclusive drink recipe!), `咖啡的奇特口味会非常新颖` (The coffee's unusual taste would be very novel).
- `knock_knock_mac/quest/profiles/nangong_yu.json`: `character_id='nangong_yu'`, `event_id='nangong_tycoon'`.
  - contact/full name `南宫羽` (Nangong Yu), card `大富翁南宫羽` (Tycoon Nangong Yu), tracker `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square).
  - opening answers `今天有什么计划？` (What's the plan today?) and `那就出发吧` (Then let's set off) both have `source='observed'` and exact `origin='text-only, no fixture'`.
  - later answers: `合伙人?` (Partner?), `南宫想用这个换取协助?` (Does Nangong want to use this to obtain help?), `南宫经常做这种事？` (Does Nangong often do this kind of thing?).

### `knock_knock_mac/quest/ports.py`

`@dataclass QuestPorts`, mọi field mặc định `None` nghĩa là năng lực vắng mặt/fail-closed:

- `screenshot: Callable[[], Any] | None` trả frame BGR 1920×1080.
- `ocr: Callable[..., Any] | None`, gọi dạng `ocr(frame, rect=None)`; `rect=(x1,y1,x2,y2)`.
- `click: Callable[[int, int, float], bool] | None`.
- `joystick: Callable[[float, float, float, float], bool] | None`.
- `sleep: Callable[[float], None] | None`, `is_stopped: Callable[[], bool] | None`, `now: Callable[[], float] | None`.

### `knock_knock_mac/quest/observer.py`

- `@dataclass(frozen=True) QuestObservation`: `items`, `option_icon_rows`, `continue_arrow`, `tracker_text`, `toast_text`, `hud_accompany`.
- `build_observation(frame, ocr) -> QuestObservation`.

OCR chấp nhận fixture dict `ocr_texts`, list `OcrItem`, hoặc object giống OD (`data` + `center`). Với fixture dict, `x/y/width/height` được hiểu là khung và chuyển thành tâm. Mọi item có tâm trong vùng che `(1380,1010)-(1920,1080)` bị loại. Template dùng sẵn trong `trust/assets`: `option-icon.png`, ba `dialogue-arrow*.png`, `narration-arrow.png`.

### `knock_knock_mac/quest/screens.py`

- `QuestScreen(str, Enum)`: `CONTACT_LIST`, `CARD`, `INVITE_CONFIRM`, `LOADING`, `WORLD_PLAIN`, `WORLD_COMPANION`, `WORLD_FREE`, `DIALOGUE`, `CHOICE`, `INTERTITLE`, `EXIT_PANEL`, `EXIT_CONFIRM`, `UNKNOWN`.
- `@dataclass(frozen=True) ScreenOverlays`: `trust_toast_kind: str | None`; method `trust_toast(kind: str | None = None) -> bool`.
- `choice_rows_valid(observation) -> bool`.
- `choice_options(observation) -> tuple[OcrItem, ...]`.
- `classify(observation) -> tuple[QuestScreen, ScreenOverlays]`.

`CARD` yêu cầu header danh bạ và hai neo card ở pane phải; `CONTACT_LIST` và `CARD` không bị xem là mâu thuẫn. Toast không phải `QuestScreen`. `CHOICE` chỉ hợp lệ khi mỗi icon row nằm trong band y≈555/650 ±25 và có đúng một OCR item có tâm x trong 1420..1840, y trong ±21 quanh row.

### `knock_knock_mac/quest/dialogue.py`

- `QuestAction(str, Enum)`: `CLICK_OPTION`, `ADVANCE`, `WAIT`, `STOP`, `COMPLETE`.
- `@dataclass(frozen=True) Decision`: `action`, `reason`, `text: str | None`, `step_id: str | None`.
- `@dataclass(frozen=True) DialogueProgress`: `completed_steps: frozenset[str]`, `main_done: bool`, `trust_seen: bool`.
- `decide_dialogue(profile: QuestProfile, observation: QuestObservation, progress: DialogueProgress | None) -> Decision`.

Hàm thuần, không IO. `CLICK_OPTION` chỉ xảy ra khi bước khớp neo/answer, có đúng một answer `preferred` nhìn thấy, và answer đó `source=OBSERVED`. `GUIDE`, `IMPORTED`, `UNKNOWN` đều dừng `unverified_step` trong v1. Trust toast không là điều kiện thoát.

### `knock_knock_mac/quest/errors.py`

- `ReasonCode(str, Enum)`: đủ 56 mã trong bảng plan.
- `ReasonGroup(str, Enum)`: `RETRY_ONCE` (A), `INTERNAL_ESCALATION` (A'), `WAIT_THEN_MEASURE` (B), `STOP_FOR_HUMAN` (C), `CLICK_FORBIDDEN` (D), `OUTCOME`.
- `REASON_GROUPS: dict[ReasonCode, ReasonGroup]` phủ đúng toàn bộ enum.
- `RESERVED_REASONS`: chỉ `closed_expired` và `imported_profile`.

### `knock_knock_mac/quest/guard.py`

- `CONSUME_KEYWORDS`: cố định trong code, gồm `次数` (count), `¥` (yen/yuan sign), `购买` (purchase), `充值` (top up), `支付` (pay), `付款` (make payment), `礼包` (gift pack), `月卡` (monthly card), `商城` (shop).
- `@dataclass(frozen=True) ClickExpectation`: `screen: QuestScreen`, `target_text: str | None`, `full_names: tuple[str, ...]`.
- `deny_click(observation, expect) -> ReasonCode | None`.
- `gated_click(ports, expect, x, y, wait=0.0) -> ReasonCode | None`.

`gated_click` luôn chụp và OCR lại trước click. Không đủ port hoặc `ports.click` trả `False` thì `input_failed`. Khi `deny_click` có mã thì không gọi `ports.click`.

### `knock_knock_mac/quest/runlog.py`

- `@dataclass(frozen=True) RunResult`: `run_id`, `character_id`, `event_id`, `status: ReasonCode`, `warnings: tuple[ReasonCode, ...] = ()`, `legacy_run_id: str | None = None`.
- `@dataclass(frozen=True) RunSummary`: `run_id`, `results: tuple[RunResult, ...]`, `dry_run=False`, `perception_probe=False`.

### `knock_knock_mac/quest/progress.py`

- Exceptions `ProgressUnreadable`, `LockConflict`.
- `LockState(str, Enum)`: `INVITE_UNCONFIRMED`, `IN_PROGRESS`, `COMPLETED`, `PENDING_VERIFY`, `CLOSED_DONE`, `CLOSED_EXPIRED`.
- `@dataclass(frozen=True) QuestLockRecord` và `to_dict`.
- `QuestProgressStore(path)`:
  - `load_error`, `run_seq`
  - `begin_real_run(run_id: str) -> int`
  - `state(character_id, event_id) -> LockState | None`
  - `get(character_id, event_id) -> QuestLockRecord | None`
  - `mark_pending(character_id, event_id, card_title)`
  - `mark_in_progress(character_id, event_id)`
  - `mark_completed(character_id, event_id)`
  - `mark_pending_verify(character_id, event_id)`
  - `close_done(card_title)`
  - `close_expired(character_id, event_id)` reserved trong v1
  - `checkpoint(character_id, event_id, stage, main_done: bool, trust_seen: bool)`
- `quest_progress_path(trust_base_dir: Path) -> Path`.

`begin_real_run` là cách công khai duy nhất để tăng `run_seq`: tăng đúng 1, ghi nguyên tử bằng temp file + `os.replace` qua cùng writer với các mutation khác, trả giá trị mới. Nếu file corrupt/`load_error` thì raise `ProgressUnreadable`, không ghi và không tăng. Phase 6 runner gọi đúng một lần sau lần đọc contact-list đầu của một real run; không gọi khi `quest_dry_run` hoặc `quest_perception_probe`; `invite.py` và `confirm_contacts` không gọi.

Quy tắc seq đã chốt cho phase sau: `run_seq - set_seq <= 1` là `awaiting_done`; từ `>= 2` là `possible_prior_invite`. Phase 2 chưa có caller phát hai mã này nên chưa thêm helper phát mã; test chỉ khóa ngưỡng bằng dữ liệu `set_seq`/`run_seq`.

## Reason codes đã có emitter ở Phase 2

- `profile_invalid`: `profile_loader.py` (`ProfileInvalid.reason`).
- `unknown_choice`, `unknown_single_option`, `unverified_step`: `dialogue.py`.
- `consume_text`, `confirm_name_mismatch`, `exit_name_mismatch`, `forbidden_screen`, `input_failed`: `guard.py`.

Mọi mã còn lại không có emitter đều nằm trong `tests/test_quest_errors.py::PENDING_EMITTERS` với phase dự kiến 4/5/6/7; ngoại lệ reserved là `closed_expired` và `imported_profile`. Test AST hai chiều bắt buộc tập emitted/pending/reserved phủ đúng toàn bộ enum.

## Quyết định/giả định đã chọn

1. `prompt_anchors` của các choice hiện dùng chính answer text đã quan sát làm neo vì Phase 2 không cung cấp OCR fixture cho câu hỏi của từng step. Điều này vẫn fail-closed: không thấy text thì không khớp step.
2. `source=GUIDE` hoặc `IMPORTED` chưa đủ điều kiện click trong v1; chỉ `OBSERVED` được click. Các nguồn khác dừng `unverified_step`.
3. `ADVANCE` trong profile JSON không được chứa answer; `choice`/`single` bắt buộc answer không rỗng.
4. `WORLD_PLAIN` cần ít nhất một bằng chứng OCR/tracker; frame hoàn toàn không có evidence là `UNKNOWN`.
5. Mâu thuẫn thật hiện hiểu là contact/card chồng dialogue/choice/intertitle/exit-panel, exit-panel chồng dialogue, loading chồng UI đã nhận, hoặc có icon row nhưng row OCR không hợp lệ. Modal confirm/loading được ưu tiên hơn nền nếu không có xung đột trực tiếp.
6. `begin_real_run` là cách duy nhất tăng `run_seq`, thay cho diễn giải “sau khi đọc danh bạ” tự tăng trong store. Store không biết dry-run/probe; caller Phase 6 chịu trách nhiệm gọi đúng một lần.
7. Guard nhận diện store/payment/mini-game/combat ở Phase 2 chỉ bằng marker OCR tối thiểu và `UNKNOWN`; chưa có classifier hình ảnh chuyên biệt. Đây là việc Phase 3/5/6 phải siết tiếp.
8. `QuestObservation.items` từ fixture JSON được chuyển sang center coordinate vì fixture dùng box `x/y/width/height`; caller truyền `OcrItem` thì giữ nguyên center.
9. `RunResult`/`RunSummary` chỉ là type tối thiểu theo phase; chưa có writer JSONL.
10. Full name Nangong Yu hiện bằng short name `南宫羽` (Nangong Yu), vì evidence text-only không cho thấy dạng dài khác.

## TODO cho Phase 3–7

- Phase 3: vision primitives thật cho HUD/minimap/intertitle/toast/store/payment/combat; siết template matching và false positive.
- Phase 4: implement navigator và xóa các mã phase 4 khỏi `PENDING_EMITTERS`.
- Phase 5: contact-card invitation, scan/truncate logic, phát các mã contact/card/list/awaiting rồi xóa khỏi `PENDING_EMITTERS`.
- Phase 6: runner core, dialogue checkpointing thật, runlog writer, gọi `begin_real_run` đúng một lần cho real run, implement `awaiting_done`/`possible_prior_invite` theo ngưỡng seq đã chốt.
- Phase 7: app integration/config flags/user stop/dry-run seam; không được gọi `begin_real_run` trong dry-run/probe.
- Phase 8: kiểm `PENDING_EMITTERS` rỗng sau khi phase 4–7 đã chuyển hết mã sang emitter thật.
