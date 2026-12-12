---
title: "Knock Knock macOS cho nhân vật và nhiệm vụ mới"
description: "Nhận nhiệm vụ từ giao diện, chạy theo bằng chứng từng bước và đối soát kết quả đúng thẻ."
status: pending
priority: P1
branch: knock-trust-ben
tags: [feature, gameplay, navigation]
created: 2026-12-05
---

# Knock Knock macOS cho nhân vật và nhiệm vụ mới

**Đề xuất.** Plugin rút danh tính nhiệm vụ từ giao diện và dùng lại các bước đã kiểm chứng cho nhân vật mới. Một thẻ chưa có JSON riêng vẫn có thể đi qua những bước nhận diện chắc chắn. Khi gặp quyết định chưa đủ bằng chứng, plugin giữ khóa, xuất nháp và nhường quyền cho người chơi. Mục tiêu dài hạn là hoàn tất nhiệm vụ mới tự động; mức hỗ trợ được báo riêng cho từng họ nhiệm vụ và bằng chứng thực máy.

## Kiến trúc

1. **Quan sát và chọn.** Bộ đọc MESSAGE, lịch, bản đồ và hồ sơ liên hệ sinh ứng viên có nguồn, tên, tiêu đề, trạng thái và bằng chứng. Tracker, ảnh chân dung và vòng Trust củng cố ứng viên. Chọn từ trên xuống, kiểm lại trang chi tiết rồi khóa sự kiện cho phiên. Khóa gắn với lần xuất hiện của nhiệm vụ để phân biệt các lượt lặp. Hồ sơ đã duyệt là nguồn gợi ý tùy chọn.
2. **Vào nhiệm vụ theo thao tác khả dụng.** Nhánh B mở thẻ đồng hành đã có. Nhánh A đặt/chờ buổi hoặc mở lịch đã hẹn. Nhánh thứ ba là nhiệm vụ lên hạng tự xuất hiện và được theo dõi trong lịch. Mở từ Inter-Knot, đối chiếu đúng nhiệm vụ rồi đi qua bản đồ tới NPC. Nhánh này bỏ qua bước nhận thẻ, đặt buổi và chọn đáp án. Phase 12 đã có `TrustTaskRunner` riêng sau cờ `trust_task_enabled` mặc định tắt. Thiết kế thích nghi giữ runner này độc lập và dùng lại navigator cùng cổng input. [Phase 12](../261203-1212-companion-quest-runner/phase-12-trust-schedule-task.md) Khởi tạo lời mời mới là thao tác riêng cần người, số lượt và quyền cụ thể. Ngân sách mặc định bằng 0. Chính sách này cần đặt trước cả nhánh mời legacy.
3. **Dùng chung phần đã chạy được.** Giữ observer, guard, QuestPorts, navigator, hội thoại và runlog. Runner điều phối theo chặng có hậu điều kiện: vào world → tìm NPC → đối thoại → đọc tracker mới → chặng tiếp hoặc xác nhận kết thúc. Lặp có ngân sách thời gian và số chặng. Luồng mới không thể giả định danh sách đáp án/bước đã biết đầy đủ. Tránh biến mọi NPC thành Type B phải thoát đồng hành. Với ca Remiel cũ, giữ kiểm tra phần mở đầu, phần chính và cấu trúc bảng thoát.
4. **Lưu kết quả tách biệt.** Nhật ký giữ ý định, input và ack. Nháp sau run giữ bằng chứng để duyệt; học đáp án mặc định tắt. Bộ đối soát ghi độc lập kết thúc thao tác, hoàn thành nhiệm vụ và thay đổi Trust. Mất định danh, màn lạ hoặc trạng thái sau input không rõ đều dẫn tới chờ có giới hạn rồi dừng.

