# TODO cho lượt chạy thật sau

Mỗi lần chạy thật phải được chủ dự án đồng ý. Không phát input ngoài danh sách cho phép của kế hoạch. Chạy plugin thật = computer-use (`orca computer`) bấm Run trong GUI OD ở trang OneDragon; `zzz_od` MCP không nạp plugin bên thứ ba và chỉ dùng để chụp ảnh/OCR/đối chiếu/quan sát độc lập (`click_game`/`touch_drag` chỉ khi MCP có quyền virtual input sau khởi động lại). Mọi ảnh/log đưa vào evidence phải che UID.

## Concern cần chạy thật để có thêm thông tin

- [ ] **Fixture hộp mời Nangong Yu** — Lý do: thiếu ảnh thật cho replay. Dữ liệu/cách thu: ảnh đã che UID + OCR hộp `是否向南宫羽发出邀约同行？` (Send a companion invitation to Nangong Yu?) và hai lựa chọn mở đầu. Cần chủ dự án: chờ reset lượt, chạy/chụp lại. Xong: có fixture + test replay. Phase 1,2,5.
- [ ] **Fixture thẻ hết hạn** — Lý do: `closed_expired` đang `reserved`. Thu ảnh/OCR hàng/thẻ `已过期` (Expired) trước khi dọn. Cần chủ dự án cung cấp/chờ ca thật. Xong: đọc được tên/tiêu đề, bỏ `reserved`. Phase 2,5,6.
- [ ] **Bộ đếm lời mời** — Lý do: chưa biết bắt đầu đồng hành có đổi `剩余邀约` (Remaining invitations). Thu ảnh/OCR trước-sau. Cần đồng ý chạy thật. Xong: có kết luận bằng chứng. Phase 9.
- [ ] **Cuộn danh bạ macOS** — Lý do: `list_scroll_unverified`. Thu video/ảnh trước-sau cuộn + log helper. Cần danh sách dài hơn một màn. Xong: xác nhận hoặc giữ dừng an toàn. Phase 5,9.
- [ ] **Vòng đời `[已办]` (Done)** — Lý do: chưa biết game giữ trạng thái bao lâu. Thu ảnh danh bạ ngay sau quest và lượt sau. Xong: quyết định có cần `already_completed`. Phase 6,8,9.
- [ ] **Đóng ngang có chủ đích** — Lý do: kiểm resume `flow=quest`. Thu `quest_runs/<run_id>.jsonl`, `resume_decision`, ảnh màn. Cần chủ dự án đồng ý tắt OD ở bước an toàn. Xong: không click lặp, quyết định đúng. Phase 7,9.
- [ ] **Phase 11 sau merge main** — Lý do: ghép nối thật + log legacy. Thu test chuỗi node và `legacy_runs`. Cần chủ dự án sửa `挑选代理人` (Pick agent)/`点击邀约` (Click invite) rồi merge. Xong: một-lượt-đủ chạy được. Phase 11,9.
- [ ] **Navigator chạy liền tới NPC** — Concern: máy điều hướng đầy đủ chưa chạy tự động liền. Thu CSV từng xung: tỉ lệ đi được, retry thành công, thoát bằng quét theo góc, số xung/thời gian, sai số `h_est` vs `h`, tỉ lệ input bị bỏ. Xong: có số liệu hiệu chỉnh ngưỡng. Phase 4,9.
- [ ] **Lucia lệch tầng/cầu thang** — Concern: `level_mismatch`. Thu ảnh vị trí dừng, khoảng cách HUD, log các góc quét. Xong: biết quét góc có qua được không và ngưỡng báo đúng. Phase 4,9.
- [ ] **NPC chạy kịch bản/marker mất** — Thu thời điểm marker mất-hiện lại từ log/ảnh định kỳ. Xong: hiệu chỉnh ngưỡng chờ 10 s. Phase 4,6,9.
- [ ] **Ngưỡng thời gian chờ** — Thu timestamp loading, tracker đổi sau thoại, toast. Xong: hiệu chỉnh loading 90 s, tracker 15 s, toast 10 s. Phase 5,6,9.
- [ ] **Ảnh toast Lucia** — Lý do: hiện chỉ có OCR cho `信赖度大幅提升` (Trust greatly increased). Thu ảnh đã che UID + OCR khi toast xuất hiện. Cần chủ dự án đồng ý chạy Lucia thật. Xong: có fixture ảnh thật. Phase 2,6,9.
- [ ] **Toast Trust và ảnh hưởng đáp án** — Thu mỗi lượt có/không toast, mức `信赖度提升` (Trust increased) hay `信赖度大幅提升` (Trust greatly increased), ảnh/OCR, đáp án đã chọn. Xong: đủ dữ liệu chuẩn bị v2 khám phá nhánh. Phase 2,6,9.
- [ ] **`自由同行` (Free companion)** — Concern: chưa chắc luôn chỉ hiện sau nhiệm vụ chính xong. Thu tracker trước/sau thoại cho mọi nhân vật, đặc biệt nhân vật thứ ba. Xong: xác nhận hoặc phản ví dụ. Phase 6,9.
- [ ] **Thẻ cùng tiêu đề ngày khác** — Concern: ảnh hưởng khóa `event_id`. Thu ảnh danh bạ các ngày khác nhau. Xong: xác nhận thẻ lặp là lượt mới. Phase 2,6.
- [ ] **Thứ tự một-lượt-đủ** — Thu log legacy/quest khi ghép nối: dọn → mời → quest → xác nhận. Xong: đúng thứ tự, không click thừa. Phase 9,11.
- [ ] **Tâm joystick `(381,779)`** — Concern: có thể lệch theo lần/bố cục. Thu ảnh minimap/click hoặc log calibration trước mỗi buổi. Xong: xác nhận offset hoặc cập nhật hằng. Phase 4,9.
- [ ] **`touch_drag_hold` trong OD vs MCP `touch_drag`** — Thu số xung gửi/xung có chuyển động. Xong: biết hai đường input có tương đương và tỉ lệ input bị bỏ. Phase 4,8,9.
- [ ] **Cửa sổ `active` qua frame mới** — Thu log trạng thái cửa sổ/frame trước input. Xong: không gửi input khi OD/game mất focus. Phase 8,9.
- [ ] **Biến thể intertitle** — Thu ảnh/OCR màn đen kể chuyện theo nhân vật và chữ khác nhau. Xong: mở rộng `arrival_intertitles` có căn cứ. Phase 2,5.
- [ ] **Nhân vật mới Rina/Soukaku** — Chỉ khảo sát, không chạy tự động: Rina `丽娜` (Rina), Soukaku `苍角` (Soukaku). Thu ảnh danh bạ, tracker, đoạn hội thoại khác biệt. Xong: quyết định có thể viết hồ sơ v2. Phase 2/9/v2.
- [ ] **Độ bền OCR toast/hộp xác nhận** — Thu OCR + ảnh các lần lặp. Xong: biết cần template/fuzzy hay đủ literal. Phase 2,3,9.
- [ ] **Thời gian tổng một lượt 3 nhiệm vụ** — Thu thời gian từng trạng thái và tổng lượt. Xong: so với ngân sách 1500 s/nhiệm vụ, hiệu chỉnh timeout. Phase 6,9.
- [ ] **Dung lượng fixture 58 MB** — Thu kích thước trước/sau JPEG/thu nhỏ và kết quả OCR. Xong: giảm dung lượng mà OCR vẫn đúng. Phase 1,2.

