---
title: "Phase 11: Legacy seam wiring"
status: blocked
priority: P2
effort: 4h
dependencies: [8]
---

# Phase 11: Legacy seam wiring

## Goal

Sau khi chủ dự án sửa luồng mời `挑选代理人` (Pick agent) → `点击邀约` (Click invite) và merge main, ghép nối thật luồng legacy với quest runner và thêm log luồng mời cũ. Phase này không chặn quest-only.

## Context

`结束` (End) hiện đóng giao diện Knock Knock (`app.py:1369-1371`). Khi đổi cạnh sang `转同行` (To companion), quest có thể bắt đầu khi Knock Knock vẫn mở, nên `invite.open_contacts()` phải chấp nhận xuất phát từ `CONTACT_LIST`/`CARD`, không chỉ world.

## Context: đọc / không đọc
Đọc: contract Phase 8; diff merge main; `app.py` khoảng 1358–1400 và các node `挑选代理人` (Pick agent)/`点击邀约` (Click invite); `quest/invite.py`.
Không đọc: audit, toàn bộ `app.py`, test trust lớn.
Ước tính context: 80–120k token.

## Files to Create / Modify

- Modify: `app.py`, `quest/invite.py`, `tests/test_quest_node_chain.py`.

## Tasks & Steps

1. Sau khi phase-11 hoàn tất, `quest_runner_enabled=True` chuyển nghĩa từ quest-only sang một-lượt-đủ; xóa nhánh quest-only tạm thời trong cùng thay đổi và chạy `test_quest_only_entry_removed_when_seam_wired`.
2. Đổi 11 cạnh hiện đi vào `结束` (End) của luồng legacy (`app.py:1358-1368`) theo seam Phase 8: chỉ khi cờ bật, status đi tới `转同行` (To companion), rồi `同行-运行` (Companion-run) → (kết thúc bình thường) `同行-确认` (Companion-confirm) → `结束` (End); mọi mã C/D ⇒ `同行-停止` (Companion-stop), theo Phase 8 bước 5; không xóa cạnh cũ.
3. `invite.open_contacts()` chấp nhận xuất phát từ `CONTACT_LIST`/`CARD` ngoài world bình thường.
4. Thêm log luồng mời cũ quanh `挑选代理人` (Pick agent) → `点击邀约` (Click invite) → xác nhận. Mỗi điểm chỉ một dòng `self._legacy_log(kind, **fields)`, không đổi cấu trúc node. Writer `legacy_runs/<run_id>.jsonl` best-effort: cùng định dạng `intent`/`result`, trường `flow=legacy_invite`; lỗi I/O bị nuốt và `log.warning`, không fsync, không đổi status/retry; quest `RunResult` ghi `legacy_run_id` để đối chiếu. Đường dẫn log được tiêm vào app; test dùng `tmp_path`.
5. Test chuỗi node thật; test thư mục legacy log chỉ đọc ⇒ chuỗi node/action legacy không đổi; test cũ không sinh file log ngoài `tmp_path`.

## Verification

- Test chuỗi node thật và `test_quest_only_entry_removed_when_seam_wired`; `test_quest_stop_chain_sends_no_input` chạy lại trên đồ thị thật sau khi nối seam.
- Test thư mục legacy log chỉ đọc ⇒ chuỗi node/action legacy không đổi; không sinh file ngoài `tmp_path`.
- `pytest -q tests`; `python scripts/validate_plugin.py --repo . --strict`.

## Success Criteria

- [ ] Một-lượt-đủ theo phương án A chạy được trong test chuỗi node thật.
- [ ] Không còn nhánh quest-only tạm thời.
- [ ] Log legacy best-effort không làm đổi hành vi luồng cũ.
