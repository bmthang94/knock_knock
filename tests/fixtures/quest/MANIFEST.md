# MANIFEST: fixture Companion Quest Runner (Phase 1)

Tạo ngày 2026-12-03 ICT bởi Phase 1 (Dev). Nguồn tất cả: bằng chứng live ngày 2026-12-03 trong `.od-test/nav_proto/` và `.od-test/evidence/` của worktree này. Mục đích: để Phase 2/3/4/5/6 dựng replay offline mà không cần game.

## Quy tắc quyền riêng tư (đã kiểm)

- Mọi ảnh toàn khung 1920×1080 trong `frames/` đã được kiểm bằng chương trình: vùng (1380,1010)–(1920,1080) toàn đen (độ sáng tối đa ≤ 8) ở tất cả 30 ảnh, và đã NHÌN BẰNG MẮT từng ảnh toàn khung (qua bảng tổng hợp 2×N phóng 960×540 mỗi ảnh; vùng khác ngoài vùng che không có chữ UID). Cột "Đã nhìn" bên dưới.
- Crop minimap (`minimap/`) cắt từ vùng (1552,153)–(1762,408), nằm ngoài vùng che; đã xem toàn bộ 98 crop trên một bảng tổng hợp, chỉ có bản đồ nhỏ, không có chữ.
- JSON OCR trong `ocr/` được sinh lại: bỏ mọi mục OCR có tâm trong (1380,1010)–(1920,1080) VÀ mọi mục có chữ khớp `UID` hoặc dãy ≥ 9 chữ số; bỏ trường `screenshot_path`, `vision_hint`; làm tròn `confidence` 4 chữ số; không có đường dẫn tuyệt đối.
- CSV làm sạch: bỏ cột `pre`, `post`, `resp`, `response` (đường dẫn tuyệt đối và phản hồi JSON-RPC); số thực làm tròn tối đa 6 chữ số thập phân (để tránh dãy ≥ 9 chữ số liền nhau; sai khác nhỏ hơn 5e-7, dưới ngưỡng nhiễu 0.07 px đã đo).
- Kiểm: `rg -n '[0-9]{9,}' tests/fixtures/quest` rỗng (không cần ngoại lệ hash; không có hash nào trong thư mục này). Không còn chuỗi UID thật nào và không còn đường dẫn tuyệt đối trong thư mục (đã quét cả hai).
- Ảnh gốc chưa che (`.debug/zzz_od_mcp/screenshot/` của repo OD và `.od-test/evidence/` các ảnh không có hậu tố `masked`) KHÔNG được chép vào đây.

The 30 Lucia and Nangong full-frame fixtures listed below were restored from
their documented archived sources. Their pixels outside the mask match the
sources exactly, and the masked rectangle is black. The additional historical
frames use the same mask; their OCR fixtures exclude identifier-bearing rows.

## Baseline trước Phase 1

- HEAD `5caab7c`, branch `knock-trust-ben`; cây làm việc có sửa đổi chưa commit có chủ đích (26 dòng `git status --short`, xem báo cáo `plans/reports/verification-*-quest-phase1.md`).
- `pytest -q tests`: **591 passed**, 5 warnings (137 s). Sau Phase 1 phải giữ nguyên 591 (Phase 1 không thêm test).
- `python scripts/validate_plugin.py --repo . --strict`: PASS; `git diff --check`: sạch.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `frames/` | 30 ảnh toàn khung 1920×1080 đã che UID, đặt tên theo bước (`L` = Lucia, `N` = Nangong Yu) |
| `minimap/` | 96 crop minimap (210×255) theo từng hàng CSV (`<csv>_<n>_pre.png` và `<csv>_<n>_post.png`) + 2 crop minimap 402×402 sau hội thoại (không còn dấu sao) |
| `focus/` | crop nhãn NPC: `arrows_*` (có mũi tên ◀▶), `plain_*` (không mũi tên), `absent_*` (không có nhãn) |
| `nav_csv/` | 7 CSV làm sạch + cột `kind_norm`, `crop_pre`, `crop_post` |
| `ocr/` | JSON OCR đã lọc, `lucia/`, `nangong/`, và hai `dialogue_log_*.jsonl` |

## Ánh xạ `kind_norm`

| `kind` gốc (tiếng Việt) | Nghĩa | `kind_norm` |
|---|---|---|
| `chính` | xung chính theo hướng tính toán | `primary` |
| `thử lại`, `thử lại chính`, `thử lại né phải` | gửi lại đúng một lần sau khi không đi được | `retry` |
| `né trái`, `né phải`, `quét góc` | xung lệch góc để vòng vật cản/quét góc | `sweep` |
| `F`, `F sau quét` | xung tiến thẳng (forward) sau khi né/quét | `forward_after_sweep` |
| (không có cột `kind`) `joystick_log` | xung hiệu chuẩn đầu tiên | `primary` |
| (không có cột `kind`) `focus_probe_log` | xung lấy nét rất ngắn (hold 0.25 s) | `focus` |
| — | giá trị `manual` | không có hàng nào trong 7 CSV (xung tay nằm ngoài log); giữ trong tập giá trị cho Phase 4 |

Số hàng: `joystick_log` 4, `block_probe_log` 10, `block2_log` 10, `quest_nav_log` 11, `quest2_log` 3, `lucia_nav_log` 8, `focus_probe_log` 2; tổng 48 (44 không tính `joystick_log`, khớp tiêu chí "44 xung thật trong 6 CSV" của `plan.md`). Mọi hàng có đủ ảnh pre/post.

Ghi chú: hàng 1 của `block_probe_log` có `note`: xung đã gửi trước khi script lỗi, số đo tính lại offline. Cột `h`, `b`, `phi`... giữ nguyên nghĩa của prototype (xem `plans/reports/prototype-261203-minimap-navigator.md`).

## Ảnh toàn khung (`frames/`)

"Đã nhìn": đã xem bằng mắt toàn khung (có/không). Thời điểm là giờ ICT, lấy từ mtime tệp nguồn hoặc tên tệp; chỉ mang tính tham khảo (mtime có thể là thời điểm sao chép).

