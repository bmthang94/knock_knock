# Verification: Quest Phase 8 (App integration)

Ngày: 2026-12-04 ICT. Python: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.venv/bin/python`, `TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8`. Không chạm game/OD runtime.

## Lệnh và kết quả

### Test mục tiêu
`pytest -q tests/test_quest_app_gate.py tests/test_quest_node_chain.py tests/test_quest_runner.py tests/test_quest_replay.py | tail -n 30`
```
..............................................                           [100%]
=============================== warnings summary ===============================
../../../../../../Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89
  /Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/zzz-od-test/test/conftest.py:89: PytestCollectionWarning: cannot collect test class 'TestContext' because it has a __init__ constructor (from: tests/test_quest_node_chain.py)
    class TestContext(ZContext):

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
118 passed, 1 warning in 22.47s
```

### Toàn bộ test
`pytest -q tests | tail -n 15`
```
........................................................................ [ 91%]
........................................................................ [ 98%]
..................                                                       [100%]
(6 PytestCollectionWarning về class TestContext của zzz-od-test, có sẵn)
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
1026 passed, 6 warnings in 178.66s (0:02:58)
```

### Validate plugin
`python scripts/validate_plugin.py --repo . --strict`
```
PASS file README
PASS file LICENSE
PASS id knock_knock_mac
PASS versionCode 9
PASS risk automation,ocr,process
PASS file knock_knock_mac/factory.py
PASS file knock_knock_mac/const.py
PASS APP_ID knock_knock_mac
PASS file knock_knock_mac/__init__.py
EXIT:0
```

### `git diff --check`
Không có output, exit 0.

### Ruff (phụ)
`adapter.py`, `probe.py`, `config.py`: `All checks passed!`. Các file rộng hơn còn lỗi ruff có sẵn từ phase trước (không sửa ngoài phạm vi).

## File tạo
`knock_knock_mac/quest/chain.py`, `knock_knock_mac/quest/adapter.py`, `knock_knock_mac/quest/probe.py`, `tests/test_quest_app_gate.py`, `tests/test_quest_node_chain.py`, `plans/reports/phase-08-contract.md`, báo cáo này.

## File sửa
`knock_knock_mac/app.py`, `knock_knock_mac/config.py`, `knock_knock_mac/setting_flyout.py`, `knock_knock_mac/quest/runner.py`, `knock_knock_mac/quest/runlog.py`, `docs/gameplay/knock-knock.md`, `tests/test_quest_runner.py`, `tests/test_quest_runlog.py`, `tests/test_trust_flyout.py`, `tests/test_trust_baseline_equiv.py`.

## Điều chưa xác nhận
- Mọi thứ chưa chạy thật: `pc_alt` cho nút “...” và các click quest khác, `touch_drag_hold` trên PlayCover, tọa độ interact/exit, dry-run/probe trên khung thật (Phase 9).
- `quest_character_ids` rỗng = mọi hồ sơ đóng gói: chưa được chủ dự án xác nhận.
- Seam `转同行` chưa nối thật (Phase 11); `quest_allow_imported` chưa có loader (Phase 10).
- Test probe 300 vòng monkeypatch phép đo CV để nhanh; đường đo thật có test riêng ở các phase trước.
- Review diff: đã đọc `adapter.py` và các node trong `app.py`; các phần còn lại dựa vào bộ test xanh.

## Rủi ro
- Dry-run kết thúc `round_fail('dry_run')` (do mã nhóm C): có thể gây hiểu nhầm là lỗi.
- Node xác nhận ghi thêm một file `<run_id>-confirm.jsonl` (tiêu hao slot giữ 30 lượt).
- Quest-only bypass `Transport`: người dùng phải tự đứng ở world bình thường (đúng thiết kế).

Status: DONE_WITH_CONCERNS