**Ví dụ mở rộng.** Hai thẻ Nangong Yu dùng chung người nói và thuật toán đi bộ; tên + tiêu đề tại nguồn quyết định thẻ nào đang chạy. Mục cùng tên trong lịch chỉ bổ sung bằng chứng cho khóa hiện tại. Với Ben ở cửa hàng đĩa, giữ cùng hợp đồng quan sát–guard–ack nhưng thay điều kiện chuyển chặng tại hàng rào; thiếu bằng chứng vượt rào thì dừng ở đó. Cả hai ca đều kiểm được ngoại tuyến trước khi xin phép thử live.

## Mức chắc chắn của các giả định

| Mức | Bằng chứng và hệ quả |
|---|---|
| Đã xác minh qua plugin | Remiel Type B đi tới pending_verify, sau đó MESSAGE hiện đúng thẻ Done. Riêng run Remiel không thấy toast Trust. Các lỗi marker đôi, hướng camera lệch 180°, OCR tách hàng và nút thoát giả đã xuất hiện trong run thật. [Báo cáo Remiel, dòng 7–37](../reports/observation-261205-remiel-plugin-live.md) |
| Đã kiểm live, Nangong Type B | Run `ee4b6701` tới NPC sau hai xung, tương tác một lần, hoàn tất hội thoại và xác nhận thoát. OCR của OD thấy cả hai mức tăng điểm, `trust_seen=True` tại free_walk. Run dừng ở khung đen với `unexpected_screen`, khóa còn ở exit. Sau reset, ảnh MESSAGE xác nhận đúng thẻ Done và nhiệm vụ đã hoàn thành. Bộ đếm về 3/3 sau reset, chưa xác định chi phí của thẻ. [Catch-up mục 2–3](../handoffs/adaptive-plan-catchup-20261206.md) |
| Đã kiểm live một phần, Trust lịch | Với nhiệm vụ Remiel tiếp theo, run `d45bd227` mở lịch từ quả cầu, qua bản đồ và tải tới world, thấy marker ở 24,4 px. Port từ chối xung joystick đầu tiên. Các bước đi bộ, tương tác, skip và nhận thưởng của plugin còn chờ kiểm live. [Catch-up mục 5–6](../handoffs/adaptive-plan-catchup-20261206.md) |
| Chỉ ngoại tuyến | `40542cd` sửa quyền joystick theo màn ở adapter thật, có test cho cả hai màn. Việc tự chốt khóa exit của Nangong thành COMPLETED khi chạy lại mới là suy luận từ mã. |
| Đã kiểm thủ công, Remiel lên hạng | Ảnh ghi nhận mục lịch, hộp skip có tên nhiệm vụ, banner lên hạng, hàng thưởng mở và popup nhận thưởng. Khung bấm xác nhận skip và thời điểm tự theo dõi không nằm trong chuỗi ảnh. [Quan sát Remiel](../reports/observation-261206-remiel-trust-typeA-live.md) |
| Đã xác minh qua thao tác thủ công | Thẻ Nangong Tycoon còn hiện trong lịch lúc đồng hành. Lucia có nhiều chặng. Ben có chuyển khu/hàng rào; nhiệm vụ lên hạng có thể đổi tracker giữa chừng. [Nangong](../reports/observation-261203-nangong-yu-companion-flow.md) · [Lucia](../reports/observation-261204-lucia-dawn-live.md) · [Ben](../reports/observation-261204-ben-record-store-live.md) |
| Đã xác minh trong mã | Hồ sơ v1 giới hạn trường/nguồn, loader đòi tiêu đề duy nhất. Runner hiện dùng prefix opening_ và danh sách bước bắt buộc. [Schema](../../knock_knock_mac/quest/profile_schema.py) · [Loader](../../knock_knock_mac/quest/profile_loader.py) · [Runner](../../knock_knock_mac/quest/runner.py) |
| Chủ dự án xác nhận | Lượt mời tạo nhiệm vụ. Nhiệm vụ ngẫu nhiên có chân dung trên bản đồ; việc chúng có xuất hiện trong lịch còn theo trí nhớ. Sau khi hoàn thành Type B trong ngày và vòng Trust đầy, nhiệm vụ lên hạng tự hiện trong lịch và được theo dõi. Knock Knock dùng để xem thưởng sau nhiệm vụ. Chủ dự án cho phép skip cốt truyện lên hạng vì skip giữ nguyên điểm Trust. Chỉ chọn đáp án khi đối thoại với NPC mới. Cách tự đo vòng đầy còn cần kiểm chứng. Nguồn: mục 5 của brief bàn giao ngày 05/12/2026. |
| Suy luận | Sao và ba chấm có thể chỉ nguồn nhiệm vụ. Mẫu tracker và thông tin ngay trên thẻ có thể đủ thay nhiều trường hồ sơ. Cần ca khác người/cùng tên và phản ví dụ trước khi dùng để hành động. |
| Chưa biết | Bộ đếm Remiel từ 3/3 xuống 2/3 dù thẻ đã có; chưa cô lập thao tác làm giảm. Thời gian Done còn hiện, nhận diện vòng đầy qua nhiều theme, tín hiệu hoàn tất nhiệm vụ bản đồ, reload OD, camera-face, blocked-memory và resume sau ngắt chủ đích cũng chưa kiểm đủ. [Việc cần thu live](../261203-1212-companion-quest-runner/TODO-next-live-session.md) |