## Dữ liệu cần theo dõi khi chạy thật để nghiệm thu

Nguồn chính: `quest_runs/<run_id>.jsonl` qua `quest/runlog.py summarize`, CSV xung navigator, ảnh mốc đã che UID.

| Chỉ số/trường | Ngưỡng/ý nghĩa nghiệm thu | Nơi ghi |
|---|---|---|
| `run_id`, `flow`, kiểu chạy | phân biệt quest-only/một-lượt-đủ | runlog + báo cáo |
| số xung/click | không vượt giới hạn; click đúng danh sách | summarize + CSV |
| tỉ lệ xung `MOVED` | đo input/joystick | CSV |
| retry thành công / input bị bỏ | hiệu chỉnh nhóm A | CSV/runlog |
| thời gian từng trạng thái | loading/tracker/toast/nav trong ngưỡng | runlog |
| `resume_decision` | không click lặp sau đóng ngang | runlog |
| `trust_seen`, mức toast | bằng chứng phụ, dữ liệu v2 | runlog + ảnh/OCR |
| đáp án đã chọn | so sánh mức Trust về sau | runlog |
| mã dừng/kết quả | đúng nhóm và không input sau C/D | runlog |
| `[待办]` (To-do)/`[已办]` (Done) cuối | tiêu chí hoàn thành | xác nhận danh bạ |
| ảnh mốc | đủ mời, focus, thoại, toast, thoát, world | `.od-test/quest_live/` |

