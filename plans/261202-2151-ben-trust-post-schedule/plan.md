---
title: "Ben Trust từ lịch hẹn đến kết thúc sự kiện"
description: "Tiếp tục một nhiệm vụ đã lên lịch qua dịch chuyển, gặp Ben và xác minh kết thúc."
status: pending
priority: P2
branch: knock-trust-ben
created: 2026-12-02
tags: [feature, gameplay]
---

# Ben Trust từ lịch hẹn đến kết thúc sự kiện

Điểm bàn giao là nhiệm vụ của Ben đã hiện trong lịch. Main hoặc anh đảm nhiệm việc tạo lịch hẹn. Khi lượt cũ hết hạn và nhiệm vụ biến mất, anh có thể mời Ben thủ công. Xác minh lại sự kiện của lượt mới trước khi tiếp tục.

Mục Trust của Ben đang chọn quyết định tuyến. Cuộc hẹn `猫与狗与邦布与熊` tại `光映广场 / 观景看台` là ca nghiệm thu đầu tiên theo phạm vi đã xác nhận ngày 2026-12-03. Giữ dữ liệu tuyến cửa hàng đĩa để dùng khi lịch hiện hành khớp với tuyến đó.

## Phases

| Chặng | Phụ thuộc | Bằng chứng nghiệm thu |
|---|---|---|
| [1. Cấu trúc lại .od-test và lập danh mục màn hình](phase-01-restructure-od-test.md) | Bằng chứng offline hiện có | Tra cứu từ màn hình tới chặng, thao tác và bằng chứng. Kiểm tra được các tham chiếu của capture cũ. |
| [2. Nhận lịch hiện hành](phase-02-confirmed-schedule.md) | Phase 1 | Đọc cùng mục lịch tên sự kiện, Ben và điểm hẹn. Với tuyến chưa đủ dữ liệu, ghi nhận mục đã đọc và dừng ở bước thiếu bằng chứng. |
| [3. Từ lịch đến chỗ gặp Ben](phase-03-map-to-ben.md) | Phase 2 và lịch hiện hành còn hiệu lực | Từ mục lịch mở đúng bảng của Ben trên bản đồ. Xác minh kết quả nút đi, điểm xuất hiện và tương tác với Ben. |
| [4. Hội thoại và kết thúc](phase-04-encounter-completion.md) | Phase 3 và mẫu gặp mặt | OD hoàn tất một sự kiện và ghi nhận đúng một lần, kể cả sau khởi động lại. |

## Phạm vi và kiểm chứng

- Ba chặng trước lịch chỉ cần nhận diện tối thiểu bằng mẫu đã tổ chức. [Milestones](../../.od-test/milestones/)
- Mỗi chặng sau lịch bổ sung dấu hiệu nhận diện, hành động hợp lệ, bằng chứng chuyển tiếp và một frame đại diện. Giữ trace và store hiện có tại đường dẫn cũ. [Phạm vi đã chốt](../reports/brainstorm-261202-2105-knock-knock-resume.md)
- Phân biệt fixture offline, quan sát có người hỗ trợ và một lần OD tự vận hành từ lịch đến kết thúc. Ghi rõ phần thiếu bằng chứng tại từng chặng. Live Run thực hiện khi có lịch phù hợp và quyền chạy trên GUI cô lập.

## Validation Log

Đã thu lượt Quảng trường từ mục Lịch đến banner `信赖度大幅提升` và world ổn định. Phase 3–4 đã có code cho dịch chuyển từ mục Lịch, tương tác khi đứng trước Ben, xử lý hội thoại và ghi hoàn thành. Replay dùng 42 thao tác thoại mô phỏng để kiểm tới cuối. Còn cần kiểm chứng đoạn đi bộ và một lượt plugin tự chạy. Hôm nay đã hết lượt Ben. Cuộc hẹn nhân vật khác có thể dùng để kiểm tra cơ chế dẫn đường chung. [Báo cáo live](../reports/verification-261203-1135-ben-lumina-live.md) · [Báo cáo offline](../reports/verification-261203-1322-ben-trust-phase-3-4-offline.md)
