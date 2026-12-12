---
phase: 1
title: "Cấu trúc lại .od-test và lập danh mục màn hình"
status: completed
dependencies: []
---

# Cấu trúc lại .od-test và lập danh mục màn hình

**Đầu ra** là một danh mục mà người tiếp quản có thể mở từ [README của kit](../../.od-test/README.md), nhận ra giao diện trên một frame và tra được chặng có thể tiếp tục. Phase này nghiệm thu offline, kể cả khi lời mời Ben đã hết hạn.

## Điểm xuất phát và nơi lưu

| Vị trí | Vai trò |
|---|---|
| [milestones](../../.od-test/milestones/) | Đã có 7 thư mục chặng và liên kết mẫu cho 01–04. Bổ sung đường dẫn từ mỗi chặng sang mô tả màn hình. |
| [tests/fixtures](../../tests/fixtures/) | Chứa mẫu ảnh và OCR dùng lại. Ưu tiên liên kết tới mẫu có sẵn. |
| docs/gameplay/screens/ | Tạo chỉ mục màn hình riêng của plugin. Liên kết từ [tài liệu gameplay](../../docs/gameplay/knock-knock.md) và tái sử dụng vùng nhận diện trong [screen_info](../../docs/screen_info/). |
| .od-test/evidence/ và .od-test/profile/ | Chứa trace, checkpoint, lịch sử và bằng chứng theo lượt. Các đường dẫn đang được tham chiếu phải tiếp tục đọc được. |

## Công việc

- [x] Kiểm kê capture cũ theo trạng thái nhìn thấy. Ghi nguồn frame và chỗ đang tham chiếu trong fixture, checkpoint, handoff, frame_ref hoặc evidence_ref. Phân loại thành mẫu đại diện, bằng chứng còn cần giữ, ảnh trùng có thể dọn và ảnh chưa xác định. Việc xóa ảnh hoặc reset profile cần quyết định riêng.
- [x] Lập danh mục theo màn hình và trạng thái con. Mỗi mục ghi mục đích, dấu hiệu UI cố định, vùng chữ thay đổi, hành động hợp lệ, dấu hiệu sau hành động, chặng liên quan và fixture đại diện. Chỉ ghi dấu hiệu đã quan sát. Ghi cụ thể frame cần thu thêm khi bằng chứng còn thiếu.
- [x] Đối với ba chặng đầu, liên kết mẫu tối thiểu để phân biệt Contacts, DM chọn địa điểm và thẻ chọn buổi/xác nhận. Với các chặng sau, mô tả điểm bàn giao từ lịch, map và điểm đến, tương tác, thoại và kết thúc. Cùng một màn hình có thể phục vụ nhiều chặng. Ví dụ, thấy world sau dịch chuyển vẫn cần dấu tương tác với Ben mới xác nhận chặng gặp mặt.
- [x] Sửa phát biểu cũ về thiếu ảnh trong tài liệu gameplay theo kết quả kiểm kê. Ghi cách bổ sung một capture mới vào trace phiên, sau đó chọn mẫu đại diện cho danh mục khi đã xác minh. Giữ ảnh kiểm thử cho các trạng thái dễ nhầm.

## Nghiệm thu và bàn giao

1. Từ README của kit, tra được từng chặng 01–07, màn hình tương ứng, mẫu thật hiện có hoặc lý do thiếu. Kiểm tra đường dẫn Markdown và symlink ở cả hai đầu.
2. Dùng riêng fixture lịch của 猫与狗与邦布与熊 để tra được màn hình Lịch, nhân vật Ben và trạng thái khác nhiệm vụ mục tiêu. Kết quả tra cứu chỉ rõ vì sao chưa thể đi tới điểm hẹn của 唱针和鱼子酱罐头.
3. Đối chiếu số capture kiểm kê với số file nguồn. Xác minh các tham chiếu lịch sử trước và sau tổ chức lại. Bàn giao danh sách mẫu có thể dùng ngay cho phase 2 và danh sách bằng chứng còn thiếu cho phase 2–4. Nếu liên kết hỏng, sửa chỉ mục trước khi chuyển phase.
4. Chạy thử quy trình [tiếp quản và record](../../.od-test/README.md#接手一次调查) trên một ca cũ. Người tiếp quản phân biệt được bằng chứng nhận diện buổi sáng đã chọn với bằng chứng OD đã chọn buổi. Dùng chuẩn zzz-od-dev-screen-onboarding cho trạng thái con và ảnh đại diện, dùng zzz-od-dev-gameplay-onboarding cho điều kiện chuyển chặng và liên kết hai chiều.

## Checkpoint

- **Kiểm kê.** Đã xem 198 capture nguồn và 12 PNG fixture, ghi 13 cặp trùng byte và các đường dẫn lịch sử trong [bảng kiểm kê](../reports/inventory-261202-2215-od-test-captures.md). Đã lưu baseline SHA-256 và tham chiếu tại `/tmp/knock-phase1.viMpxL/baseline.json`. Tiếp theo bổ sung danh mục và đường dẫn từ bảy chặng. Kiểm bằng cách mở mẫu đại diện và đối chiếu các trạng thái với OCR và screen_info.
- **Danh mục.** Đã tạo [chỉ mục màn hình](../../docs/gameplay/screens/README.md) và README cho bảy chặng. Các mục có ảnh/OCR đã lưu hoặc mô tả frame cần bổ sung. Tiếp theo cập nhật README kit và gameplay, rồi đi thử ca lịch khác nhiệm vụ và ca chọn buổi từ các mẫu đã liên kết.
- **Record.** Đã cập nhật [quy trình tiếp quản](../../.od-test/README.md#接手一次调查) và bỏ mô tả cũ về thiếu ảnh trong [gameplay](../../docs/gameplay/knock-knock.md#证据盘点本机只读). Tiếp theo ghi báo cáo diễn tập, chạy kiểm tra Markdown, symlink, đối chiếu baseline và kiểm thử chọn lọc trên fixture.
- **Nghiệm thu offline.** Đã kiểm tra link và anchor, 6 symlink, 210 SHA-256 và 45 tham chiếu store. Diễn tập chỉ dùng fixture Lịch cho kết quả khác nhiệm vụ và xác minh nguồn `manual_user` cho buổi sáng bằng timeline cùng route store. Ba lượt pytest chọn lọc đều qua. [Báo cáo và mẫu bàn giao](../reports/verification-261202-2215-od-test-handoff.md)
- **Tiếp quản.** Phase 1 hoàn tất tại mốc offline. Khi chủ sở hữu giao Phase 2, bắt đầu bằng ca đối chứng của chặng 04 rồi thu mẫu dương cùng một mục lịch của 唱针和鱼子酱罐头. Kiểm tra tiêu đề, Ben, đích và dữ liệu định danh trước khi chuyển sang map. [Danh sách mẫu và khoảng trống](../reports/verification-261202-2215-od-test-handoff.md#mẫu-để-bàn-giao)