### Mẫu báo cáo nghiệm thu live

| nhân vật | ngày/giờ | kiểu chạy | số xung | số click | thời gian từng trạng thái | mã dừng | trust_seen | mức toast | đáp án đã chọn | ảnh mốc | kết luận | bất thường |
|---|---|---|---:|---:|---|---|---|---|---|---|---|---|

Quy ước tên: `YYYYMMDD_HHMMSS_<character>_<stage>_<runid>.png` cho ảnh; `<runid>.jsonl` cho runlog; `nav_<runid>.csv` cho CSV; mọi file ảnh đều bản đã che UID.

## Concern từ Phase 2 (Dev báo, không chặn Phase 3)

- [ ] Phát hiện cửa hàng, thanh toán và chiến đấu trong `quest/guard.py` mới là heuristic OCR tối thiểu: cần bổ sung ở Phase 3/5/6 và kiểm bằng dữ liệu thật khi chạy thật (phase liên quan: 3, 5, 6, 9).
- [ ] Neo prompt trong hồ sơ JSON tạm dùng chữ đáp án: thay bằng neo thật từ ảnh/OCR khi có thêm dữ liệu (phase liên quan: 2, 9).
- [ ] Hồ sơ Nangong Yu: bước mở đầu chỉ có văn bản, chưa có ảnh đã che UID (đã có TODO ở trên; chờ lượt mời reset).
- [ ] Guard đã sửa để không chặn click `退出同行` (Exit companion mode) ở màn `EXIT_PANEL`: chỉ đòi tên nhân vật ở `EXIT_CONFIRM`. Kiểm lại khi chạy thật rằng hai màn này nhận dạng đúng (phase liên quan: 6, 9).

## Concern từ Phase 4 (Dev báo, không chặn Phase 5)

- [ ] Chọn `PLAYER_CENTER` cho hướng camera và góc tới đích dựa trên so sánh với `h_est` (lỗi trung vị 13.35° so với 11.66° ở tâm (100,100)): bằng chứng chưa phân định, kiểm lại bằng dữ liệu thật (phase liên quan: 4, 9).
- [ ] Hiệu chỉnh ngưỡng `label_zone_px`, `close_marker_px` bằng dữ liệu live (phase liên quan: 4, 9).
- [ ] Quy ước `joystick(x2, y2, move, hold)` cần khớp adapter Phase 8 và kiểm trên controller thật (phase liên quan: 8, 9).
- [ ] Replay 44 xung thật: 18 khớp, 26 lệch (đều có lý do). Trong `block_probe_log`, chuỗi quét `STILL` làm Navigator tiếp tục quét thay vì đi thẳng như thí nghiệm tay: so với hành vi thật khi chạy thật (phase liên quan: 4, 9).
- [ ] Mọi kiểm chứng điều hướng mới chỉ bằng giả lập và replay, chưa chạy game.

## Concern từ Phase 5 (Dev báo, không chặn Phase 6)

- [ ] Nangong Yu: hộp mời chỉ có OCR văn bản, loading mượn khung của luồng thoát; cần ảnh thật (phase liên quan: 5, 9).
- [ ] Tọa độ nút `...` (1417,901) so với (1425,892) chưa phân định; kiểm khi chạy thật (phase liên quan: 5, 9).
- [ ] Cuộn danh bạ chưa kiểm chứng trên macOS (`list_scroll_unverified`) (phase liên quan: 5, 9).
- [ ] `decide_confirm` có thêm tham số `full_names`; 4 mã của phase 6 (`unexpected_screen`, `unacknowledged_click`, `companion_unknown`, `progress_unreadable`) đã được Phase 5 phát: Phase 6 chỉ dùng lại, không phát thêm (phase liên quan: 6).

## Concern từ Phase 6 (Dev báo, không chặn Phase 7)

- [ ] Chưa kiểm live: `INTERACT_CLICK` (1577,803), `EXIT_HUD_XY`, toast Trust, hộp mời thật của Nangong Yu (phase liên quan: 6, 9).
- [ ] Phiên thoại thứ hai (`APPROACH_2`) của Lucia chỉ test bằng kịch bản giả; replay Nangong dùng khung hội thoại tổng hợp (phase liên quan: 6, 9).
- [ ] `quest_dry_run`/`quest_perception_probe` mới ở mức an toàn tối thiểu: hoàn thiện ở Phase 8/9 (phase liên quan: 8, 9).
- [ ] Còn lại cho Phase 7: runlog ghi-trước bọc `ports.click` (kể cả click trong `invite.py`) và resume theo intent; mã `runlog_unwritable` là mã duy nhất còn trong `PENDING_EMITTERS` (đổi nhãn sang phase 7).

