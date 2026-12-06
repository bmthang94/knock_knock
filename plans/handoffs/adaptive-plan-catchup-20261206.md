# Catch-up cho kế hoạch adaptive quest plugin (a8deed5 → 2026-12-06)

Mục đích: cập nhật `plans/261205-1046-adaptive-quest-plugin/` theo những gì đã đổi trong mã, đã quan sát live, và đã quyết sau commit `a8deed5`. Mọi mục dưới đây ghi rõ **đã kiểm live / chỉ ngoại tuyến / chưa biết**. Không tự suy thêm; nếu cần thêm bằng chứng, đọc các báo cáo và log được trích.

Nhánh: `knock-trust-ben` (đã push `origin`). Các commit sau `a8deed5`: `2c745a9`, `e2ded42`, `fc01aa2`, `bde97f0`, `d28d5a3`, `96f5ce1`, `9197b70`, `40fded6`, `8287f6b`, `d1532e6`, `d382c5d`, `f53f8fc`, `1bb16c1`, `13e489a`, `118f967`, `267cb4f` (`40542cd` (sửa cổng joystick, mục 6)).

## 1. Điều hướng cự ly gần (ảnh hưởng `phase-04-navigation.md`)

- **Lỗi đã tìm và sửa (live):** khi NPC đứng sát và che dấu mục tiêu trên minimap, navigator coi là NPC chạy theo kịch bản và dừng (`2c745a9`). Giờ nó nhớ dấu `inside` gần nhất (≤ 1,5 × `label_zone_px`, trong 2 vòng) và chạy bước lấy nét.
- **Lỗi quan trọng (live, `d28d5a3`):** hai lần đọc mũi tên ổn định (`ARROWS` x2) cộng `can_click` đã bị một điều kiện phụ (góc lệch hướng nhìn ước lượng từ dấu minimap > 12°) vô hiệu hoá, plugin nhích đi thay vì bấm. Quyết định: **mũi tên + `can_click` là bằng chứng gốc cho "đủ gần và đúng hướng"**; không còn điều kiện lệch góc, và không gửi xung `face`/servo khi mũi tên đang hiện. Điều kiện cho "mốc xong" của phase-04 nên dựa vào điều này.
- **Hướng nhìn nhân vật (`bde97f0`):** `player_facing` khớp mẫu mũi tên minimap (bước 5°, offset thực nghiệm +10°; trên 22 khung đã dịch chuyển: trung vị sai 18,4°, 19/22 trong ±30°, tối đa 36,9°; trên 422 khung chụp: đọc được 422/422, không nhấp nháy khi đứng yên). Khi di chuyển, giá trị đọc nhảy 20° ↔ 350° giữa các vòng (run `c06cb436`), nên **chưa tin làm tín hiệu điều khiển**. Dấu của xung servo theo vị trí bảng tên **chưa kiểm live** (không có xung servo nào trong các run có dữ liệu). Vị trí marker ở cự ly gần bị méo; một tiêu chí khoảng cách+hướng mô phỏng trên 422 khung cho TP136/FN269/FP2/TN15, không dùng làm cổng bấm.
- **Nhật ký:** `nav_round` mỗi vòng đo (marker, label, focus_state, arrows_stable_count, camera_heading, facing_*, route_dots) và `pulse_outcome` (từ trước). Dùng để chẩn đoán sau run.
- **Navigator ở thế giới thường:** `NavConfig.allowed_world_screens` (mặc định chỉ `WORLD_COMPANION`; nhiệm vụ Trust truyền `WORLD_PLAIN`). Dấu mục tiêu của nhiệm vụ lịch trên minimap vẫn tìm được (run `d45bd227` thấy marker `inside` ở 24,4 px).

## 2. Kết thúc đồng hành (ảnh hưởng `phase-03-dialogue.md` / chặng thoát)

- **Khung đen sau `确认` thoát đồng hành (live, `96f5ce1`):** game chuyển cảnh qua khung đen hoàn toàn (max pixel 0); `screens.py` xếp `UNKNOWN`. Vòng chờ sau `确认` giờ coi khung đen hoàn toàn là đang tải (có giới hạn `loading_timeout_s`); khung không đen vẫn dừng. `WAIT_LOADING` cũng không còn bị mất khỏi kết quả cuối.
- Trước đó đã có (phiên trước): panel thoát cần cấu trúc `ACCOMPANYLOG`, nút thoát giới hạn vùng, panel còn đọng được dung thứ có giới hạn.

## 3. Bằng chứng live mới (ảnh hưởng bảng mức chắc chắn trong `plan.md`)

