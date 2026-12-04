# Kiểm kê capture offline của .od-test

Đối chiếu ngày 2026-12-02, múi giờ Asia/Ho_Chi_Minh. Có **198 capture nguồn** (109 evidence, 47 debug, 42 novelty) và **12 PNG fixture**. Bảng ghi đúng 210 tệp, đếm theo đường dẫn. Symlink chỉ trỏ về mẫu đã đếm. Thư mục profile/notice_cache/ có một PNG banner tải về và nằm ngoài số capture.

Các trạng thái được đọc qua ảnh, sau đó đối chiếu tên tệp trong OCR fixture, test, probe, log OD hiện hành và đã xoay, checkpoint, trace và store. Cột tham chiếu ghi tệp và số dòng trước khi tổ chức lại. Với JSON một dòng, tìm theo tên ảnh hoặc dùng trường frame_ref/evidence_ref. “Giữ” bao gồm cả ảnh lặp có nguồn gốc hoặc tham chiếu riêng.

## Ảnh trùng và tham chiếu rút gọn

Có 13 cặp trùng SHA-256. Đây là các ứng viên rà soát khi dọn. Mẫu fixture có đường tra cứu riêng, còn hai ảnh novelty trùng nhau được dùng bởi hai store khác nhau. Hiện có **0 tệp đủ căn cứ để dọn**. Các lần đọc lặp trong cùng một trạng thái có thể ghi nhận animation hoặc chuyển tiếp, nên việc giống nhau khi xem ảnh thu nhỏ chưa đủ để dọn.

- [30_back_1.png](../../.od-test/evidence/30_back_1.png) và [live_hud_menu.png](../../tests/fixtures/live_hud_menu.png).
- [30_back_2.png](../../.od-test/evidence/30_back_2.png) và [live_hud_world.png](../../tests/fixtures/live_hud_world.png).
- [dm_run_p0_pre.png](../../.od-test/evidence/dm_run_p0_pre.png) và [live_ben_new_dm_opening.png](../../tests/fixtures/live_ben_new_dm_opening.png).
- [newday_p2_end.png](../../.od-test/evidence/newday_p2_end.png) và [live_ben_dm_cleanup_done.png](../../tests/fixtures/live_ben_dm_cleanup_done.png).
- [p4_03_after_learn.png](../../.od-test/evidence/p4_03_after_learn.png) và [live_ben_card_unselected_disabled.png](../../tests/fixtures/live_ben_card_unselected_disabled.png).
- [p4_06_pre_period.png](../../.od-test/evidence/p4_06_pre_period.png) và [live_ben_card_selected_enabled_b.png](../../tests/fixtures/live_ben_card_selected_enabled_b.png).
- [p4_07_after_period.png](../../.od-test/evidence/p4_07_after_period.png) và [live_ben_card_selected_enabled.png](../../tests/fixtures/live_ben_card_selected_enabled.png).
- [p4_09_after_join.png](../../.od-test/evidence/p4_09_after_join.png) và [live_ben_card_scheduled.png](../../tests/fixtures/live_ben_card_scheduled.png).
- [p4_11_schedule_view.png](../../.od-test/evidence/p4_11_schedule_view.png) và [live_hud_schedule_view.png](../../tests/fixtures/live_hud_schedule_view.png).
- [quota_p2_end.png](../../.od-test/evidence/quota_p2_end.png) và [live_contacts_quota3_p2_end.png](../../tests/fixtures/live_contacts_quota3_p2_end.png).
- [410123a0eb80.png](../../.od-test/profile/config/01/one_dragon/novelty/410123a0eb80.png) và [live_ben_dm_cleanup_pending.png](../../tests/fixtures/live_ben_dm_cleanup_pending.png).
- [a44918d73a62.png](../../.od-test/profile/config/01/one_dragon/novelty/a44918d73a62.png) và [card_db752131.png](../../.od-test/profile/config/01/one_dragon/novelty/card_db752131.png).
- [quota_81766b4a.png](../../.od-test/profile/config/01/one_dragon/novelty/quota_81766b4a.png) và [live_contacts_quota3_stop_frame.png](../../tests/fixtures/live_contacts_quota3_stop_frame.png).

- Cụm invite_once_pre_/final_/after_78ea741a.png trong checkpoint trỏ tới ba ảnh [invite_once_after_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_after_78ea741a.png), [invite_once_final_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_final_78ea741a.png), [invite_once_pre_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_pre_78ea741a.png).
- Cụm op_p1/2/3_post.png trỏ tới [op_p1_post.png](../../.od-test/evidence/op_p1_post.png), [op_p2_post.png](../../.od-test/evidence/op_p2_post.png), [op_p3_post.png](../../.od-test/evidence/op_p3_post.png).
- Log banner image cached trỏ tới [PNG thông báo](../../.od-test/profile/notice_cache/de150ddd6876161d60f81c11ae91eeca.png).
- Các cụm p4_03..p4_09*.png trong timeline trỏ tới các hàng E092–E098 bên dưới.