| Tệp | Nhân vật | Màn / ghi chú nhận dạng | Nguồn (tương đối repo) | Thời điểm | Đã nhìn | Kích thước |
|---|---|---|---|---|---|---|
| `L01_world_normal_before_open.png` | Lucia | World thường (tracker `和比利交谈` (Talk to Billy)), chưa mở Knock Knock; nút `...` ở ~(1417,901) | `.od-test/nav_proto/evidence_lucia/start.png` | 17:25 (mtime tệp) | Có | 1.0 MB |
| `L02_contacts_card_lucia_todo.png` | Lucia | Danh bạ, thẻ `特供食谱` (Special-supply recipe) `[待办]` (To-do); danh sách bên trái: Lucia `[待办]` (To-do), Nangong Yu `[已办]` (Done), Ben `[已办]` (Done); nút `开始邀约同行` (Start inviting companion) | `.od-test/nav_proto/evidence_lucia/contacts.png` | 17:26 (mtime tệp) | Có | 1.4 MB |
| `L03_invite_confirm_box_lucia.png` | Lucia | Hộp xác nhận `是否向卢西娅·艾洛温发出邀约同行？` (Send companion invitation to Lucia Alowen?) với `取消` (Cancel) / `确认` (Confirm) | `.od-test/nav_proto/evidence_lucia/start_confirm.png` | 17:26 (mtime tệp) | Có | 1.0 MB |
| `L04_intertitle_arrival.png` | Lucia | Màn đen kể chuyện (intertitle) `和卢西娅在澄辉坪随便观门口见面了` (Met Lucia at the entrance of a Chenghui Ping shop), có mũi tên tiếp tục | `.od-test/nav_proto/evidence_lucia/world_arrival.png` | 17:27 (mtime tệp) | Có | 0.0 MB |
| `L05_world_hud_accompany_label_arrows.png` | Lucia | World sau intertitle: HUD `邀约同行 ACCOMPANY` (Accompany), tracker `和卢西娅在澄辉坪雕塑处见面` (Meet Lucia at the Chenghui Ping sculpture), nhãn `◀卢西娅▶` (Lucia with arrows) có mũi tên | `.od-test/nav_proto/evidence_lucia/trans01.png` | 17:27 (mtime tệp) | Có | 1.8 MB |
| `L06_choice_single_option_a.png` | Lucia | Hội thoại, MỘT lựa chọn duy nhất `我们大城市是这样的` (Our big city is like this) | `.od-test/nav_proto/evidence_lucia/dlg03.png` | 17:29 (mtime tệp) | Có | 1.6 MB |
| `L07_choice_single_option_b.png` | Lucia | Hội thoại, MỘT lựa chọn duy nhất `是什么?` (What is it?) | `.od-test/nav_proto/evidence_lucia/dlg06.png` | 17:30 (mtime tệp) | Có | 1.6 MB |
| `L08_choice_two_options_wait_or_recipe.png` | Lucia | Hai lựa chọn `等等!` (Wait!) / `还有「夜魔使者」专属饮品食谱!` (Still the Night Demon Envoy exclusive drink recipe!) | `.od-test/nav_proto/evidence_lucia/dlg11.png` | 18:13 (mtime tệp) | Có | 1.4 MB |
| `L09_choice_two_options_coffee_or_sugar.png` | Lucia | Hai lựa chọn `咖啡的奇特口味会非常新颖` (Coffee unusual taste would be novel) / `糖水的搭配组合会更多样` (Sweet-drink combinations more varied) | `.od-test/nav_proto/evidence_lucia/dlg15.png` | 18:15 (mtime tệp) | Có | 1.4 MB |
| `L10_world_after_dialogue_toast_ocr_only.png` | Lucia | World ở quán cà phê ngay sau cảnh nếm. OCR (`ocr/lucia/dlg22.json`) CÓ `信赖度大幅提升` (Trust greatly increased) + `Good job!` nhưng ẢNH KHÔNG HIỂN THỊ toast (đã phóng to vùng trên giữa dlg20-23: không có). Ảnh lấy muộn hơn OCR; không dùng ảnh này làm mẫu thị giác của toast | `.od-test/nav_proto/evidence_lucia/dlg22.png` | 18:23 (mtime tệp) | Có (toast không có trong ảnh) | 1.7 MB |
| `L11_world_free_companion.png` | Lucia | World, tracker `自由同行` (Free companion), HUD `邀约同行` (Accompany) vẫn còn | `.od-test/nav_proto/evidence_lucia/dlg23.png` | 18:23 (mtime tệp) | Có | 1.8 MB |
| `L12_accompany_log_panel.png` | Lucia | Panel `邀约同行 ACCOMPANY LOG` (Accompany log): toggle `代理人是否跟随` (Whether the agent follows) OFF, nút `退出同行` (Exit companion mode). Tên tệp gốc `exit_hud.png` | `.od-test/nav_proto/evidence_lucia/exit_hud.png` | 18:24 (mtime tệp) | Có | 1.7 MB |
| `L13_exit_confirm_box_lucia.png` | Lucia | Hộp xác nhận `是否结束与卢西娅·艾洛温的同行邀约？` (End the companion invitation with Lucia Alowen?) với `取消` (Cancel) / `确认` (Confirm). Tên tệp gốc `exit_button.png` | `.od-test/nav_proto/evidence_lucia/exit_button.png` | 18:25 (mtime tệp) | Có | 1.3 MB |
| `L14_loading_after_exit_confirm.png` | Lucia | Màn loading `NOW LOADING / BANGBOO N.E.T.` sau khi bấm `确认` (Confirm). Tên tệp gốc `exit_confirm.png` | `.od-test/nav_proto/evidence_lucia/exit_confirm.png` | 18:25 (mtime tệp) | Có | 0.7 MB |
| `L15_world_after_exit.png` | Lucia | World sau thoát: HUD thường (`星期一` (Monday)), không còn `邀约同行` (Accompany); tracker `还不到时候，等到凌晨吧` (Not yet, wait until dawn) | `.od-test/nav_proto/evidence_lucia/final_world.png` | 18:25 (mtime tệp) | Có | 1.0 MB |
| `N01_contacts_card_nangong_todo.png` | Nangong Yu | Danh bạ, thẻ `大富翁南宫羽` (Tycoon Nangong Yu) `[待办]` (To-do), nút `开始邀约同行` (Start inviting companion); Lucia `[待办]` (To-do), Ben `[已办]` (Done); ảnh `赴约对象` (Date partner) hai chân dung | `.od-test/evidence/ben_lumina_kk0_masked_20261203_141445.png` | 14:14:45 (theo tên tệp) | Có | 1.4 MB |
| `N02_world_after_invite_star_above_npc.png` | Nangong Yu | World ngay sau loading mời: HUD `邀约同行` (Accompany), tracker `和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square), dấu sao tím trên đầu NPC, chưa có mũi tên nhãn | `.od-test/nav_proto/fixtures/20261203_142119_172057.png` | 14:21:19 (theo tên tệp) | Có | 1.6 MB |
| `N03_world_label_with_arrows.png` | Nangong Yu | World, nhãn `▷南宫羽◁` (Nangong Yu with arrows) có mũi tên, dấu sao tím trên đầu | `.od-test/nav_proto/fixtures/20261203_142203_718439.png` | 14:22:03 (theo tên tệp) | Có | 1.6 MB |
| `N04_world_offscreen_indicator_11_9m.png` | Nangong Yu | World, NPC ngoài màn hình, chỉ báo `11.9m` cạnh chân dung | `.od-test/nav_proto/fixtures/20261203_142356_945556.png` | 14:23:56 (theo tên tệp) | Có | 1.6 MB |
| `N05_world_offscreen_indicator_15_8m.png` | Nangong Yu | World ở bến cảng, chỉ báo ngoài màn hình `15.8m` đè lên joystick | `.od-test/nav_proto/fixtures/20261203_142539_902995.png` | 14:25:39 (theo tên tệp) | Có | 1.7 MB |
| `N06_choice_two_options_partner_or_role.png` | Nangong Yu | Hai lựa chọn `合伙人?` (Partner?) / `这次我是什么角色？` (What is my role this time?). Tên tệp gốc `dlg03.png` | `.od-test/nav_proto/evidence_c/dlg03.png` | 16:56 (mtime tệp) | Có | 1.2 MB |
| `N07_choice_two_options_exchange_or_strategy.png` | Nangong Yu | Hai lựa chọn `南宫想用这个换取协助?` (Does Nangong want to use this to obtain help?) / `这也是「商业策略」的一部分?` (Is this also part of "business strategy"?). Tên tệp gốc `dlg17.png` | `.od-test/nav_proto/evidence_c/dlg17.png` | 17:00 (mtime tệp) | Có | 1.2 MB |
| `N08_choice_two_options_often_or_mind.png` | Nangong Yu | Hai lựa chọn `南宫经常做这种事？` (Does Nangong often do this?) / `千夏和爱芮不会介意吗？` (Would Qianxia and Airui mind?). Tên tệp gốc `dlg29.png` | `.od-test/nav_proto/evidence_c/dlg29.png` | 17:02 (mtime tệp) | Có | 1.2 MB |
| `N09_toast_trust_increased.png` | Nangong Yu | Toast xanh `信赖度提升` (Trust increased) + `Good job!` ở trên giữa, hội thoại vẫn tiếp. Tên tệp gốc `dlg30_choice_often.png` | `.od-test/nav_proto/evidence_c/dlg30_choice_often.png` | 17:03 (mtime tệp) | Có | 1.2 MB |
| `N10_world_after_dialogue_tracker_unchanged.png` | Nangong Yu | World ngay sau hội thoại: tracker CHƯA đổi (`和南宫羽在光映广场见面` (Meet Nangong Yu at Lumina Square)), bong bóng `「投资」可不能只看数字涨跌呢…` ("Investment" cannot be judged only by numbers...) | `.od-test/nav_proto/evidence_c/dlg38.png` | 17:05 (mtime tệp) | Có | 1.4 MB |
| `N11_world_free_companion.png` | Nangong Yu | World, tracker `自由同行` (Free companion), HUD `邀约同行` (Accompany) còn, NPC bám sát. Tên tệp gốc `exit/before.png` | `.od-test/nav_proto/evidence_c/exit/before.png` | 17:21 (mtime tệp) | Có | 1.5 MB |
| `N12_accompany_log_panel.png` | Nangong Yu | Panel `ACCOMPANY LOG` với `退出同行` (Exit companion mode). Tên tệp gốc `exit/after_exit_click.png` | `.od-test/nav_proto/evidence_c/exit/after_exit_click.png` | 17:21 (mtime tệp) | Có | 1.7 MB |
| `N13_exit_confirm_box_nangong.png` | Nangong Yu | Hộp xác nhận `是否结束与南宫羽的同行邀约？` (End the companion invitation with Nangong Yu?). Tên tệp gốc `exit/after_exit_button.png` | `.od-test/nav_proto/evidence_c/exit/after_exit_button.png` | 17:22 (mtime tệp) | Có | 1.3 MB |
| `N14_loading_after_exit_confirm.png` | Nangong Yu | Màn loading `NOW LOADING` sau khi xác nhận thoát. Tên tệp gốc `exit/final.png` | `.od-test/nav_proto/evidence_c/exit/final.png` | 17:22 (mtime tệp) | Có | 0.6 MB |
| `N15_world_after_exit.png` | Nangong Yu | World sau thoát: HUD thường, tracker `和比利交谈` (Talk to Billy), `[点击]前往任务目标` (Click to go to mission target). Tên tệp gốc `exit/final_world.png` | `.od-test/nav_proto/evidence_c/exit/final_world.png` | 17:23 (mtime tệp) | Có | 1.0 MB |

### Điều CHƯA có ảnh (ghi rõ, không bịa)

- **Nangong Yu: hộp xác nhận mời** `是否向南宫羽发出邀约同行？` (Send a companion invitation to Nangong Yu?): CHỈ có nguồn văn bản (`plans/reports/observation-261203-nangong-yu-companion-flow.md` dòng bước 2, tọa độ `开始邀约同行` (1154,769) và `确认` (1151,650)). KHÔNG có ảnh đã che. Hộp xác nhận mời của Lucia (`L03`) là mẫu thị giác duy nhất; cấu trúc hộp giống nhau chỉ là suy luận, chưa kiểm cho Nangong Yu.
- **Nangong Yu: hai lựa chọn mở đầu** (`让你久等了？` (Did I keep you waiting?) / `今天有什么计划？` (What is the plan today?) và `那就出发吧` (Then let us set off) / `乐意之至` (With pleasure)): CHỈ có nguồn văn bản trong báo cáo observation (bước hội thoại 2 và 4). KHÔNG có ảnh và KHÔNG có JSON OCR. Phase 2/6 phải ghi giới hạn replay cho phần này.
- **Nangong Yu: loading sau khi xác nhận mời** (`NOW LOADING` vào world Lumina): chỉ có văn bản; ảnh loading Nangong Yu có sẵn (`N14`) là loading sau khi THOÁT, không phải sau khi mời. Lucia: loading sau khi mời cũng chưa có ảnh riêng (chỉ có intertitle `L04`).
- **Toast Trust của Lucia**: `ocr/lucia/dlg22.json` có `信赖度大幅提升` (Trust greatly increased) nhưng không ảnh nào trong `.od-test/nav_proto/evidence_lucia/` hiển thị toast (đã phóng to vùng trên giữa dlg20–dlg23). Toast thị giác chỉ có của Nangong Yu (`N09`, `信赖度提升` (Trust increased)). Chưa có mẫu thị giác của `信赖度大幅提升` (Trust greatly increased).
- **Intertitle Lucia thứ hai** `和卢西娅一起去了咖啡铺。` (Went to the coffee shop with Lucia): `ocr/lucia/choice04_coffee.json` có chữ nhưng ảnh gốc `choice04_coffee.png` là khung đen hoàn toàn, nên không đưa vào `frames/`. Intertitle `和卢西娅一起在澄辉坪逛了好几个小时...` (Spent several hours shopping...) chỉ có trong `CHECKPOINT.md`, không có ảnh.
- **Thẻ `已过期` (Expired)**, bộ đếm `剩余邀约` (Remaining invitations) trên thẻ quest, cuộn danh bạ, `already_completed`: không có fixture (xem `TODO-next-live-session.md` của kế hoạch).
- Tên tệp gốc trong `.od-test/nav_proto/` KHÔNG luôn khớp nội dung: ví dụ `evidence_lucia/choice01.png` là câu thoại thường (không có lựa chọn), `choice04_coffee.png` là khung đen, `exit_hud.png` là panel Accompany log, `exit_confirm.png` là loading. Bảng trên đặt tên theo NỘI DUNG đã nhìn.

## Crop nhãn NPC (`focus/`)

Đã nhìn từng crop: có. Dùng cho Phase 3 `focus.label_has_arrows`.

| Tệp | Loại | Nhân vật | Nguồn |
|---|---|---|---|
| `absent_lucia_focus12.png` | KHÔNG có nhãn (nền trống) | Lucia | `.od-test/nav_proto/evidence_lucia/focus12_label.png` |
| `absent_nangong_fp1.png` | KHÔNG có nhãn (chỉ thấy chân người) | Nangong Yu | `.od-test/nav_proto/evidence_c/focus/fp1_label.png` |
| `arrows_lucia_focus14.png` | có mũi tên | Lucia | `.od-test/nav_proto/evidence_lucia/focus14_label.png` |
| `arrows_lucia_focus14_confirm.png` | có mũi tên (sau nudge nhỏ) | Lucia | `.od-test/nav_proto/evidence_lucia/focus14_confirm_label.png` |
| `arrows_lucia_trans01.png` | có mũi tên | Lucia | `.od-test/nav_proto/evidence_lucia/trans01_label_zoom.png` |
| `arrows_nangong_c2p3_post_crop.png` | có mũi tên | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/c2p3_quét góc_post.png, bbox OCR `南宫羽` (664,377,74x36) ±130/70/50 px` |
| `arrows_nangong_c2p3_zoom.png` | có mũi tên (mũi tên phải bị cắt mép) | Nangong Yu | `.od-test/nav_proto/evidence_c/watch/label_c2p3_zoom.png` |
| `arrows_nangong_fp2.png` | có mũi tên | Nangong Yu | `.od-test/nav_proto/evidence_c/focus/fp2_label.png` |
| `arrows_nangong_fp2_confirm.png` | có mũi tên | Nangong Yu | `.od-test/nav_proto/evidence_c/focus/fp2_confirm_label.png` |
| `arrows_nangong_fp2_post_crop.png` | có mũi tên | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/fp2_post.png, bbox (804,393,74x33)` |
| `plain_lucia_focus10.png` | KHÔNG mũi tên | Lucia | `.od-test/nav_proto/evidence_lucia/focus10_label_zoom.png` |
| `plain_lucia_objective_back1.png` | KHÔNG mũi tên | Lucia | `.od-test/nav_proto/evidence_lucia/objective_back1_label.png` |
| `plain_lucia_objective_back2.png` | KHÔNG mũi tên (nhãn bị che một phần) | Lucia | `.od-test/nav_proto/evidence_lucia/objective_back2_label.png` |
| `plain_nangong_c2p4_after_sweep_crop.png` | KHÔNG mũi tên | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/c2p4_F sau quét_pre_f0.png, bbox (664,378,73x34)` |
| `plain_nangong_c2p4_sweep_pre_crop.png` | KHÔNG mũi tên | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/c2p4_quét góc_pre_f0.png, bbox (665,378,73x34)` |
| `plain_nangong_interact_after1_crop.png` | KHÔNG mũi tên (sau click interact vô hiệu) | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/interact_after1.png, bbox (664,376,74x36)` |
| `plain_nangong_interact_after2_crop.png` | KHÔNG mũi tên (sau click interact vô hiệu) | Nangong Yu | `.od-test/nav_proto/sinh từ evidence_c/interact_after2.png, bbox (664,378,73x34)` |
| `plain_nangong_w00_w04_w10_zoom.jpg` | KHÔNG mũi tên (JPEG, w00/w04/w10 xếp dọc) | Nangong Yu | `.od-test/nav_proto/evidence_c/watch/label_zoom.jpg` |
| `plain_nangong_w00_zoom.png` | KHÔNG mũi tên (nhãn chữ trơn) | Nangong Yu | `.od-test/nav_proto/evidence_c/watch/label_w00_zoom.png` |