## Concern từ Phase 7 (Dev báo, không chặn Phase 8)

- [ ] Tín hiệu `result` sau click (ack) là tín hiệu thô, dựa vào đổi chữ ký ảnh: cần đo lại trên game thật (phase liên quan: 7, 9).
- [ ] Dry-run và chế độ chỉ quan sát đầy đủ vẫn chưa làm (phase liên quan: 8, 9).
- [ ] `PENDING_EMITTERS` đã rỗng sau Phase 7: Phase 8 và 9 kiểm test hai chiều vẫn giữ rỗng.

## Concern từ Phase 8 (Dev báo, không chặn Phase 9)

- [ ] `pc_alt` và input thật trên PlayCover chưa kiểm: kiểm khi chạy thật (phase liên quan: 8, 9).
- [ ] `quest_character_ids` rỗng hiện nghĩa là cho phép mọi hồ sơ đóng gói: chủ dự án xác nhận mặc định này hay đổi thành danh sách tường minh (phase liên quan: 8).
- [ ] `quest_allow_imported` chưa có bộ nạp hồ sơ nhập: làm ở Phase 10 (tuỳ chọn).
- [ ] Điểm nối `转同行` mới ở mức hằng số và test mock, chưa nối thật vào luồng cũ: làm ở Phase 11 sau khi merge main.
- [ ] Phase 8 sửa `app.py`, `config.py`, `setting_flyout.py` (cờ mặc định tắt). Kiểm lại `test_trust_baseline_equiv` và so sánh diff `app.py` của Phase 8 với bản Ben cũ khi chuẩn bị commit (phase liên quan: 8, 11).

## Làm rõ từ chủ dự án 2026-12-04 (ảnh thẻ `羽毛和太阳一起落下`)

- [ ] Hai loại thẻ `[待办]` trong danh bạ: (A) thẻ luồng mời thường có chọn buổi (上午/下午/夜晚) rồi `加入日程`, sau đó thẻ chỉ còn `查看日程` (ví dụ Ben: `tests/fixtures/live_ben_card_scheduled.png`); (B) thẻ đồng hành có `赴约对象:` (hai chân dung) và nút `开始邀约同行`, bấm là đi gặp luôn, không qua `加入日程`. Bộ chạy nhiệm vụ chỉ xử lý loại B; thẻ loại A phải bỏ qua/dừng (phase liên quan: 5, 6, 9).
- [ ] Thẻ loại B có hai chân dung `赴约对象`: phải kiểm chân dung đang chọn đúng nhân vật trước khi bấm `开始邀约同行`; bổ sung nhận dạng và ảnh mẫu (phase liên quan: 5, 9).
- [ ] Nhiệm vụ `羽毛和太阳一起落下` của Nangong Yu (điểm hẹn `绮梦度假村`, `海边`) là tiêu đề mới chưa có hồ sơ. Chủ dự án: chỉ khác cách tiếp nhận, phần đi và nói chuyện giống: thêm tiêu đề/hồ sơ mới sau khi khảo sát đáp án (phase liên quan: 2, 9).
- [ ] Giả định cũ 'luồng mời cũ thiếu click xác nhận chọn nhân vật' có thể là hiểu nhầm của chủ dự án với thẻ loại B: kiểm lại trước khi làm phase 11 (phase liên quan: 11).
- [ ] Lượt mời đã tốn khi thẻ `[待办]` xuất hiện; bấm `开始邀约同行` không tốn thêm (chủ dự án xác nhận 2026-12-04).

## Kết quả perception-live lượt đo có giọng nói (2026-12-04, run `7dbd9f7d`)