Các ảnh ngoài luồng được giữ với nhãn “Chưa xác định” về khả năng dùng làm fixture Trust. Trong tập trên còn thiếu capture map đến điểm hẹn, dấu tương tác với Ben, hội thoại tại chỗ và dấu kết thúc của tuyến cửa hàng đĩa.

## Evidence

| ID | Tệp nguồn | Trạng thái nhìn thấy | Vai trò | Tham chiếu cũ |
|---|---|---|---|---|
| E001 | [00_world_before.png](../../.od-test/evidence/00_world_before.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 1 |
| E002 | [01_after_open_click.png](../../.od-test/evidence/01_after_open_click.png) | DM: thẻ đồng hành khác nhân vật | Giữ | [probe.log](../../.od-test/probe.log) 3 |
| E003 | [02_contacts_tab.png](../../.od-test/evidence/02_contacts_tab.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 5 · Cùng loại màn hình với fixture Contacts ngày 27; chưa xác lập cùng frame. |
| E004 | [03_after_close.png](../../.od-test/evidence/03_after_close.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 7 |
| E005 | [04_recheck_world.png](../../.od-test/evidence/04_recheck_world.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 8 |
| E006 | [05_after_ben_smoke.png](../../.od-test/evidence/05_after_ben_smoke.png) | DM: thẻ đồng hành khác nhân vật | Giữ | [probe.log](../../.od-test/probe.log) 9 |
| E007 | [06_final_world.png](../../.od-test/evidence/06_final_world.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 11 |
| E008 | [20_resume.png](../../.od-test/evidence/20_resume.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 13 |
| E009 | [21_after_icon1.png](../../.od-test/evidence/21_after_icon1.png) | ngoài luồng: chọn nhân vật | Chưa xác định | [probe.log](../../.od-test/probe.log) 15 |
| E010 | [22_back.png](../../.od-test/evidence/22_back.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 17 |
| E011 | [23_after_tv.png](../../.od-test/evidence/23_after_tv.png) | ngoài luồng: banner trong game | Chưa xác định | [probe.log](../../.od-test/probe.log) 19 |
| E012 | [24_back_from_tv.png](../../.od-test/evidence/24_back_from_tv.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 21 |
| E013 | [25_menu.png](../../.od-test/evidence/25_menu.png) | menu | Giữ | [probe.log](../../.od-test/probe.log) 23 |
| E014 | [26_inter_knot.png](../../.od-test/evidence/26_inter_knot.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 25 |
| E015 | [27_schedule_tab.png](../../.od-test/evidence/27_schedule_tab.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 27 |
| E016 | [28_schedule_agents.png](../../.od-test/evidence/28_schedule_agents.png) | lịch: bộ lọc 代理人 trống | Đại diện | [probe.log](../../.od-test/probe.log) 29 · Mẫu bộ lọc 代理人; phạm vi trống chỉ giới hạn ở bộ lọc này. |
| E017 | [29_sched_guanjian.png](../../.od-test/evidence/29_sched_guanjian.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 35 |
| E018 | [29_sched_huodong.png](../../.od-test/evidence/29_sched_huodong.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 33 |
| E019 | [29_sched_jianwen.png](../../.od-test/evidence/29_sched_jianwen.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 31 |
| E020 | [30_back_1.png](../../.od-test/evidence/30_back_1.png) | menu | Giữ | [probe.log](../../.od-test/probe.log) 37 · [live_hud_menu_ocr.json](../../tests/fixtures/live_hud_menu_ocr.json) 2 |
| E021 | [30_back_2.png](../../.od-test/evidence/30_back_2.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 39 · [live_hud_world_ocr.json](../../tests/fixtures/live_hud_world_ocr.json) 2 |
| E022 | [40_closed.png](../../.od-test/evidence/40_closed.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 41 |
| E023 | [41_closed.png](../../.od-test/evidence/41_closed.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 43 |
| E024 | [50_ben_dm.png](../../.od-test/evidence/50_ben_dm.png) | DM: lịch sử hoặc không có REPLY | Giữ | [probe.log](../../.od-test/probe.log) 44 |
| E025 | [51_contacts_quota.png](../../.od-test/evidence/51_contacts_quota.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 46 |
| E026 | [52_closed_final.png](../../.od-test/evidence/52_closed_final.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 48 |
| E027 | [60_start.png](../../.od-test/evidence/60_start.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 49 |
| E028 | [61_contacts_after_ben_dm.png](../../.od-test/evidence/61_contacts_after_ben_dm.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 51 |
| E029 | [62_closed.png](../../.od-test/evidence/62_closed.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 53 |
| E030 | [63_expired_check.png](../../.od-test/evidence/63_expired_check.png) | DM: lịch sử hoặc không có REPLY | Giữ | [probe.log](../../.od-test/probe.log) 54 |
| E031 | [64_contacts_ben.png](../../.od-test/evidence/64_contacts_ben.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 56 |
| E032 | [65_pre.png](../../.od-test/evidence/65_pre.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 58 |
| E033 | [70_ben_card.png](../../.od-test/evidence/70_ben_card.png) | Contacts: thẻ Ben | Đại diện | [probe.log](../../.od-test/probe.log) 59 · Ảnh Ben chọn trong Contacts; probe trước cú bấm mời. |
| E034 | [71_after_invite_click.png](../../.od-test/evidence/71_after_invite_click.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 92 · [probe.log](../../.od-test/probe.log) 61 |
| E035 | [72_after_opening.png](../../.od-test/evidence/72_after_opening.png) | DM: lịch sử hoặc không có REPLY | Giữ | [probe.log](../../.od-test/probe.log) 63 |
| E036 | [73_wait_options.png](../../.od-test/evidence/73_wait_options.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 64 |
| E037 | [74_after_phrasing.png](../../.od-test/evidence/74_after_phrasing.png) | DM: REPLY địa điểm thiếu đích | Đại diện | [probe.log](../../.od-test/probe.log) 66 · Đối chiếu chữ hỏi và hai đáp án với fixture live_ben_invite_step3_destination_no_target_ocr.json; cùng trạng thái. |
| E038 | [75_quota_mid_invite.png](../../.od-test/evidence/75_quota_mid_invite.png) | DM: REPLY địa điểm thiếu đích | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 92 · [probe.log](../../.od-test/probe.log) 68 |
| E039 | [76_back_to_chat.png](../../.od-test/evidence/76_back_to_chat.png) | DM: REPLY địa điểm thiếu đích | Giữ | [probe.log](../../.od-test/probe.log) 70 |
| E040 | [77_quota_after_reopen.png](../../.od-test/evidence/77_quota_after_reopen.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 94 · [probe.log](../../.od-test/probe.log) 74 |
| E041 | [78_ben_dm_reopened.png](../../.od-test/evidence/78_ben_dm_reopened.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 76 |
| E042 | [79_current_state.png](../../.od-test/evidence/79_current_state.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 77 |
| E043 | [alt_d0_pre.png](../../.od-test/evidence/alt_d0_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 126 |
| E044 | [alt_d1_post.png](../../.od-test/evidence/alt_d1_post.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 127 |
| E045 | [ben_p0_pre.png](../../.od-test/evidence/ben_p0_pre.png) | Contacts: thẻ Ben | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 210 · [probe.log](../../.od-test/probe.log) 137 |
| E046 | [ben_p1_prerun.png](../../.od-test/evidence/ben_p1_prerun.png) | Contacts: thẻ Ben | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 210 · [probe.log](../../.od-test/probe.log) 138 |
| E047 | [ben_p2_mid.png](../../.od-test/evidence/ben_p2_mid.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 139 |
| E048 | [ben_p3_end.png](../../.od-test/evidence/ben_p3_end.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 211 · [probe.log](../../.od-test/probe.log) 140 |
| E049 | [ben_p4_after_disable.png](../../.od-test/evidence/ben_p4_after_disable.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 141 |
| E050 | [computer_use_ben_state_20261129_205520.png](../../.od-test/evidence/computer_use_ben_state_20261129_205520.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 146 |
| E051 | [contact_p0_start.png](../../.od-test/evidence/contact_p0_start.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 133 · [probe.log](../../.od-test/probe.log) 101 |
| E052 | [contact_p1_prerun.png](../../.od-test/evidence/contact_p1_prerun.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 133 · [probe.log](../../.od-test/probe.log) 102 |
| E053 | [contact_p2_end.png](../../.od-test/evidence/contact_p2_end.png) | Contacts: thẻ Ben | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 135 · [probe.log](../../.od-test/probe.log) 103 |
| E054 | [diag_p0_pre.png](../../.od-test/evidence/diag_p0_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 128 |
| E055 | [diag_p1_after_minus0.2.png](../../.od-test/evidence/diag_p1_after_minus0.2.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 129 |
| E056 | [diag_p2_pre_m4.png](../../.od-test/evidence/diag_p2_pre_m4.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 130 |
| E057 | [dm_p0_contacts.png](../../.od-test/evidence/dm_p0_contacts.png) | Contacts: thẻ Ben | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 141 · [probe.log](../../.od-test/probe.log) 104 |
| E058 | [dm_p1_chat_a.png](../../.od-test/evidence/dm_p1_chat_a.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 141 · [probe.log](../../.od-test/probe.log) 106 |
| E059 | [dm_p1_chat_b.png](../../.od-test/evidence/dm_p1_chat_b.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 141 · [probe.log](../../.od-test/probe.log) 107 |
| E060 | [dm_run_p0_pre.png](../../.od-test/evidence/dm_run_p0_pre.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 217 · [probe.log](../../.od-test/probe.log) 142 · [live_ben_new_dm_opening_ocr.json](../../tests/fixtures/live_ben_new_dm_opening_ocr.json) 2 |
| E061 | [dm_run_p1_end.png](../../.od-test/evidence/dm_run_p1_end.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 218 · [probe.log](../../.od-test/probe.log) 143 |
| E062 | [dm_settle_diag_204.png](../../.od-test/evidence/dm_settle_diag_204.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 223 · [probe.log](../../.od-test/probe.log) 145 |
| E063 | [dm_settle_passive_20261129_203130.png](../../.od-test/evidence/dm_settle_passive_20261129_203130.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 223 · [probe.log](../../.od-test/probe.log) 144 |
| E064 | [drag_p0_pre.png](../../.od-test/evidence/drag_p0_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 200 · [probe.log](../../.od-test/probe.log) 133 |
| E065 | [drag_p1_post.png](../../.od-test/evidence/drag_p1_post.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 200 · [probe.log](../../.od-test/probe.log) 134 |
| E066 | [final_p0_pre.png](../../.od-test/evidence/final_p0_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 205 · [probe.log](../../.od-test/probe.log) 135 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| E067 | [fix_p0_pre.png](../../.od-test/evidence/fix_p0_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 195 · [probe.log](../../.od-test/probe.log) 131 |
| E068 | [fix_p1_post.png](../../.od-test/evidence/fix_p1_post.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 195 · [probe.log](../../.od-test/probe.log) 132 |
| E069 | [hud_r1_boot.png](../../.od-test/evidence/hud_r1_boot.png) | ngoài luồng: màn chờ đăng nhập | Chưa xác định | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 49 · [probe.log](../../.od-test/probe.log) 90 |
| E070 | [hud_r2_passive.png](../../.od-test/evidence/hud_r2_passive.png) | ngoài luồng: màn chờ đăng nhập | Chưa xác định | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 55 · [probe.log](../../.od-test/probe.log) 91 |
| E071 | [hud_r3_passive.png](../../.od-test/evidence/hud_r3_passive.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 59 · [probe.log](../../.od-test/probe.log) 92 |
| E072 | [hud_r4_passive.png](../../.od-test/evidence/hud_r4_passive.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 59 · [probe.log](../../.od-test/probe.log) 93 |
| E073 | [hud_r5_passive.png](../../.od-test/evidence/hud_r5_passive.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 59 · [probe.log](../../.od-test/probe.log) 94 |
| E074 | [newday_p0_pre.png](../../.od-test/evidence/newday_p0_pre.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 72 · [probe.log](../../.od-test/probe.log) 95 |
| E075 | [newday_p1_start.png](../../.od-test/evidence/newday_p1_start.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 77 · [probe.log](../../.od-test/probe.log) 96 |
| E076 | [newday_p2_end.png](../../.od-test/evidence/newday_p2_end.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 79, 89 · [probe.log](../../.od-test/probe.log) 97 · [live_ben_dm_cleanup_done_ocr.json](../../tests/fixtures/live_ben_dm_cleanup_done_ocr.json) 2 |
| E077 | [once_p0_state.png](../../.od-test/evidence/once_p0_state.png) | lịch: danh sách/chi tiết | Giữ | [probe.log](../../.od-test/probe.log) 113 |
| E078 | [once_p1_back1.png](../../.od-test/evidence/once_p1_back1.png) | menu | Giữ | [probe.log](../../.od-test/probe.log) 115 |
| E079 | [once_p2_world.png](../../.od-test/evidence/once_p2_world.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 117 |
| E080 | [once_p3_world_pre.png](../../.od-test/evidence/once_p3_world_pre.png) | world | Giữ | [probe.log](../../.od-test/probe.log) 118 |
| E081 | [once_p4_kk_open.png](../../.od-test/evidence/once_p4_kk_open.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 120 |
| E082 | [once_p5_prerun.png](../../.od-test/evidence/once_p5_prerun.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 121 |
| E083 | [once_p6_end.png](../../.od-test/evidence/once_p6_end.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 173 · [probe.log](../../.od-test/probe.log) 122 |
| E084 | [op_p0_pre.png](../../.od-test/evidence/op_p0_pre.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 230 · [probe.log](../../.od-test/probe.log) 147 |
| E085 | [op_p1_post.png](../../.od-test/evidence/op_p1_post.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 148 |
| E086 | [op_p2_post.png](../../.od-test/evidence/op_p2_post.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 149 |
| E087 | [op_p3_post.png](../../.od-test/evidence/op_p3_post.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 150 |
| E088 | [owner_ben_recheck_20261129_201915.png](../../.od-test/evidence/owner_ben_recheck_20261129_201915.png) | Contacts: thẻ Ben | Giữ | [probe.log](../../.od-test/probe.log) 136 |
| E089 | [p4_00_state.png](../../.od-test/evidence/p4_00_state.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 78 |
| E090 | [p4_01_before_learn.png](../../.od-test/evidence/p4_01_before_learn.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 79 |
| E091 | [p4_02_pre_run.png](../../.od-test/evidence/p4_02_pre_run.png) | DM: REPLY chờ chọn | Giữ | [probe.log](../../.od-test/probe.log) 80 |
| E092 | [p4_03_after_learn.png](../../.od-test/evidence/p4_03_after_learn.png) | DM: thẻ chưa chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 81 · [knock-knock.md](../../docs/gameplay/knock-knock.md) 313 · [live_ben_cat_dog_bumbo_bear_card_ocr.json](../../tests/fixtures/live_ben_cat_dog_bumbo_bear_card_ocr.json) 2 |
| E093 | [p4_04_pre_period.png](../../.od-test/evidence/p4_04_pre_period.png) | DM: thẻ đã chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 82 |
| E094 | [p4_05_after_run.png](../../.od-test/evidence/p4_05_after_run.png) | DM: thẻ đã chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 83 |
| E095 | [p4_06_pre_period.png](../../.od-test/evidence/p4_06_pre_period.png) | DM: thẻ đã chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 84 |
| E096 | [p4_07_after_period.png](../../.od-test/evidence/p4_07_after_period.png) | DM: thẻ đã chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 85 · [live_ben_card_selected_ocr.json](../../tests/fixtures/live_ben_card_selected_ocr.json) 2 |
| E097 | [p4_08_pre_join.png](../../.od-test/evidence/p4_08_pre_join.png) | DM: thẻ đã chọn buổi | Giữ | [probe.log](../../.od-test/probe.log) 86 |
| E098 | [p4_09_after_join.png](../../.od-test/evidence/p4_09_after_join.png) | DM: thẻ đã vào lịch | Giữ | [probe.log](../../.od-test/probe.log) 87 · [live_ben_card_scheduled_ocr.json](../../tests/fixtures/live_ben_card_scheduled_ocr.json) 2 |
| E099 | [p4_10_pre_view.png](../../.od-test/evidence/p4_10_pre_view.png) | DM: thẻ đã vào lịch | Giữ | [probe.log](../../.od-test/probe.log) 88 |
| E100 | [p4_11_schedule_view.png](../../.od-test/evidence/p4_11_schedule_view.png) | lịch: Trust đang theo dõi | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 10, 143 · [probe.log](../../.od-test/probe.log) 89 · [live_hud_schedule_view_ocr.json](../../tests/fixtures/live_hud_schedule_view_ocr.json) 2 |
| E101 | [quota_p0_start.png](../../.od-test/evidence/quota_p0_start.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 115 · [probe.log](../../.od-test/probe.log) 98 |
| E102 | [quota_p1_prerun.png](../../.od-test/evidence/quota_p1_prerun.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 115 · [probe.log](../../.od-test/probe.log) 99 |
| E103 | [quota_p2_end.png](../../.od-test/evidence/quota_p2_end.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 117, 119, 123, 148 · [probe.log](../../.od-test/probe.log) 100 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| E104 | [sched_p0_after_owner_x.png](../../.od-test/evidence/sched_p0_after_owner_x.png) | world | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 155 · [probe.log](../../.od-test/probe.log) 108 |
| E105 | [sched_p1_menu.png](../../.od-test/evidence/sched_p1_menu.png) | menu | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 155 · [probe.log](../../.od-test/probe.log) 110 |
| E106 | [sched_p2_inter_knot.png](../../.od-test/evidence/sched_p2_inter_knot.png) | lịch: danh sách/chi tiết | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 155 · [probe.log](../../.od-test/probe.log) 112 |
| E107 | [scroll_d0_now.png](../../.od-test/evidence/scroll_d0_now.png) | Contacts: thẻ khác/danh sách | Giữ | [probe.log](../../.od-test/probe.log) 123 |
| E108 | [scroll_d1_pre.png](../../.od-test/evidence/scroll_d1_pre.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 179 · [probe.log](../../.od-test/probe.log) 124 |
| E109 | [scroll_d2_post.png](../../.od-test/evidence/scroll_d2_post.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 179 · [probe.log](../../.od-test/probe.log) 125 |

## Ảnh debug của profile

| ID | Tệp nguồn | Trạng thái nhìn thấy | Vai trò | Tham chiếu cũ |
|---|---|---|---|---|
| D001 | [KnockKnockApp_1795840881647.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840881647.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2064 |
| D002 | [KnockKnockApp_1795840883224.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840883224.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2092 |
| D003 | [KnockKnockApp_1795840884719.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840884719.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2120 |
| D004 | [KnockKnockApp_1795840886579.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840886579.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2148 |
| D005 | [KnockKnockApp_1795840888198.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840888198.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2176 |
| D006 | [KnockKnockApp_1795840890037.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840890037.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2204 |
| D007 | [KnockKnockApp_1795840891631.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840891631.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2232 |
| D008 | [KnockKnockApp_1795840893207.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840893207.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2260 |
| D009 | [KnockKnockApp_1795840895023.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840895023.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2288 |
| D010 | [KnockKnockApp_1795840896618.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840896618.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2316 |
| D011 | [KnockKnockApp_1795840898177.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840898177.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2344 |
| D012 | [KnockKnockApp_1795840899763.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840899763.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2372 |
| D013 | [KnockKnockApp_1795840901294.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840901294.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2400 |
| D014 | [KnockKnockApp_1795840902847.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840902847.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2428 |
| D015 | [KnockKnockApp_1795840904681.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840904681.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2456 |
| D016 | [KnockKnockApp_1795840906562.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840906562.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2484 |
| D017 | [KnockKnockApp_1795840908057.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840908057.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2512 |
| D018 | [KnockKnockApp_1795840909924.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840909924.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2540 |
| D019 | [KnockKnockApp_1795840911359.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840911359.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2568 |
| D020 | [KnockKnockApp_1795840912957.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840912957.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2596 |
| D021 | [KnockKnockApp_1795840914730.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840914730.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2624 |
| D022 | [KnockKnockApp_1795840916277.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840916277.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2652 |
| D023 | [KnockKnockApp_1795840917824.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840917824.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2680 |
| D024 | [KnockKnockApp_1795840919413.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840919413.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2706 |
| D025 | [KnockKnockApp_1795840920933.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840920933.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2732 |
| D026 | [KnockKnockApp_1795840922862.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840922862.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2758 |
| D027 | [KnockKnockApp_1795840924475.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840924475.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2784 |
| D028 | [KnockKnockApp_1795840926080.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840926080.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2810 |
| D029 | [KnockKnockApp_1795840927754.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840927754.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2836 |
| D030 | [KnockKnockApp_1795840929757.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840929757.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2862 |
| D031 | [KnockKnockApp_1795840931579.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840931579.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2888 |
| D032 | [KnockKnockApp_1795840933373.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840933373.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2914 |
| D033 | [KnockKnockApp_1795840935159.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840935159.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2940 |
| D034 | [KnockKnockApp_1795840936945.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840936945.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2966 |
| D035 | [KnockKnockApp_1795840938541.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840938541.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 2992 |
| D036 | [KnockKnockApp_1795840940426.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840940426.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3018 |
| D037 | [KnockKnockApp_1795840941966.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840941966.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3044 |
| D038 | [KnockKnockApp_1795840943517.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840943517.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3070 |
| D039 | [KnockKnockApp_1795840945075.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840945075.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3096 |
| D040 | [KnockKnockApp_1795840946657.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840946657.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3122 |
| D041 | [KnockKnockApp_1795840948228.png](../../.od-test/profile/.debug/images/KnockKnockApp_1795840948228.png) | DM: REPLY chờ chọn | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 3148 |
| D042 | [knock_knock_trust_ben_dm_1795830087312.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795830087312.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 852 |
| D043 | [knock_knock_trust_ben_dm_1795831495819.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795831495819.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 1016 |
| D044 | [knock_knock_trust_ben_dm_1795832066513.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795832066513.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 1262 |
| D045 | [knock_knock_trust_ben_dm_1795832330866.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795832330866.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 1509 |
| D046 | [knock_knock_trust_ben_dm_1795832836101.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795832836101.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-28](../../.od-test/profile/.log/log.txt.2026-11-28) 1842 |
| D047 | [knock_knock_trust_ben_dm_1795958502590.png](../../.od-test/profile/.debug/images/knock_knock_trust_ben_dm_1795958502590.png) | DM: lịch sử hoặc không có REPLY | Giữ | [log.txt.2026-11-29](../../.od-test/profile/.log/log.txt.2026-11-29) 1930 |

## Ảnh novelty và route của profile

| ID | Tệp nguồn | Trạng thái nhìn thấy | Vai trò | Tham chiếu cũ |
|---|---|---|---|---|
| N001 | [026ea0ebf7d2.png](../../.od-test/profile/config/01/one_dragon/novelty/026ea0ebf7d2.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 21 |
| N002 | [05084b711c41.png](../../.od-test/profile/config/01/one_dragon/novelty/05084b711c41.png) | DM: thẻ đã chọn buổi | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 9 |
| N003 | [09677cdab322.png](../../.od-test/profile/config/01/one_dragon/novelty/09677cdab322.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 24 |
| N004 | [19bfbcf702e5.png](../../.od-test/profile/config/01/one_dragon/novelty/19bfbcf702e5.png) | DM: thẻ đã chọn buổi | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 6 |
| N005 | [307c920f8c7d.png](../../.od-test/profile/config/01/one_dragon/novelty/307c920f8c7d.png) | DM: REPLY chờ chọn | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 35 |
| N006 | [37bc4679b30c.png](../../.od-test/profile/config/01/one_dragon/novelty/37bc4679b30c.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 22 |
| N007 | [38dd28e3f9aa.png](../../.od-test/profile/config/01/one_dragon/novelty/38dd28e3f9aa.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 29 |
| N008 | [3ff6cd9d7eef.png](../../.od-test/profile/config/01/one_dragon/novelty/3ff6cd9d7eef.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 19 |
| N009 | [410123a0eb80.png](../../.od-test/profile/config/01/one_dragon/novelty/410123a0eb80.png) | DM: REPLY chờ chọn | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 79, 89 · [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 16 · [live_ben_dm_cleanup_pending_ocr.json](../../tests/fixtures/live_ben_dm_cleanup_pending_ocr.json) 2 |
| N010 | [4c2c42f4cd90.png](../../.od-test/profile/config/01/one_dragon/novelty/4c2c42f4cd90.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 28 |
| N011 | [518961c72f88.png](../../.od-test/profile/config/01/one_dragon/novelty/518961c72f88.png) | DM: REPLY chờ chọn | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 33 |
| N012 | [613007ab45d6.png](../../.od-test/profile/config/01/one_dragon/novelty/613007ab45d6.png) | DM: thẻ đã vào lịch | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 13 |
| N013 | [83bec45610c9.png](../../.od-test/profile/config/01/one_dragon/novelty/83bec45610c9.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 31 |
| N014 | [905aeb2c79a2.png](../../.od-test/profile/config/01/one_dragon/novelty/905aeb2c79a2.png) | DM: thẻ đã vào lịch | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 11 |
| N015 | [a44918d73a62.png](../../.od-test/profile/config/01/one_dragon/novelty/a44918d73a62.png) | DM: thẻ đã chọn buổi | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 5 |
| N016 | [a91a02345ace.png](../../.od-test/profile/config/01/one_dragon/novelty/a91a02345ace.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 18 |
| N017 | [after_07b317ced8e0.png](../../.od-test/profile/config/01/one_dragon/novelty/after_07b317ced8e0.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N018 | [after_d0ddf666c097.png](../../.od-test/profile/config/01/one_dragon/novelty/after_d0ddf666c097.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 79 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N019 | [b20eb5a8d7aa.png](../../.od-test/profile/config/01/one_dragon/novelty/b20eb5a8d7aa.png) | DM: thẻ đã vào lịch | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 12 |
| N020 | [b26e28bbfcbb.png](../../.od-test/profile/config/01/one_dragon/novelty/b26e28bbfcbb.png) | DM: lịch sử hoặc không có REPLY | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 79, 89 · [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 17 |
| N021 | [card_14762733.png](../../.od-test/profile/config/01/one_dragon/novelty/card_14762733.png) | DM: thẻ đã chọn buổi | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N022 | [card_db752131.png](../../.od-test/profile/config/01/one_dragon/novelty/card_db752131.png) | DM: thẻ đã chọn buổi | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N023 | [contact_55234d8e.png](../../.od-test/profile/config/01/one_dragon/novelty/contact_55234d8e.png) | Contacts: thẻ Ben | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 135 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N024 | [contact_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/contact_78ea741a.png) | Contacts: thẻ Ben | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N025 | [contacts_3dd5efd0.png](../../.od-test/profile/config/01/one_dragon/novelty/contacts_3dd5efd0.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N026 | [contacts_55234d8e.png](../../.od-test/profile/config/01/one_dragon/novelty/contacts_55234d8e.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 135 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N027 | [contacts_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/contacts_78ea741a.png) | Contacts: thẻ Ben | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N028 | [contacts_9e70201a.png](../../.od-test/profile/config/01/one_dragon/novelty/contacts_9e70201a.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N029 | [contacts_b318a88d.png](../../.od-test/profile/config/01/one_dragon/novelty/contacts_b318a88d.png) | Contacts: thẻ khác/danh sách | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N030 | [debd8c7dd997.png](../../.od-test/profile/config/01/one_dragon/novelty/debd8c7dd997.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 20 |
| N031 | [e25088734200.png](../../.od-test/profile/config/01/one_dragon/novelty/e25088734200.png) | DM: REPLY chờ chọn | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 34 |
| N032 | [e7d3ad38847d.png](../../.od-test/profile/config/01/one_dragon/novelty/e7d3ad38847d.png) | lịch: Trust đang theo dõi | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 15 |
| N033 | [ea68a56e2e10.png](../../.od-test/profile/config/01/one_dragon/novelty/ea68a56e2e10.png) | Contacts: thẻ Ben | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 26 |
| N034 | [f7c10708e57c.png](../../.od-test/profile/config/01/one_dragon/novelty/f7c10708e57c.png) | DM: REPLY chờ chọn | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 1 |
| N035 | [ff4b248f54f5.png](../../.od-test/profile/config/01/one_dragon/novelty/ff4b248f54f5.png) | DM: thẻ chưa chọn buổi | Giữ | [trust_novelty.jsonl](../../.od-test/profile/config/01/one_dragon/trust_novelty.jsonl) 2 |
| N036 | [invite_once_after_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_after_78ea741a.png) | DM: REPLY chờ chọn | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N037 | [invite_once_final_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_final_78ea741a.png) | Contacts: thẻ Ben | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N038 | [invite_once_pre_78ea741a.png](../../.od-test/profile/config/01/one_dragon/novelty/invite_once_pre_78ea741a.png) | DM: lịch sử hoặc không có REPLY | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 |
| N039 | [join_after_14762733.png](../../.od-test/profile/config/01/one_dragon/novelty/join_after_14762733.png) | DM: thẻ đã vào lịch | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N040 | [period_after_db752131.png](../../.od-test/profile/config/01/one_dragon/novelty/period_after_db752131.png) | DM: thẻ đã chọn buổi | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N041 | [quota_81766b4a.png](../../.od-test/profile/config/01/one_dragon/novelty/quota_81766b4a.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 118, 119, 123, 148 · [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |
| N042 | [view_after_9c6e728f.png](../../.od-test/profile/config/01/one_dragon/novelty/view_after_9c6e728f.png) | lịch: Trust đang theo dõi | Giữ | [trust_routes.json](../../.od-test/profile/config/01/one_dragon/trust_routes.json) 1 · [trust_routes.json.pre-apply](../../.od-test/profile/trust_routes.json.pre-apply) 1 |

## PNG fixture

| ID | Tệp nguồn | Trạng thái nhìn thấy | Vai trò | Tham chiếu cũ |
|---|---|---|---|---|
| F001 | [live_ben_card_scheduled.png](../../tests/fixtures/live_ben_card_scheduled.png) | DM: thẻ đã vào lịch | Đại diện | [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 1260, 1483, 1521, 1544, 1629 |
| F002 | [live_ben_card_selected_enabled.png](../../tests/fixtures/live_ben_card_selected_enabled.png) | DM: thẻ đã chọn buổi | Đại diện | [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 668, 707, 945, 963, 964, 1117, 1155, 1194, 1208, 1210, 1222, 1628 |
| F003 | [live_ben_card_selected_enabled_b.png](../../tests/fixtures/live_ben_card_selected_enabled_b.png) | DM: thẻ đã chọn buổi | Giữ | [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 945 |
| F004 | [live_ben_card_unselected_disabled.png](../../tests/fixtures/live_ben_card_unselected_disabled.png) | DM: thẻ chưa chọn buổi | Đại diện | [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 667, 698, 937, 1034, 1195, 1223, 1226 |
| F005 | [live_ben_dm_cleanup_done.png](../../tests/fixtures/live_ben_dm_cleanup_done.png) | DM: lịch sử hoặc không có REPLY | Đại diện | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 103 · [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 1887 |
| F006 | [live_ben_dm_cleanup_pending.png](../../tests/fixtures/live_ben_dm_cleanup_pending.png) | DM: REPLY chờ chọn | Đại diện | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 103 · [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 1920, 1931 |
| F007 | [live_ben_new_dm_opening.png](../../tests/fixtures/live_ben_new_dm_opening.png) | DM: REPLY chờ chọn | Đại diện | — |
| F008 | [live_contacts_quota3_p2_end.png](../../tests/fixtures/live_contacts_quota3_p2_end.png) | Contacts: thẻ khác/danh sách | Đại diện | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 125 · [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 2229, 2261 |
| F009 | [live_contacts_quota3_stop_frame.png](../../tests/fixtures/live_contacts_quota3_stop_frame.png) | Contacts: thẻ khác/danh sách | Giữ | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 125 · [test_trust_learn_app.py](../../tests/test_trust_learn_app.py) 2229 |
| F010 | [live_hud_menu.png](../../tests/fixtures/live_hud_menu.png) | menu | Đại diện | — |
| F011 | [live_hud_schedule_view.png](../../tests/fixtures/live_hud_schedule_view.png) | lịch: Trust đang theo dõi | Đại diện | — |
| F012 | [live_hud_world.png](../../tests/fixtures/live_hud_world.png) | world | Đại diện | [CHECKPOINT_hud_clock_paused.md](../../.od-test/evidence/CHECKPOINT_hud_clock_paused.md) 32 |