Khớp với `focus_probe_log.csv`: hàng 1 (không mũi tên, `arrows=False`), hàng 2 (có mũi tên, `arrows=True`, `left_score`/`right_score` 99/95).

## Crop minimap (`minimap/`)

Mỗi hàng của 7 CSV có hai crop `<csv>_<NN>_pre.png` và `<csv>_<NN>_post.png` (NN = số xung `n`/`pulse`, hai chữ số), cột `crop_pre`/`crop_post` trong `nav_csv/*.csv` trỏ tới chúng. Crop là vùng `(1552,153,1762,408)` (210×255) NGUYÊN KÍCH THƯỚC, chưa resize về 201×201 (Phase 3 tự resize). Ảnh nguồn của hàng là ảnh `pre`/`post` được ghi trong CSV gốc (có thể là khung con `_a0_f1`, `_a1_f0`... của cùng xung); `joystick_log` hàng 1 dùng ảnh `pre` trong `.debug/zzz_od_mcp/screenshot/` của repo OD (ngoài worktree, ảnh gốc; chỉ crop vùng minimap được lấy, không có UID).

Hai crop thêm: `extra_nangong_post_dialogue_free_no_marker.png`, `extra_nangong_dlg38_free_no_marker.png` (402×402, nguồn `evidence_c/post_dialogue_check_mm.png`, `evidence_c/dlg38_mm.png`): minimap sau hội thoại, KHÔNG còn dấu sao/marker.

