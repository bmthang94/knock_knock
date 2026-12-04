# Khảo sát dẫn đường Trust với nhân vật khác: BLOCKED ở bước kiểm tra máy

Ngày 2026-12-03, khoảng 14:00 ICT (TZ Asia/Ho_Chi_Minh). Worktree `knock-trust-ben`, HEAD `5caab7c`. Không thao tác game, không click, không restart, không chạy Run, không đổi config hay giờ, không sửa code.

## Kiểm tra bước 1 (chỉ đọc)

| Mục | Quan sát | Kết luận |
|---|---|---|
| Git | HEAD `5caab7c`, các thay đổi chưa commit khớp handoff | Khớp |
| MCP Mac cổng 23001 | `/health` trả `{"ok":true,"server":"zzz_od","ready":true}`; cổng do python pid 30936 (uv cha 30933, ttys015) nghe; `vhid-click-client` vẫn chạy | Trả lời được |
| `check_game_window` (MCP Mac) | `is_win_valid=false`, `is_win_active=false`, x/y/width/height đều null | Không có cửa sổ game |
| Tiến trình game | Không còn pid 57123; `ps` không có tiến trình PlayCover hay game; danh sách ứng dụng có cửa sổ chỉ gồm Finder, Brave, Activity Monitor, Orca, Terminal, Safari, Photos | Game và PlayCover không chạy |
| GUI OD | Không có tiến trình GUI python nào; chỉ còn `./启动一条龙.command` (Launch One-Dragon, the OD launcher script) (pid 71122) và server MCP 30933/30936 chạy từ lượt trước | GUI OD không mở |
| `analyze_screen` | Không có ảnh trả về (`screenshot_path` rỗng) | Không chụp được màn `日程` (Schedule) |

## Kết luận

Tiền điều kiện của handoff (GUI OD và cửa sổ game PlayCover đang mở, đang ở `日程` (Schedule) với mục Trust đã chọn) không đúng. Màn `日程` (Schedule), tiêu đề sự kiện, nhân vật và điểm gặp không thể đọc. Chuỗi máy bay → bảng bản đồ → `前往` (Go to) → `[点击]前往任务目标` ([Click] Go to quest objective) chưa có quan sát nào. Mở lại game hoặc GUI OD, đăng nhập và đưa về `日程` (Schedule) là thao tác đổi trạng thái ngoài phạm vi handoff (không có phép mở game) và cần chủ tài khoản. Không có cú bấm nào trong lượt này, nên không có bằng chứng ảnh mới.

## Nhận định về `[点击]前往任务目标` ([Click] Go to quest objective)

Chưa có dữ liệu để kết luận. Vẫn cần quan sát live: nút mở bản đồ, đặt ghim, tự di chuyển hay không đổi gì.

## Để resume

```sh
export TZ=Asia/Ho_Chi_Minh LC_ALL=C.UTF-8
curl -s http://127.0.0.1:23001/health
python3 /tmp/ben_mcp/mcp.py check_game_window   # cần is_win_valid=true
python3 /tmp/ben_mcp/snap.py x0                 # ảnh che UID + OCR lọc UID vào .od-test/evidence/
```