- [ ] Probe chụp khoảng 2.4 s một khung; so sánh hai khung cách nhau 2.4 s khi đang đi/rẽ thì độ khớp phép đo tụt (0.06–0.24), nên nhiều khung ra `still`/`ambiguous` dù đang đi (ví dụ `WALK_STRAIGHT_1`: 8/9 `still`, dịch tối đa 6.5 px). Chưa đủ để hiệu chỉnh ngưỡng 3 px. Đo lại theo kiểu navigator thật (một xung ngắn, đo trước/sau) thay vì chụp liên tục (phase liên quan: 3, 4, 9).
- [ ] Hướng camera bám đúng khi chỉ xoay (`CAMERA_ONLY`: 135→347°, dịch minimap = 0): đọc hướng có vẻ dùng được; vẫn chưa so với hướng thật (phase liên quan: 3, 9).
- [ ] Chưa thấy dấu sao nhiệm vụ trên minimap ở lượt nào (không có nhiệm vụ đang theo dõi): đo lại khi có nhiệm vụ đồng hành (phase liên quan: 3, 9).
- [ ] Probe nên lưu ảnh minimap (che UID) mỗi vài giây để có bằng chứng nhìn được (phase liên quan: 8).
- [ ] Script `.od-test/probe_cues.sh` (giọng `say -v Linh`) dùng để đo có tín hiệu; log giờ cue ở `/tmp/probe_cues.log`.

## Kết quả chạy tay Nangong Yu `羽毛和太阳一起落下` (2026-12-04, xem `plans/reports/verification-261204-quest-runner-live.md`)

- [ ] Viết hồ sơ mới cho `羽毛和太阳一起落下` (event_id mới, card_title mới, neo tracker `和南宫羽在『绮梦度假村』见面`, bước 1 điểm hẹn lần 1, NPC tự đi (cần đi lần 2), 6 lựa chọn đã thấy, intertitle `太阳完全沉入了海中…` cần click giữa màn hình, kết thúc `自由同行`) (phase liên quan: 2, 6).
- [ ] Hộp xác nhận mời `是否向南宫羽发出邀约同行？` và nút 确认 (1149,648): đã có ảnh mẫu đã che trong `.od-test/quest_live/nangong_feather/`; chưa chép vào `tests/fixtures/quest/` (phase liên quan: 5).
- [ ] Bộ điều hướng: dấu sao mất khi gần NPC; kiểm tra vùng tương tác bằng vị trí nhãn (x khoảng 880-1120) thay vì chỉ có chữ; cột/vật cản làm kẹt xung (phase liên quan: 4, 6, 9).
- [ ] Toast Trust chưa thấy; `[已办]` và `委托已完成` thấy trên Knock Knock sau khi thoát (phase liên quan: 6, 9).
- [ ] Chạy lại bằng plugin thật sau khi có hồ sơ; chưa chạy runner thật lần nào trên game (phase liên quan: 9).

## Gap từ hồ sơ `nangong_feather_sun` (2026-12-04)

- [ ] Runner hiện nhận diện được intertitle `太阳完全沉入了海中，天边只余一抹残红。` nhờ neo trong hồ sơ, nhưng chỉ click vào mũi tên đã nhận diện; chưa có cơ chế profile-only để click giữa màn hình cho một intertitle có tên. Cần quyết định/thay đổi core trước khi chạy tự động hồ sơ này (phase liên quan: 6, 7, 9).

## Sau khi lên cấp Trust (2026-12-04, Nangong Yu `天使长的假日`)

- [ ] Bước nhận thưởng Trust: sau khi sự kiện lên cấp xong, mở Knock Knock, bấm biểu tượng mặt cười trên thẻ liên hệ (khoảng (1478,505)) mở bảng `信赖奖励`, bấm `领取` cạnh dòng `提升信赖至『亲近』可领取` (khoảng (1262,452)), xác nhận hộp `获得` bằng `确认` (khoảng (980,776)), đóng bảng bằng X (khoảng (1472,180)). Phần thưởng thật: 30 菲林 + 翎羽无瑕 + 10000 丁尼. Kết quả quan sát: dòng đó chuyển sang `已领取`; chưa có fixture, chưa viết vào plugin. Cần chỉ lấy thưởng khi dòng tương ứng ghi `可领取` và nút `领取` bật (phase liên quan: 6, 9).
- [ ] Dấu chấm than đỏ trên avatar/biểu tượng Trust của Knock Knock báo có thưởng hoặc nâng cấp chưa xem; nhận dạng được thì dùng làm tín hiệu đã lên cấp (chưa kiểm).
- [ ] Mũi tên tầng (`read_marker_elevation`) chỉ mới đọc được `up` với mục tiêu ở tầng cao; chưa dùng trong `navigator.py`. Điều hướng lên sân thượng quán cà phê (cầu thang sắt ở 光映广场) phải do người đưa tới chân cầu thang vì bộ điều hướng tự động kẹt (xem `plans/reports/nav-heading-analysis-261204.md`).