Chỉ mục nguồn từng crop:

| Crop | Ảnh nguồn |
|---|---|
| `joystick_log_02_pre.png` | `<.debug/zzz_od_mcp/screenshot ngoài repo>/screenshot_20261203_152633_124464.png` |
| `joystick_log_02_post.png` | `.od-test/nav_proto/evidence_joy/pulse2_post_s0.png` |
| `joystick_log_03_pre.png` | `.od-test/nav_proto/evidence_joy/pulse3_pre_s0.png` |
| `joystick_log_03_post.png` | `<.debug/zzz_od_mcp/screenshot ngoài repo>/screenshot_20261203_152704_649404.png` |
| `joystick_log_04_pre.png` | `.od-test/nav_proto/evidence_joy/pulse4_pre_s0.png` |
| `joystick_log_04_post.png` | `.od-test/nav_proto/evidence_joy/pulse4_post_s0.png` |
| `joystick_log_05_pre.png` | `.od-test/nav_proto/evidence_joy/pulse5_pre_s0.png` |
| `joystick_log_05_post.png` | `.od-test/nav_proto/evidence_joy/pulse5_post_s0.png` |
| `block_probe_log_01_pre.png` | `.od-test/nav_proto/evidence_block/p1_chính_pre_f0.png` |
| `block_probe_log_01_post.png` | `.od-test/nav_proto/evidence_block/p1_chính_post.png` |
| `block_probe_log_02_pre.png` | `.od-test/nav_proto/evidence_block/p2_thử lại_pre_a0_f1.png` |
| `block_probe_log_02_post.png` | `.od-test/nav_proto/evidence_block/p2_thử lại_post.png` |
| `block_probe_log_03_pre.png` | `.od-test/nav_proto/evidence_block/p3_né trái_pre_a0_f1.png` |
| `block_probe_log_03_post.png` | `.od-test/nav_proto/evidence_block/p3_né trái_post.png` |
| `block_probe_log_04_pre.png` | `.od-test/nav_proto/evidence_block/p4_F_pre_a0_f1.png` |
| `block_probe_log_04_post.png` | `.od-test/nav_proto/evidence_block/p4_F_post.png` |
| `block_probe_log_05_pre.png` | `.od-test/nav_proto/evidence_block/p5_chính_pre_a2_f1.png` |
| `block_probe_log_05_post.png` | `.od-test/nav_proto/evidence_block/p5_chính_post.png` |
| `block_probe_log_06_pre.png` | `.od-test/nav_proto/evidence_block/p6_thử lại_pre_a0_f1.png` |
| `block_probe_log_06_post.png` | `.od-test/nav_proto/evidence_block/p6_thử lại_post.png` |
| `block_probe_log_07_pre.png` | `.od-test/nav_proto/evidence_block/p7_chính_pre_a0_f1.png` |
| `block_probe_log_07_post.png` | `.od-test/nav_proto/evidence_block/p7_chính_post.png` |
| `block_probe_log_08_pre.png` | `.od-test/nav_proto/evidence_block/p8_thử lại_pre_a0_f1.png` |
| `block_probe_log_08_post.png` | `.od-test/nav_proto/evidence_block/p8_thử lại_post.png` |
| `block_probe_log_09_pre.png` | `.od-test/nav_proto/evidence_block/p9_né trái_pre_a0_f1.png` |
| `block_probe_log_09_post.png` | `.od-test/nav_proto/evidence_block/p9_né trái_post.png` |
| `block_probe_log_10_pre.png` | `.od-test/nav_proto/evidence_block/p10_F_pre_a1_f1.png` |
| `block_probe_log_10_post.png` | `.od-test/nav_proto/evidence_block/p10_F_post.png` |
| `block2_log_01_pre.png` | `.od-test/nav_proto/evidence_block2/b2p1_chính_pre_a0_f2.png` |
| `block2_log_01_post.png` | `.od-test/nav_proto/evidence_block2/b2p1_chính_post.png` |
| `block2_log_02_pre.png` | `.od-test/nav_proto/evidence_block2/b2p2_thử lại chính_pre_a0_f1.png` |
| `block2_log_02_post.png` | `.od-test/nav_proto/evidence_block2/b2p2_thử lại chính_post.png` |
| `block2_log_03_pre.png` | `.od-test/nav_proto/evidence_block2/b2p3_né phải_pre_a0_f1.png` |
| `block2_log_03_post.png` | `.od-test/nav_proto/evidence_block2/b2p3_né phải_post.png` |
| `block2_log_04_pre.png` | `.od-test/nav_proto/evidence_block2/b2p4_F_pre_a0_f1.png` |
| `block2_log_04_post.png` | `.od-test/nav_proto/evidence_block2/b2p4_F_post.png` |
| `block2_log_05_pre.png` | `.od-test/nav_proto/evidence_block2/b2p5_chính_pre_a0_f1.png` |
| `block2_log_05_post.png` | `.od-test/nav_proto/evidence_block2/b2p5_chính_post.png` |
| `block2_log_06_pre.png` | `.od-test/nav_proto/evidence_block2/b2p6_chính_pre_a1_f2.png` |
| `block2_log_06_post.png` | `.od-test/nav_proto/evidence_block2/b2p6_chính_post.png` |
| `block2_log_07_pre.png` | `.od-test/nav_proto/evidence_block2/b2p7_chính_pre_a0_f1.png` |
| `block2_log_07_post.png` | `.od-test/nav_proto/evidence_block2/b2p7_chính_post.png` |
| `block2_log_08_pre.png` | `.od-test/nav_proto/evidence_block2/b2p8_né phải_pre_a0_f2.png` |
| `block2_log_08_post.png` | `.od-test/nav_proto/evidence_block2/b2p8_né phải_post.png` |
| `block2_log_09_pre.png` | `.od-test/nav_proto/evidence_block2/b2p9_F_pre_a1_f1.png` |
| `block2_log_09_post.png` | `.od-test/nav_proto/evidence_block2/b2p9_F_post.png` |
| `block2_log_10_pre.png` | `.od-test/nav_proto/evidence_block2/b2p10_chính_pre_a0_f1.png` |
| `block2_log_10_post.png` | `.od-test/nav_proto/evidence_block2/b2p10_chính_post.png` |
| `quest_nav_log_01_pre.png` | `.od-test/nav_proto/evidence_c/cp1_chính_pre_a0_f1.png` |
| `quest_nav_log_01_post.png` | `.od-test/nav_proto/evidence_c/cp1_chính_post.png` |
| `quest_nav_log_02_pre.png` | `.od-test/nav_proto/evidence_c/cp2_thử lại chính_pre_a0_f1.png` |
| `quest_nav_log_02_post.png` | `.od-test/nav_proto/evidence_c/cp2_thử lại chính_post.png` |
| `quest_nav_log_03_pre.png` | `.od-test/nav_proto/evidence_c/cp3_né phải_pre_a0_f1.png` |
| `quest_nav_log_03_post.png` | `.od-test/nav_proto/evidence_c/cp3_né phải_post.png` |
| `quest_nav_log_04_pre.png` | `.od-test/nav_proto/evidence_c/cp4_F_pre_a0_f1.png` |
| `quest_nav_log_04_post.png` | `.od-test/nav_proto/evidence_c/cp4_F_post.png` |
| `quest_nav_log_05_pre.png` | `.od-test/nav_proto/evidence_c/cp5_né phải_pre_a1_f1.png` |
| `quest_nav_log_05_post.png` | `.od-test/nav_proto/evidence_c/cp5_né phải_post.png` |
| `quest_nav_log_06_pre.png` | `.od-test/nav_proto/evidence_c/cp6_F_pre_a1_f1.png` |
| `quest_nav_log_06_post.png` | `.od-test/nav_proto/evidence_c/cp6_F_post.png` |
| `quest_nav_log_07_pre.png` | `.od-test/nav_proto/evidence_c/cp7_chính_pre_a0_f1.png` |
| `quest_nav_log_07_post.png` | `.od-test/nav_proto/evidence_c/cp7_chính_post.png` |
| `quest_nav_log_08_pre.png` | `.od-test/nav_proto/evidence_c/cp8_thử lại chính_pre_a2_f1.png` |
| `quest_nav_log_08_post.png` | `.od-test/nav_proto/evidence_c/cp8_thử lại chính_post.png` |
| `quest_nav_log_09_pre.png` | `.od-test/nav_proto/evidence_c/cp9_né phải_pre_a0_f1.png` |
| `quest_nav_log_09_post.png` | `.od-test/nav_proto/evidence_c/cp9_né phải_post.png` |
| `quest_nav_log_10_pre.png` | `.od-test/nav_proto/evidence_c/cp10_thử lại né phải_pre_a0_f1.png` |
| `quest_nav_log_10_post.png` | `.od-test/nav_proto/evidence_c/cp10_thử lại né phải_post.png` |
| `quest_nav_log_11_pre.png` | `.od-test/nav_proto/evidence_c/cp11_F_pre_a0_f1.png` |
| `quest_nav_log_11_post.png` | `.od-test/nav_proto/evidence_c/cp11_F_post.png` |
| `quest2_log_01_pre.png` | `.od-test/nav_proto/evidence_c/c2p1_chính_pre_a2_f1.png` |
| `quest2_log_01_post.png` | `.od-test/nav_proto/evidence_c/c2p1_chính_post.png` |
| `quest2_log_02_pre.png` | `.od-test/nav_proto/evidence_c/c2p2_chính_pre_a1_f1.png` |
| `quest2_log_02_post.png` | `.od-test/nav_proto/evidence_c/c2p2_chính_post.png` |
| `quest2_log_03_pre.png` | `.od-test/nav_proto/evidence_c/c2p3_quét góc_pre_a0_f1.png` |
| `quest2_log_03_post.png` | `.od-test/nav_proto/evidence_c/c2p3_quét góc_post.png` |
| `lucia_nav_log_01_pre.png` | `.od-test/nav_proto/evidence_lucia/lp1_chính_pre_a0_f2.png` |
| `lucia_nav_log_01_post.png` | `.od-test/nav_proto/evidence_lucia/lp1_chính_post.png` |
| `lucia_nav_log_02_pre.png` | `.od-test/nav_proto/evidence_lucia/lp2_chính_pre_a0_f1.png` |
| `lucia_nav_log_02_post.png` | `.od-test/nav_proto/evidence_lucia/lp2_chính_post.png` |
| `lucia_nav_log_03_pre.png` | `.od-test/nav_proto/evidence_lucia/lp3_chính_pre_a0_f1.png` |
| `lucia_nav_log_03_post.png` | `.od-test/nav_proto/evidence_lucia/lp3_chính_post.png` |
| `lucia_nav_log_04_pre.png` | `.od-test/nav_proto/evidence_lucia/lp4_thử lại chính_pre_a1_f2.png` |
| `lucia_nav_log_04_post.png` | `.od-test/nav_proto/evidence_lucia/lp4_thử lại chính_post.png` |
| `lucia_nav_log_05_pre.png` | `.od-test/nav_proto/evidence_lucia/lp5_quét góc_pre_a0_f1.png` |
| `lucia_nav_log_05_post.png` | `.od-test/nav_proto/evidence_lucia/lp5_quét góc_post.png` |
| `lucia_nav_log_06_pre.png` | `.od-test/nav_proto/evidence_lucia/lp6_F sau quét_pre_a0_f1.png` |
| `lucia_nav_log_06_post.png` | `.od-test/nav_proto/evidence_lucia/lp6_F sau quét_post.png` |
| `lucia_nav_log_07_pre.png` | `.od-test/nav_proto/evidence_lucia/lp7_chính_pre_a0_f1.png` |
| `lucia_nav_log_07_post.png` | `.od-test/nav_proto/evidence_lucia/lp7_chính_post.png` |
| `lucia_nav_log_08_pre.png` | `.od-test/nav_proto/evidence_lucia/lp8_chính_pre_a0_f1.png` |
| `lucia_nav_log_08_post.png` | `.od-test/nav_proto/evidence_lucia/lp8_chính_post.png` |
| `focus_probe_log_01_pre.png` | `.od-test/nav_proto/evidence_c/fp1_pre_a0_f2.png` |
| `focus_probe_log_01_post.png` | `.od-test/nav_proto/evidence_c/fp1_post.png` |
| `focus_probe_log_02_pre.png` | `.od-test/nav_proto/evidence_c/fp2_pre_a0_f1.png` |
| `focus_probe_log_02_post.png` | `.od-test/nav_proto/evidence_c/fp2_post.png` |

