# Handoff: phân tích và thiết kế plugin knock_knock_mac chạy được với mọi nhân vật và nhiệm vụ mới

Ngày: 2026-12-05. Người giao: CTO/orchestrator (đang chạy live test song song). Người nhận: session `orca_session_id:2d40f57e-1fe5-4894-8ecc-a52046778ed7` (codex).

## 1. Mục tiêu (do chủ dự án đặt)

Một plugin chạy được với **mọi nhân vật** (Remiel, Nangong Yu, Lucia, Ben, các nhân vật khác) và **nhiệm vụ mới chưa từng làm**, không cần viết hồ sơ riêng bằng tay cho từng người. Trạng thái hiện tại: chỉ Remiel Type B (`直到海水变蓝`) chạy trọn qua plugin thật; mọi nhân vật/nhiệm vụ khác dừng an toàn vì thiếu hồ sơ.

Việc của session này: **phân tích và thiết kế**, không cài đặt code.

## 2. Việc phải làm

1. Gọi **một skill AgentKit phù hợp để thiết kế**. Đề nghị `ak-plan` (kế hoạch có tiêu chí chấp nhận và các phase thực thi được); nếu cần so sánh hướng tiếp cận trước thì chạy `ak-brainstorm` rồi `ak-plan`. Tự chọn skill phù hợp hơn nếu có lý do, và nói rõ đã chọn gì.
2. Đọc thêm skill của project khi cần: `zzz-od-dev-plugin`, `zzz-od-dev-state-machine`, `zzz-od-dev-app-conventions`, `zzz-od-dev-debug-automation`, `zzz-od-dev-cv-method`. Thư mục skill: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/.agents/skills/`.
3. **Tối ưu context window bằng subagent đúng model**: dùng subagent model nhỏ/nhanh cho việc đọc nhiều file, log, báo cáo và tóm tắt bằng chứng; dùng model mạnh nhất cho tổng hợp thiết kế và quyết định. Subagent chỉ trả bản tóm tắt có đường dẫn file/dòng, không dán log thô vào context chính. Đọc báo cáo có sẵn trước, đừng đọc lại JSONL thô nếu báo cáo đã trả lời.
4. Viết kế hoạch vào `plans/<YYMMDD-HHMM>-adaptive-quest-plugin/plan.md` (và phase-xx nếu cần) trong worktree `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/`, theo định dạng các kế hoạch hiện có trong `plans/`.
5. Gửi báo cáo ngắn về cho CTO bằng `orca orchestration send --to <handle terminal của CTO hoặc người giao> --type status` khi xong (nêu đường dẫn plan, quyết định chính, câu hỏi còn mở cho chủ dự án).

## 3. Ràng buộc cứng

- **Chỉ thiết kế.** Không sửa code trong `knock_knock_mac/`, không sửa `tests/`. Chỉ ghi dưới `plans/`. Được commit docs-only; **không push**.
- **Không chạm game, OD, MCP, `config/`, cấu hình người dùng.** CTO đang chạy live test Nangong Yu trên cùng máy; bất kỳ input nào vào game sẽ làm hỏng phiên.
- Không commit `AGENTS.local.md`. Không sửa bản gốc upstream `plugins/knock_knock/`. Không push, không mở PR, không đụng `upstream` (`kinggod899/knock_knock`).
- Giữ nguyên nguyên tắc **fail-closed**: không click khi chưa chắc màn hình, tên, thẻ, mục tiêu. Mọi tính năng "học" phải mặc định tắt và có cổng chặn.
- Mọi chữ Trung trong tài liệu có chú thích tiếng Anh trong ngoặc (quy ước dự án). Ghi tiếng Việt, ngắn gọn, không đoán: điều chưa kiểm chứng ghi rõ "chưa xác minh".

## 4. Dữ liệu và kinh nghiệm đã có (đọc theo thứ tự)

Plugin repo/worktree: `/Users/thangbui/orca/workspaces/knock_knock_bmthang94/knock-trust-ben/` (nhánh `knock-trust-ben`, đã đẩy lên `origin`).

1. `plans/reports/observation-261205-remiel-plugin-live.md`: chuỗi 13 lần chạy thật của Remiel, từng lỗi, commit sửa, bài học, điều chưa kiểm chứng.
2. `plans/261203-1212-companion-quest-runner/plan.md` (mục "Bằng chứng live 2026-12-05", bảng phase đã cập nhật) và `TODO-next-live-session.md`.
3. `docs/gameplay/knock-knock.md`, `docs/gameplay/screens/*.md` (menu, schedule, knock-knock), `docs/WORKLOG.md`.
4. Mã: `knock_knock_mac/quest/` (`runner.py`, `navigator.py`, `screens.py`, `dialogue.py`, `dialogue_runner.py`, `invite.py`, `guard.py`, `profile_schema.py`, `profile_loader.py`, `profiles/*.json`, `runlog.py`, `minimap.py`, `route.py`).
5. Dữ liệu chạy thật: `/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac/config/01/one_dragon/quest_runs/*.jsonl` và `*-stop.png`. Log đã có `nav_kind`, `pulse_outcome`, `nav_stop`.
6. Fixture: `tests/fixtures/quest/` (ảnh đã che, nhỏ). Ảnh đầy đủ giữ local.
7. Báo cáo cũ: `plans/reports/` (observation Lucia/Nangong Yu/Ben, movement-mechanism, nav-camera-turn).

## 5. Sự thật đã xác minh (không cần kiểm lại)

- Phụ thuộc hồ sơ riêng hiện nay: tên liên hệ và tên đầy đủ, tiêu đề thẻ, neo tracker (`和<tên>在『…』见面`), câu màn đen khi đến nơi, đáp án từng lựa chọn. Phần dùng chung đã chạy thật: nhận diện màn, cổng chặn click, điều hướng minimap, bố cục 2 và 3 lựa chọn, bảng thoát, ghi log và tiếp tục.
- Mô hình nhiệm vụ do chủ dự án xác nhận: (a) **lượt mời tạo ra nhiệm vụ**, bản thân nhiệm vụ không tốn lượt; (b) **nhiệm vụ Trust ngẫu nhiên** hiện trên bản đồ thành phố bằng chân dung nhân vật ở khu vực của nó, theo trí nhớ chủ dự án không tự xuất hiện trong lịch; (c) **nhiệm vụ lên cấp mặt cười** xuất hiện khi vòng tròn Trust (cạnh tên nhân vật trong hồ sơ liên hệ) đầy. Nhiệm vụ lên cấp không tăng Trust, chỉ nâng cấp biểu tượng. Trong lịch: biểu tượng ngôi sao (nhiệm vụ lên cấp, ví dụ `[信赖]传奇的日常` của Remiel) và biểu tượng ba chấm (nhiệm vụ do lượt mời tạo, ví dụ `[信赖]大富翁南宫羽`) là suy luận từ ảnh, chưa xác minh.
- Lưu ý còn mâu thuẫn chưa giải: `剩余邀约` giảm 3/3 → 2/3 trong lần plugin chạy thẻ Remiel có sẵn từ hôm qua. Chủ dự án nói nhiệm vụ không tốn lượt. CTO sẽ đọc `剩余邀约` trước và sau lần chạy Nangong Yu để lấy số liệu; thiết kế đừng giả định một đáp án.
- Nút vào lịch: nút quả địa cầu ở HUD bên phải, khoảng (1718,707) trên giao diện cảm ứng macOS (ước lượng từ ảnh, chưa đo); trong tài liệu dự án nó tên là `绳网` (Inter-Knot), tab `日程`. Knock Knock có tab danh bạ (biểu tượng điện thoại, hiện `忙碌/在线`) và tab tin nhắn (biểu tượng thứ hai, hiện `[已办]/[待办]` kèm tiêu đề thẻ). Mã hiện chỉ đọc danh sách đang hiện, không chọn tab tường minh.
- Minimap cố định hướng bắc. Hướng camera đọc từ vùng vàng từng lật 180° trên nền vàng nâu (đã sửa bằng kênh màu chặt, commit `562991d`). Dấu mục tiêu: có thể có hai dấu tím (sáng là đích, mờ là mồi); đã sửa chọn dấu (`00a7bb1`).
- NPC có thể chạy theo kịch bản tới vị trí mới khi tới gần (Remiel: khoảng cách 7,6 m nhảy lên 21,7 m). Hội thoại có thể mở sẵn khi tới gần.
- Lựa chọn hội thoại: bố cục 2 và 3 dòng (hàng y≈466/564/662), OCR tách mảnh từng dòng, dòng `…` trống, chữ phồn thể. Đáp án mở đầu và sau đó của Remiel đã có trong `profiles/remiel_until_sea_blue.json`.
- Bảng thoát đồng hành: `退出同行` chỉ được nhận khi có cấu trúc bảng (`ACCOMPANYLOG`, `代理人是否跟随`), nút phải nằm trong vùng định sẵn và ổn định; sau `确认` bảng còn hiện thêm vài khung.
- Mỗi lần sửa mã cần khởi động lại OD và nhập mật khẩu (khoảng 13 lần hôm nay). Chưa có công cụ phát lại offline trên ảnh dừng đã lưu.

## 6. Câu hỏi thiết kế cần trả lời (không bỏ sót)

1. **Tự rút thông tin từ chính thẻ/danh bạ** thay cho hồ sơ viết tay: tên, tiêu đề, neo tracker theo mẫu, câu màn đen (chấp nhận khi có tên nhân vật hay khi là màn đen có chữ trong giai đoạn chờ sau xác nhận?). Tiêu chí an toàn để không nhầm nhân vật.
2. **Chế độ học lựa chọn** (mặc định tắt): chọn dòng chưa thử khi có ≥2 dòng đọc được và không dính chữ tiêu dùng/mua sắm/chiến đấu; ghi dòng nào có toast Trust (`信赖度提升`/`信赖度大幅提升`); tệp học riêng, không ghi đè hồ sơ gốc; cách hợp nhất và quy ước nguồn (`learned`). Rủi ro một lựa chọn làm hỏng nhiệm vụ; ngân sách thử; điều kiện dừng.
3. **Hồ sơ nháp tự xuất** sau mỗi lần chạy (tên, neo, màn đen, các lựa chọn, toast, tuyến đường) để chủ dự án duyệt; lược đồ, xác thực (`profile_schema.py` rất chặt: không URL, đường dẫn, toạ độ, v.v.), chỗ lưu.
4. **Phát hiện nguồn nhiệm vụ**: thẻ trong tab tin nhắn (cần chọn tab tường minh?), biểu tượng nhân vật trên bản đồ thành phố, vòng Trust đầy (đo màu và tỉ lệ), mục `[信赖]` trong lịch với hai dạng biểu tượng. Đường vào `绳网`/lịch trên macOS. Cái nào cần nghiên cứu thêm dữ liệu mới.
5. **Hai loại nhiệm vụ**: loại do lượt mời (Type B, đồng hành) và loại lịch (Type A: `加入日程`, chọn buổi, `查看日程`, đi tới NPC) và nhiệm vụ lên cấp mặt cười. Mô hình trạng thái chung hay riêng; tái dùng tối đa `runner.py`/`navigator.py`.
6. **Điều hướng tổng quát**: cảnh đặc biệt (hàng rào dịch chuyển của Ben, cảnh cắt, NPC chạy kịch bản, cầu thang/tầng), khi nào bật `nav_blocked_memory` và `nav_camera_face`, đọc hướng nhân vật (đầu mũi tên), kiểm tra tới nơi. Cái nào nên là phase riêng.
7. **Kiểm chứng và vận hành**: công cụ phát lại offline trên ảnh dừng; cách nạp lại mã mà không cần khởi động lại OD; số liệu thời gian; tiêu chí "xong một nhiệm vụ" (đọc `[已办]` ở tab tin nhắn, toast Trust, vòng Trust, lịch).
8. **An toàn**: danh sách chặn (mua sắm, tiêu dùng, chiến đấu, cửa hàng), kiểm tra danh tính NPC, ngân sách lượt mời, không bao giờ tiêu lượt mời ngoài ý định, tiếp tục an toàn sau gián đoạn.
9. **Lộ trình**: thứ tự phase, mỗi phase có tiêu chí chấp nhận kiểm chứng được, dữ liệu live cần thu và ai thu, ước lượng rủi ro, điểm cần chủ dự án quyết (đặc biệt: mức độ tự quyết khi gặp màn lạ, chính sách tốn lượt mời).

## 7. Sản phẩm mong đợi

- `plan.md` (+ phase file) có: phạm vi, kiến trúc đề xuất, các phase kèm tiêu chí chấp nhận, rủi ro, câu hỏi còn mở cho chủ dự án, những gì cần thu thêm từ game thật.
- Bảng "đã xác minh / suy luận / chưa biết" cho các giả định.
- Báo cáo ngắn gửi CTO khi xong.
