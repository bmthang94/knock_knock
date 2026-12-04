# Xác minh Phase 2: Quest profiles and contracts

Ngày: 2026-12-03 23:52 ICT. Worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben`, branch `knock-trust-ben`. Không chạm game, không khởi động/restart OD, không commit/push/bump version, không sửa file trong thư mục kế hoạch.

**Status: DONE_WITH_CONCERNS**

Lý do không phải DONE tuyệt đối: hai lựa chọn mở đầu của Nangong Yu vẫn chỉ có evidence dạng text-only; một số neo dialogue tạm là chính answer text vì Phase 2 không cung cấp prompt fixture; guard store/payment/combat mới là heuristic OCR tối thiểu và cần Phase 3/5/6 siết bằng vision primitives.

## Lệnh và kết quả nguyên văn

Môi trường dùng cho mọi lệnh Python: `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8` và interpreter `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`.

### Narrow pytest

```text
$ python -m pytest -q tests/test_quest_profiles.py tests/test_quest_profile_loader.py tests/test_quest_decisions.py tests/test_quest_errors.py tests/test_quest_progress.py tests/test_quest_guard.py 2>&1 | tail -n 30
.................................................................        [100%]
65 passed in 2.23s
```

### Full pytest

```text
$ python -m pytest -q tests 2>&1 | tail -n 15

../../../../../../Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89
  /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89: PytestCollectionWarning: cannot collect test class 'TestContext' because it has a __init__ constructor (from: tests/test_trust_engine.py)
    class TestContext(ZContext):

../../../../../../Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89
  /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89: PytestCollectionWarning: cannot collect test class 'TestContext' because it has a __init__ constructor (from: tests/test_trust_flow.py)
    class TestContext(ZContext):

../../../../../../Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89
  /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89: PytestCollectionWarning: cannot collect test class 'TestContext' because it has a __init__ constructor (from: tests/test_trust_learn_app.py)
    class TestContext(ZContext):

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
656 passed, 5 warnings in 136.15s (0:02:16)
```

Baseline Phase 1 là 591 passed; kết quả mới là 656 = 591 + 65 test Phase 2, không test cũ nào đỏ.

### Plugin validator

```text
$ python scripts/validate_plugin.py --repo . --strict
rc=0
PASS file README
PASS file LICENSE
PASS id knock_knock_mac
PASS versionCode 9
PASS risk automation,ocr,process
PASS file knock_knock_mac/factory.py
PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac
PASS file knock_knock_mac/__init__.py
```

### Diff check

```text
$ git diff --check
diff_rc=0
```

Không có output lỗi whitespace.

### Git status

```text
 M knock_knock_mac/app.py
 M knock_knock_mac/config.py
 M knock_knock_mac/setting_flyout.py
 M tests/test_contact_traversal.py