## JSON OCR (`ocr/`)

Lược đồ: `{"ocr_texts": [{text,x,y,width,height}], "screens": [{screen_name,is_precise,areas:[...]}], "source": <tệp gốc>}`. Tọa độ trong hệ 1920×1080. `ocr/lucia/*.json`: mọi `*_analyze.json` không phải khung `pre/post` của xung điều hướng trong `evidence_lucia/` (mời, intertitle, `dlg01..24`, `choice*`, `interact01`, `trans01`, `world_arrival`...). `ocr/nangong/*.json`: tương tự từ `evidence_c/` (hội thoại `dlg01..38`, `free01`, `interact_after*`, `post_dialogue_check`, `fp*`), `exit_*.json` từ `evidence_c/exit/`, `watch_*.json` từ `evidence_c/watch/`, và `contacts_card_kk0.json` từ `.od-test/evidence/ben_lumina_kk0_ocr_filtered_20261203_141445.json` (thẻ Nangong Yu). `dialogue_log_lucia.jsonl` (22 dòng) và `dialogue_log_nangong.jsonl` (30 dòng): nguồn `dialogue_log.jsonl` đã lọc.

Quan hệ OCR ↔ ảnh: tên JSON KHÔNG luôn đi cùng đúng ảnh cùng tên (ảnh có thể được chụp muộn hơn OCR, ví dụ `dlg22` của Lucia). Khi ghép replay, coi OCR là bằng chứng chữ, ảnh là bằng chứng thị giác, và đừng giả định chúng cùng một khoảnh khắc.