- **Nangong `nangong_tycoon` (Type B) chạy trọn qua plugin** (run `ee4b6701`): tới NPC (2 xung), tương tác 1 lần, 3 lựa chọn đã chọn và ghi (`合伙人?`, `南宫想用这个换取协助?`, `南宫经常做这种事？`; trước đó `今天有什么计划？`, `那就出发吧`), vào `自由同行`, thoát, `确认`. Run kết thúc `unexpected_screen` do khung đen (đã sửa ở mục 2). MESSAGE tab (ảnh của chủ dự án sau reset ngày): `[已办]大富翁南宫羽` + `委托已完成`. Nhiệm vụ được mời hôm 12-05, hoàn thành hôm 12-06 sau reset; `剩余邀约` về 3/3 sau reset.
- **Toast Trust quan sát lần đầu (live, trong log OCR của OD, không phải sự kiện JSONL riêng):** `信赖度提升` (trong hội thoại) và `信赖度大幅提升` (khi vào `自由同行`); `trust_seen=True` đã ghi ở bước chuyển `free_walk`. Frame đúng lúc cờ bật không có sự kiện riêng.
- Tiến độ `nangong_tycoon` còn ở `exit` (chưa chốt) vì run dừng; theo đọc mã (chưa có test riêng), lần chạy sau ở thế giới thường sẽ gọi `_finalize` → `COMPLETED`.
- Trạng thái nhiều thẻ cùng lúc (một số `[已办]` cũ của Remiel/Lucia vẫn hiện ở MESSAGE tab; Ben hiện `[图片]`).

## 4. Nhiệm vụ Trust trong lịch (không phải Type A cổ điển) — ảnh hưởng thiết kế nhánh A/B và "nhiệm vụ lên hạng"

Quan sát thủ công của chủ dự án (không phải plugin) trên Remiel `[信赖]传奇的日常`, ghi video khung hình; báo cáo `plans/reports/observation-261206-remiel-trust-typeA-live.md`; fixture `tests/fixtures/quest/frames/T01..T11`, OCR `tests/fixtures/quest/ocr/trust_ui/`.

- **Trigger (chủ dự án xác nhận):** sau khi nhiệm vụ mời (Type B) xong trong cùng ngày và vòng Trust đầy, `[信赖]…` tự xuất hiện trong lịch Inter-Knot (绳网 → `日程`) và tự được theo dõi. **Không xuất hiện trong UI Knock Knock** và **không cần** `加入日程`, chọn buổi, `查看日程`. Đây là một loại thứ ba, khác Type A cũ (Ben) và Type B.
- Nhiệm vụ này **không tăng điểm Trust**, nó nâng bậc Trust (banner xanh `信赖度等阶提升 / Good job!`); sau đó bảng `信赖奖励` có hàng `提升信赖至「友好」可领取，并开启密友同行` (nhận bằng `[领取]`, hộp `获得`, `确认`) và mở khoá `密友同行`.
- **Luồng thấy được:** lịch → mục `[信赖]传奇的日常` (đã theo dõi) → nút `前往` → bản đồ `前往` → `NOW LOADING` → đi bộ tới Remiel → tương tác → hội thoại cắt cảnh → `菜单` (góc trên phải) → hộp `是否跳过「…」的剧情?` (`取消` / `确认`) → banner → mở Knock Knock → bấm biểu tượng mặt cười có vòng Trust trên thẻ (chủ dự án xác nhận) → `信赖奖励` → `[领取]` → `获得` → `确认`.
- **Skip hội thoại (chủ dự án xác nhận):** bấm `确认` ở hộp bỏ qua **không ảnh hưởng điểm Trust**; chọn đáp án khi nói chuyện với NPC mới mới ảnh hưởng điểm. Nhiệm vụ Trust vì vậy dùng đường skip, không dùng `dialogue_runner`.
- Hai đường mở lịch (suy ra từ ảnh, chủ dự án xác nhận): nút quả cầu bên phải HUD ≈ (1718,709) hoặc `≡` (130,71) → menu → `绳网` (1014,949). Toạ độ khác đo bằng OCR/màu trên khung 1920×1080 (xem `quest/trust_ui.py`).
- Nhiệm vụ Trust kế tiếp của Remiel: `[信赖]过去的过去` (`和蕾米埃尔一起观看录像带`, ở `录像店`), là ca chạy thử live.
- **Chưa biết:** tab `日程` luôn mặc định hay không; nhiều mục `[信赖]` cùng lúc; nhiệm vụ hết hạn thế nào qua ngày; hộp bỏ qua có hiện ở mọi cảnh; Nangong/Lucia có cùng bố cục; `已领取` có đọc được sau khi cuộn.