?? .od-test/
?? docs/gameplay/
?? knock_knock_mac/quest/
?? knock_knock_mac/trust/
?? plans/
?? tests/conftest.py
?? tests/fixtures/
?? tests/test_quest_decisions.py
?? tests/test_quest_errors.py
?? tests/test_quest_guard.py
?? tests/test_quest_profile_loader.py
?? tests/test_quest_profiles.py
?? tests/test_quest_progress.py
?? tests/test_trust_app_config.py
?? tests/test_trust_app_target.py
?? tests/test_trust_baseline_equiv.py
?? tests/test_trust_chat_list.py
?? tests/test_trust_decisions.py
?? tests/test_trust_engine.py
?? tests/test_trust_flow.py
?? tests/test_trust_flyout.py
?? tests/test_trust_learn_app.py
?? tests/test_trust_learn_pure.py
?? tests/test_trust_list_scan.py
?? tests/test_trust_lumina.py
?? tests/test_trust_observer.py
?? tests/test_trust_ports.py
?? tests/test_trust_progress.py
?? tests/test_trust_runner.py
```

Bốn file modified là các sửa đổi có chủ đích đã tồn tại trước Phase 2; tôi không ghi vào chúng. Các thư mục/file untracked của trust, fixture, plans và test trust đã tồn tại từ baseline/Phase 1; phần mới của Phase 2 là `knock_knock_mac/quest/`, sáu `tests/test_quest_*.py`, và hai report trong `plans/reports/`.

### Lint chú thích chữ Hán

`python3 /tmp/p1_zh_lint.py` đã chạy trên contract report trước khi viết file này và không có output. Kết quả trên cả hai report được cập nhật ở cuối file này sau khi chạy lần cuối.

## File đã tạo

### Package mới

- `knock_knock_mac/quest/__init__.py`
- `knock_knock_mac/quest/profiles.py`
- `knock_knock_mac/quest/profile_schema.py`
- `knock_knock_mac/quest/profile_loader.py`
- `knock_knock_mac/quest/ports.py`
- `knock_knock_mac/quest/observer.py`
- `knock_knock_mac/quest/screens.py`
- `knock_knock_mac/quest/dialogue.py`
- `knock_knock_mac/quest/errors.py`
- `knock_knock_mac/quest/guard.py`
- `knock_knock_mac/quest/runlog.py`
- `knock_knock_mac/quest/progress.py`
- `knock_knock_mac/quest/profiles/lucia.json`
- `knock_knock_mac/quest/profiles/nangong_yu.json`

### Tests mới

- `tests/test_quest_profiles.py`
- `tests/test_quest_profile_loader.py`
- `tests/test_quest_decisions.py`
- `tests/test_quest_errors.py`
- `tests/test_quest_progress.py`
- `tests/test_quest_guard.py`

### Reports

- `plans/reports/phase-02-contract.md`
- `plans/reports/verification-261203-2352-quest-phase2.md`

## Điểm đã xác nhận bằng test

- Hai bundled profile nạp được bằng validator stdlib; đúng `卢西娅` (Lucia), `特供食谱` (Special-supply recipe), `南宫羽` (Nangong Yu), `大富翁南宫羽` (Tycoon Nangong Yu), tracker và answer bắt buộc.
- Opening Nangong Yu có exact `source='observed'` và `origin='text-only, no fixture'`.
- Loader từ chối file quá 64 KB, duplicate key, `NaN`/`Infinity`, depth quá giới hạn, unknown key, chuỗi giống tọa độ, ID sai pattern, hidden/control character, thiếu placeholder `<name>` (name placeholder), answer rỗng của `choice`, và duplicate `card_title` sau normalize.
- Fixture `contacts.json` phân loại `CARD`; `L09` và `N07` nhận đúng hai choice rows; `dlg16.json` không bị nhận nhầm `CHOICE`; text ngoài option rows bị bỏ qua.
- Toast `信赖度大幅提升` (Trust greatly increased) là overlay, không phải `QuestScreen`.
- `decide_dialogue` click đúng preferred observed answer; unknown multi/single option và unknown/empty answer đều fail-closed; fake third profile chạy chỉ bằng JSON data.
- `ReasonCode` enum/table có test hai chiều emitted/pending/reserved; `close_expired` chỉ tồn tại ở store và unit test reserved.
- Progress transitions, corrupt fail-closed, atomic temp+replace, `set_seq`, `close_done`, reserved `close_expired`, và `begin_real_run` đều có test.
- `begin_real_run(run_id)` tăng đúng 1 mỗi lần, persist sau reload, giữ 0 khi chưa gọi, raise `ProgressUnreadable` và không đổi bytes khi file corrupt.
- Guard chặn `次数` (count) và `¥` (yen/yuan sign), chặn mismatch tên invite/exit, không chặn keyword xuất hiện trong dialogue thường, và `gated_click` không gọi port click khi bị deny.

## Quyết định/giả định

1. `begin_real_run` là public API duy nhất để tăng `run_seq`; store không tự tăng vì store không biết real run/dry-run/probe. Phase 6 phải gọi đúng một lần sau first contact-list read của real run.
2. Ngưỡng lock đã khóa: diff 0/1 là `awaiting_done`; diff từ 2 là `possible_prior_invite`. Phase 2 chưa có caller nên chưa phát mã; hai mã vẫn trong `PENDING_EMITTERS`.
3. Prompt anchors hiện là answer text vì thiếu prompt fixture; đây là lựa chọn đơn giản nhất và đã ghi trong contract.
4. Chỉ answer `preferred` và `source=OBSERVED` được click; `GUIDE`/`IMPORTED`/`UNKNOWN` dừng `unverified_step`.
5. Empty frame không evidence là `UNKNOWN`; `WORLD_PLAIN` cần ít nhất OCR/tracker evidence.
6. Nangong Yu chưa có long full-name khác, nên full name hiện là `南宫羽` (Nangong Yu).

## Điều chưa xác nhận

- Hai opening choices của Nangong Yu vẫn chưa có ảnh/OCR fixture; không thể replay thị giác phần đó.
- Prompt thật của từng dialogue step chưa được建模 (modeled) riêng; anchors có thể cần thay bằng prompt text khi Phase 3/6 có fixture đầy đủ.
- Template arrow/option matching mới ở mức contract tối thiểu; false positive ngoài fixture chưa được đo.
- Store/payment/mini-game/combat chưa có classifier riêng; `forbidden_screen` hiện dựa vào `UNKNOWN` và marker OCR tối thiểu.
- Chưa có logic Phase 3–7: navigator, invitation runner, dialogue runner, app seam, runlog writer.

## Rủi ro

- Nếu một answer lặp lại ở nhiều bước, anchor-as-answer có thể làm nhiều step khớp và runner dừng `unknown_choice`; cần fixture prompt để tách.
- Nếu OCR lệch nhiều, center conversion từ fixture box vẫn đúng nhưng runtime OCR object phải đã là center theo contract; Phase 3 cần test adapter thật.
- `git diff --check` không kiểm tra nội dung untracked files; các file mới vẫn chưa được stage nên lệnh này chỉ là điều kiện cần, không phải đủ.

## Lint chữ Hán cuối cùng

```text
$ python3 /tmp/p1_zh_lint.py plans/reports/phase-02-contract.md plans/reports/verification-261203-2352-quest-phase2.md
lint_rc=0
```

Không có output cảnh báo.

## Bổ sung sau review của Dev (lead)

- Sửa `quest/guard.py::deny_click`: kiểm tên (`exit_name_mismatch`) chỉ áp dụng cho `EXIT_CONFIRM`; panel `EXIT_PANEL` (có nút `退出同行` (Exit companion mode)) không có tên nhân vật nên trước đây luôn bị chặn nhầm. Thêm test `test_exit_panel_click_not_blocked_by_missing_name` trên fixture `ocr/nangong/exit_after_exit_click.json`.
- Sau sửa: `pytest -q tests/test_quest_*.py` xanh (66 test quest), validate `--strict` rc=0, `git diff --check` rc=0. Toàn bộ `pytest -q tests` chạy cuối trước sửa này: 656 passed; sửa chỉ chạm guard nên không ảnh hưởng test cũ.