| Luồng | Tệp OCR | Nguồn |
|---|---|---|
| lucia | `ocr/lucia/after_invite.json` | `.od-test/nav_proto/evidence_lucia/after_invite_analyze.json` |
| lucia | `ocr/lucia/choice01.json` | `.od-test/nav_proto/evidence_lucia/choice01_analyze.json` |
| lucia | `ocr/lucia/choice02.json` | `.od-test/nav_proto/evidence_lucia/choice02_analyze.json` |
| lucia | `ocr/lucia/choice03_recipe.json` | `.od-test/nav_proto/evidence_lucia/choice03_recipe_analyze.json` |
| lucia | `ocr/lucia/choice04_coffee.json` | `.od-test/nav_proto/evidence_lucia/choice04_coffee_analyze.json` |
| lucia | `ocr/lucia/contacts.json` | `.od-test/nav_proto/evidence_lucia/contacts_analyze.json` |
| lucia | `ocr/lucia/dlg01.json` | `.od-test/nav_proto/evidence_lucia/dlg01_analyze.json` |
| lucia | `ocr/lucia/dlg02.json` | `.od-test/nav_proto/evidence_lucia/dlg02_analyze.json` |
| lucia | `ocr/lucia/dlg03.json` | `.od-test/nav_proto/evidence_lucia/dlg03_analyze.json` |
| lucia | `ocr/lucia/dlg04.json` | `.od-test/nav_proto/evidence_lucia/dlg04_analyze.json` |
| lucia | `ocr/lucia/dlg05.json` | `.od-test/nav_proto/evidence_lucia/dlg05_analyze.json` |
| lucia | `ocr/lucia/dlg06.json` | `.od-test/nav_proto/evidence_lucia/dlg06_analyze.json` |
| lucia | `ocr/lucia/dlg07.json` | `.od-test/nav_proto/evidence_lucia/dlg07_analyze.json` |
| lucia | `ocr/lucia/dlg10.json` | `.od-test/nav_proto/evidence_lucia/dlg10_analyze.json` |
| lucia | `ocr/lucia/dlg11.json` | `.od-test/nav_proto/evidence_lucia/dlg11_analyze.json` |
| lucia | `ocr/lucia/dlg12.json` | `.od-test/nav_proto/evidence_lucia/dlg12_analyze.json` |
| lucia | `ocr/lucia/dlg13.json` | `.od-test/nav_proto/evidence_lucia/dlg13_analyze.json` |
| lucia | `ocr/lucia/dlg14.json` | `.od-test/nav_proto/evidence_lucia/dlg14_analyze.json` |
| lucia | `ocr/lucia/dlg15.json` | `.od-test/nav_proto/evidence_lucia/dlg15_analyze.json` |
| lucia | `ocr/lucia/dlg16.json` | `.od-test/nav_proto/evidence_lucia/dlg16_analyze.json` |
| lucia | `ocr/lucia/dlg17.json` | `.od-test/nav_proto/evidence_lucia/dlg17_analyze.json` |
| lucia | `ocr/lucia/dlg18.json` | `.od-test/nav_proto/evidence_lucia/dlg18_analyze.json` |
| lucia | `ocr/lucia/dlg19.json` | `.od-test/nav_proto/evidence_lucia/dlg19_analyze.json` |
| lucia | `ocr/lucia/dlg20.json` | `.od-test/nav_proto/evidence_lucia/dlg20_analyze.json` |
| lucia | `ocr/lucia/dlg21.json` | `.od-test/nav_proto/evidence_lucia/dlg21_analyze.json` |
| lucia | `ocr/lucia/dlg22.json` | `.od-test/nav_proto/evidence_lucia/dlg22_analyze.json` |
| lucia | `ocr/lucia/dlg23.json` | `.od-test/nav_proto/evidence_lucia/dlg23_analyze.json` |
| lucia | `ocr/lucia/dlg24.json` | `.od-test/nav_proto/evidence_lucia/dlg24_analyze.json` |
| lucia | `ocr/lucia/interact01.json` | `.od-test/nav_proto/evidence_lucia/interact01_analyze.json` |
| lucia | `ocr/lucia/start.json` | `.od-test/nav_proto/evidence_lucia/start_analyze.json` |
| lucia | `ocr/lucia/start_confirm.json` | `.od-test/nav_proto/evidence_lucia/start_confirm_analyze.json` |
| lucia | `ocr/lucia/trans01.json` | `.od-test/nav_proto/evidence_lucia/trans01_analyze.json` |
| lucia | `ocr/lucia/world_arrival.json` | `.od-test/nav_proto/evidence_lucia/world_arrival_analyze.json` |
| nangong | `ocr/nangong/dlg01.json` | `.od-test/nav_proto/evidence_c/dlg01_analyze.json` |
| nangong | `ocr/nangong/dlg02.json` | `.od-test/nav_proto/evidence_c/dlg02_analyze.json` |
| nangong | `ocr/nangong/dlg03.json` | `.od-test/nav_proto/evidence_c/dlg03_analyze.json` |
| nangong | `ocr/nangong/dlg04_choice_partner.json` | `.od-test/nav_proto/evidence_c/dlg04_choice_partner_analyze.json` |
| nangong | `ocr/nangong/dlg05.json` | `.od-test/nav_proto/evidence_c/dlg05_analyze.json` |
| nangong | `ocr/nangong/dlg06.json` | `.od-test/nav_proto/evidence_c/dlg06_analyze.json` |
| nangong | `ocr/nangong/dlg07.json` | `.od-test/nav_proto/evidence_c/dlg07_analyze.json` |
| nangong | `ocr/nangong/dlg08.json` | `.od-test/nav_proto/evidence_c/dlg08_analyze.json` |
| nangong | `ocr/nangong/dlg09.json` | `.od-test/nav_proto/evidence_c/dlg09_analyze.json` |
| nangong | `ocr/nangong/dlg10.json` | `.od-test/nav_proto/evidence_c/dlg10_analyze.json` |
| nangong | `ocr/nangong/dlg11.json` | `.od-test/nav_proto/evidence_c/dlg11_analyze.json` |
| nangong | `ocr/nangong/dlg12.json` | `.od-test/nav_proto/evidence_c/dlg12_analyze.json` |
| nangong | `ocr/nangong/dlg13.json` | `.od-test/nav_proto/evidence_c/dlg13_analyze.json` |
| nangong | `ocr/nangong/dlg14.json` | `.od-test/nav_proto/evidence_c/dlg14_analyze.json` |
| nangong | `ocr/nangong/dlg15.json` | `.od-test/nav_proto/evidence_c/dlg15_analyze.json` |
| nangong | `ocr/nangong/dlg16.json` | `.od-test/nav_proto/evidence_c/dlg16_analyze.json` |
| nangong | `ocr/nangong/dlg17.json` | `.od-test/nav_proto/evidence_c/dlg17_analyze.json` |
| nangong | `ocr/nangong/dlg18_choice_exchange.json` | `.od-test/nav_proto/evidence_c/dlg18_choice_exchange_analyze.json` |
| nangong | `ocr/nangong/dlg19.json` | `.od-test/nav_proto/evidence_c/dlg19_analyze.json` |
| nangong | `ocr/nangong/dlg20.json` | `.od-test/nav_proto/evidence_c/dlg20_analyze.json` |
| nangong | `ocr/nangong/dlg21.json` | `.od-test/nav_proto/evidence_c/dlg21_analyze.json` |
| nangong | `ocr/nangong/dlg22.json` | `.od-test/nav_proto/evidence_c/dlg22_analyze.json` |
| nangong | `ocr/nangong/dlg23.json` | `.od-test/nav_proto/evidence_c/dlg23_analyze.json` |
| nangong | `ocr/nangong/dlg24.json` | `.od-test/nav_proto/evidence_c/dlg24_analyze.json` |
| nangong | `ocr/nangong/dlg25.json` | `.od-test/nav_proto/evidence_c/dlg25_analyze.json` |
| nangong | `ocr/nangong/dlg26.json` | `.od-test/nav_proto/evidence_c/dlg26_analyze.json` |
| nangong | `ocr/nangong/dlg27.json` | `.od-test/nav_proto/evidence_c/dlg27_analyze.json` |
| nangong | `ocr/nangong/dlg28.json` | `.od-test/nav_proto/evidence_c/dlg28_analyze.json` |
| nangong | `ocr/nangong/dlg29.json` | `.od-test/nav_proto/evidence_c/dlg29_analyze.json` |
| nangong | `ocr/nangong/dlg30_choice_often.json` | `.od-test/nav_proto/evidence_c/dlg30_choice_often_analyze.json` |
| nangong | `ocr/nangong/dlg31.json` | `.od-test/nav_proto/evidence_c/dlg31_analyze.json` |
| nangong | `ocr/nangong/dlg32.json` | `.od-test/nav_proto/evidence_c/dlg32_analyze.json` |
| nangong | `ocr/nangong/dlg33.json` | `.od-test/nav_proto/evidence_c/dlg33_analyze.json` |
| nangong | `ocr/nangong/dlg34.json` | `.od-test/nav_proto/evidence_c/dlg34_analyze.json` |
| nangong | `ocr/nangong/dlg35.json` | `.od-test/nav_proto/evidence_c/dlg35_analyze.json` |
| nangong | `ocr/nangong/dlg36.json` | `.od-test/nav_proto/evidence_c/dlg36_analyze.json` |
| nangong | `ocr/nangong/dlg37.json` | `.od-test/nav_proto/evidence_c/dlg37_analyze.json` |
| nangong | `ocr/nangong/dlg38.json` | `.od-test/nav_proto/evidence_c/dlg38_analyze.json` |
| nangong | `ocr/nangong/fp2_confirm.json` | `.od-test/nav_proto/evidence_c/fp2_confirm_analyze.json` |
| nangong | `ocr/nangong/free01.json` | `.od-test/nav_proto/evidence_c/free01_analyze.json` |
| nangong | `ocr/nangong/interact_after1.json` | `.od-test/nav_proto/evidence_c/interact_after1_analyze.json` |
| nangong | `ocr/nangong/interact_after2.json` | `.od-test/nav_proto/evidence_c/interact_after2_analyze.json` |
| nangong | `ocr/nangong/manual_reset.json` | `.od-test/nav_proto/evidence_c/manual_reset_analyze.json` |
| nangong | `ocr/nangong/owner_back.json` | `.od-test/nav_proto/evidence_c/owner_back_analyze.json` |
| nangong | `ocr/nangong/post_dialogue_check.json` | `.od-test/nav_proto/evidence_c/post_dialogue_check_analyze.json` |
| nangong | `ocr/nangong/exit_after_exit_button.json` | `.od-test/nav_proto/evidence_c/exit/after_exit_button_analyze.json` |
| nangong | `ocr/nangong/exit_after_exit_click.json` | `.od-test/nav_proto/evidence_c/exit/after_exit_click_analyze.json` |
| nangong | `ocr/nangong/exit_before.json` | `.od-test/nav_proto/evidence_c/exit/before_analyze.json` |
| nangong | `ocr/nangong/exit_final.json` | `.od-test/nav_proto/evidence_c/exit/final_analyze.json` |
| nangong | `ocr/nangong/watch_w00.json` | `.od-test/nav_proto/evidence_c/watch/w00_analyze.json` |
| nangong | `ocr/nangong/watch_w01.json` | `.od-test/nav_proto/evidence_c/watch/w01_analyze.json` |
| nangong | `ocr/nangong/watch_w02.json` | `.od-test/nav_proto/evidence_c/watch/w02_analyze.json` |
| nangong | `ocr/nangong/watch_w03.json` | `.od-test/nav_proto/evidence_c/watch/w03_analyze.json` |
| nangong | `ocr/nangong/watch_w04.json` | `.od-test/nav_proto/evidence_c/watch/w04_analyze.json` |
| nangong | `ocr/nangong/watch_w05.json` | `.od-test/nav_proto/evidence_c/watch/w05_analyze.json` |
| nangong | `ocr/nangong/watch_w06.json` | `.od-test/nav_proto/evidence_c/watch/w06_analyze.json` |
| nangong | `ocr/nangong/watch_w07.json` | `.od-test/nav_proto/evidence_c/watch/w07_analyze.json` |
| nangong | `ocr/nangong/watch_w08.json` | `.od-test/nav_proto/evidence_c/watch/w08_analyze.json` |
| nangong | `ocr/nangong/watch_w09.json` | `.od-test/nav_proto/evidence_c/watch/w09_analyze.json` |
| nangong | `ocr/nangong/watch_w10.json` | `.od-test/nav_proto/evidence_c/watch/w10_analyze.json` |
| nangong | `ocr/nangong/contacts_card_kk0.json` | `.od-test/evidence/ben_lumina_kk0_ocr_filtered_20261203_141445.json` |
| lucia | `ocr/dialogue_log_lucia.jsonl` | `.od-test/nav_proto/evidence_lucia/dialogue_log.jsonl` |
| nangong | `ocr/dialogue_log_nangong.jsonl` | `.od-test/nav_proto/evidence_c/dialogue_log.jsonl` |

