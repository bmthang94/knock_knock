---
title: "Phase 10: Profile import/export (optional)"
status: todo
priority: P2
effort: 4h
dependencies: [2, 8]
---

# Phase 10: Profile import/export (optional)

Phase con không chặn v1. Lõi v1 chỉ dùng hai hồ sơ JSON đi kèm. Phase này bổ sung xuất/nhập hồ sơ ra/vào thư mục dữ liệu người dùng theo đúng validator stdlib của Phase 2.

## Context: đọc / không đọc
Đọc: contract Phase 2/8; `quest/profile_loader.py`, validator và test liên quan.
Không đọc: audit, `app.py`, fixture ảnh.
Ước tính context: 40–70k token.

## Tasks & Steps

1. Xuất một hồ sơ hợp lệ ra file JSON.
2. Nhập file ngoài: kiểm validator trước, tên đích `<character_id>__<event_id>.json`, ghi nguyên tử, từ chối symlink và không ghi đè hồ sơ bundled; mọi đáp án giữ nguồn `imported`.
3. Hồ sơ nhập chỉ chạy khi `character_id` nằm trong `quest_character_ids` **và** `quest_allow_imported=True` (mặc định False); `RunResult` có cảnh báo `imported_profile`.
4. Test: khóa lạ, tọa độ/lệnh/đường dẫn/URL, quá cỡ, khóa trùng, NaN, độ sâu quá mức, ký tự ẩn/đảo chiều, path traversal/symlink, thiếu cờ `quest_allow_imported`.

## Success Criteria

- [ ] Import/export hoạt động mà không làm giảm an toàn của validator.
- [ ] Không chặn hoàn thành lõi v1 53h.