## 5. Thực thi Trust task (phase 12 mới của kế hoạch cũ `261203-1212-companion-quest-runner`)

- `d382c5d`: 6 màn hình mới (`PAUSE_MENU`, `SCHEDULE_LIST`, `MAP_GOTO`, `STORY_SKIP_CONFIRM`, `TRUST_REWARDS`, `REWARD_POPUP`), kiểu toast `rank_up`, helper (`schedule_trust_entries`, `schedule_tab_active`, `skip_task_name`, `reward_rows`, `reward_row_claimable`), `quest/trust_ui.py`.
- `f53f8fc` + `1bb16c1`: `quest/trust_task.py` (`TrustTaskRunner`), khóa hồ sơ `trust_task`, hồ sơ Trust riêng cho Remiel, mã lý do mới (`TRUST_TASK_NONE/AMBIGUOUS`, `SCHEDULE_NOT_REACHED`, `SKIP_NOT_CONFIRMED`, `REWARD_LABEL_MISMATCH`), test an toàn (nhận thưởng tối đa 3, dừng khi gặp lựa chọn, tương tác một lần, v.v.).
- `118f967`: nối đồ thị node, chế độ vào riêng (`信赖任务`), cờ `trust_task_enabled` (config-file only, mặc định tắt, loại trừ với quest-only/Ben/học/đồng hồ).
- **Live (12e) đã chạy một phần (run `d45bd227`)**: globe → lịch (`schedule_list`) → `前往` → bản đồ `前往` → tải → navigator thấy marker; **lỗi:** xung joystick đầu tiên bị port từ chối (`ack: port` → `input_failed`) vì `quest/adapter.py` chỉ cho joystick khi màn hình là `WORLD_COMPANION`, mà thế giới thường là `WORLD_PLAIN`. Test offline dùng port giả nên không thấy. Đã sửa ở `40542cd` (mục 6). Các bước sau điều hướng (tương tác, skip, `信赖奖励`) **chưa chạy live**.
- Chế độ chạy khô của nhánh này dừng ngay trước khi đọc màn hình; không cho thông tin về nhận diện/toạ độ. Em đề xuất bỏ qua chạy khô và chạy thật có người cạnh.

## 6. Việc đang làm / chưa xong (khi viết file này)

- **Đã sửa và đã chép vào OD (commit `40542cd`, offline):** `make_quest_ports` thêm tham số `joystick_screens` (mặc định `WORLD_COMPANION`, giữ nguyên hành vi cũ); node Trust truyền `WORLD_PLAIN`; thêm test port thật cho cả hai màn hình. Chưa chạy lại live.
- Sau đó: chạy lại 12e (cần OD khởi động lại + mật khẩu sudo ngay trước khi bấm `Start`), kiểm các bước sau điều hướng, rồi kiểm `[已办]`/trạng thái Trust.
- PR `knock-trust-ben` → `bmthang94/knock_knock:main` do lead tạo và merge sau khi viết file này; cập nhật kế hoạch adaptive sẽ vào một PR tiếp theo.

## 7. Giao diện cài đặt (ngoài phạm vi kế hoạch adaptive nhưng đã đổi)

- `267cb4f`: giao diện cài đặt tiếng Anh theo ngôn ngữ OD (`knock_knock_mac/i18n.py`, `assets/i18n/en.yml`), cùng cơ chế với bagel_mac; log, tên node, khoá cấu hình không đổi; `plugin.json` 0.1.9 / versionCode 10. Chưa chép vào OD cho đến khi sidekick sync.

## 8. Tác động tới kế hoạch adaptive (đề nghị cập nhật, không bắt buộc)

1. Thêm loại nhiệm vụ thứ ba **"Trust rank-up trong lịch, không cần join"** vào phần nhánh vào nhiệm vụ; đang có runner riêng (phase 12), chưa hợp nhất với runner chung.
2. Điều kiện hậu "tới NPC" nên dùng mũi tên ổn định + `can_click`, không dùng khoảng cách/hướng minimap cự ly gần.
3. Chặng thoát cần chấp nhận khung đen hoàn toàn.
4. Chặng "đối soát" có thêm nguồn bằng chứng: toast `信赖度提升/大幅提升/等阶提升`, MESSAGE tab `[已办]`, hàng thưởng `已领取`.
5. Rủi ro mới: hard-coded `WORLD_COMPANION` trong port; mọi chế độ vào mới phải kiểm port thật, không chỉ port giả.
6. Quyết định của chủ dự án (đáng ghi vào phần quyết định): skip hội thoại của nhiệm vụ Trust được phép; đường vào Trust là lịch chứ không phải Knock Knock; chỉ chọn đáp án khi NPC mới.