## Ghi chú cho các phase sau

- Kích thước thư mục `frames/` ~48 MB (PNG không mất dữ liệu, `optimize=True`); tổng `tests/fixtures/quest/` ~58 MB. Nếu cần nhẹ hơn: chọn lại tập con, hoặc chuyển sang JPEG chất lượng cao cho các khung chỉ dùng OCR (chủ dự án quyết định).
- Thẻ danh bạ (`L02`, `N01`) cho thấy ba chân dung `[待办]` (To-do) và `[已办]` (Done) cùng lúc: dùng để dựng ca `2 thẻ liên tiếp` và `already_completed` và `[已办]` (Done).

## Bổ sung Phase 3

### Crop minimap mới (25 tệp)

- `init7_142119.png`, `init7_142144.png`, `init7_142203.png`, `init7_142356.png`, `init7_142413.png`, `init7_142539.png`, `init7_142603.png`: cắt từ `.od-test/nav_proto/fixtures/2026*.png`.
- `camera_live_01.png` … `camera_live_15.png`: cắt từ `.od-test/nav_proto/evidence/live_*.png`, sắp xếp theo số ở cuối tên tệp.
- `static_initial.png` = `.od-test/nav_proto/evidence_joy/initial.png`; `static_pulse2_pre.png` = `.od-test/nav_proto/evidence_joy/pulse2_pre_s0.png`; `joy_pulse3_post_s0.png` = `.od-test/nav_proto/evidence_joy/pulse3_post_s0.png`.

Tất cả 25 crop đều cắt từ rect `(1552,153,1762,408)` ở **NGUYÊN KÍCH THƯỚC** `(210×255)` (không resize). Vùng này nằm ngoài vùng che UID `(1380,1010)-(1920,1080)`, nên crop chỉ chứa minimap, không chứa UID.

### JSON OCR mới (2 tệp)

- `ocr/lucia/lp3_pre.json`: sao chép từ `.od-test/nav_proto/evidence_lucia/lp3_chính_pre_analyze.json`; có chỉ số quãng đường `22.6m`.
- `ocr/nangong/c2p1_post.json`: sao chép từ `.od-test/nav_proto/evidence_c/c2p1_chính_post_analyze.json`; có chỉ số quãng đường `4.2m`.

Hai JSON được lọc giống các JSON OCR cũ: bỏ mục chạm vùng UID hoặc chứa UID/dãy số dài, bỏ trường đường dẫn ảnh và gợi ý vision, làm tròn `confidence` tới 4 chữ số thập phân.