## Lộ trình đề xuất

| Phase | Phụ thuộc | Rủi ro chính | Điều kiện qua |
|---|---|---|---|
| [1. Replay và đo](phase-01-start.md) | — | Ảnh đơn thiếu ngữ cảnh | Tái hiện quyết định và phân biệt bằng chứng thiếu |
| [2. Tìm và nhận nhiệm vụ](phase-02-discovery.md) | 1 | Nhầm thẻ, mất lượt | Khóa đúng nguồn/người/thẻ, xác minh từng hậu điều kiện |
| [3. Hội thoại và nháp](phase-03-dialogue.md) | 1, 2 | Lựa chọn không thể hoàn tác | Học tắt mặc định, ngân sách bền vững, nháp cần duyệt |
| [4. Điều hướng nhiều chặng](phase-04-navigation.md) | 1, 2 | Kẹt hoặc tương tác sai | Đúng NPC, hai lần đọc ARROWS ổn định và can_click; chuyển chặng lạ thì dừng |
| [5. Đối soát và thử live](phase-05-rollout.md) | 1–4 | Báo xong sai hoặc lặp input khi resume | Thẻ mới giữ lại có bằng chứng trước/sau; công bố rõ phần cần người giúp |

Đây là thiết kế bằng ak-plan. Người phát triển phụ trách replay và đối chiếu mã. Chủ dự án hoặc người được ủy quyền thu dữ liệu thực máy sau khi xác nhận bàn giao máy. Phiên thiết kế chỉ dùng tài liệu, báo cáo và mã nguồn đọc được. Thời lượng triển khai phụ thuộc số nhiệm vụ sẵn có để lấy mẫu.

## Câu hỏi còn mở cho chủ dự án

1. Trong lúc chưa giải thích được bộ đếm, có cho phép thử một thẻ đã có dù có thể mất một lượt? Đề xuất mặc định chỉ quan sát; nếu cho phép, khóa đúng một thẻ và tối đa một lượt.
2. Riêng khi gặp đáp án chưa biết của NPC mới, muốn luôn chuyển quyền cho người chơi hay cho phép chế độ học có giám sát ở một số thẻ? Đề xuất mặc định dừng và lưu nháp; quyền thử hết hiệu lực sau một đáp án.
3. Với Type A, chủ dự án muốn chọn buổi nào khi có nhiều ô hợp lệ, và có cho phép đổi giờ hoặc dịch chuyển để tới cuộc hẹn? Đề xuất chỉ tự tiếp tục ở buổi và địa điểm hiện tại cho tới khi có chính sách.
4. Ngoài ca lên hạng Remiel đã chọn để thử tiếp, có thể dành thẻ mới nào làm ca giữ lại và nhiệm vụ bản đồ nào để thu ảnh đầu–cuối? Cần biết người thu và thời điểm máy rảnh trước phiên thực máy.
