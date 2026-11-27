# Trạng thái hoàn thiện đồ án UniAssist

Cập nhật: 27/11/2026

## Phạm vi sản phẩm đề xuất để bảo vệ

UniAssist là trợ lý học vụ cá nhân dùng RAG. Mỗi sinh viên đăng ký tài khoản, khai báo khoa/ngành/khóa, quản lý tài liệu và nguồn web của mình, theo dõi việc cần làm, rồi hỏi đáp dựa trên các nguồn đã lập chỉ mục. Câu trả lời cần có trích dẫn để người dùng mở lại trang web hoặc trang PDF gốc.

Nguồn web được quét thủ công theo yêu cầu người dùng, giới hạn cùng host và số trang. Khi quét lại, hệ thống so sánh URL trang và nội dung trích xuất để báo trang mới, trang đổi nội dung và trang đã bị gỡ. Đây là cập nhật theo thao tác người dùng, không phải dịch vụ theo dõi liên tục.

## Minh chứng đã chạy trong môi trường phát triển

| Hạng mục | Kết quả | Phạm vi |
|---|---|---|
| Frontend production build | Đạt | `npm run build` |
| Backend API tests | Đạt, 7 tests | Đăng ký, đăng nhập bắt buộc, hồ sơ, việc riêng, logout, route tự phục vụ và cập nhật website có trang mới/đổi/gỡ |
| API smoke test với 2 tài khoản | Đạt | Tài khoản B không thấy việc của A; sửa task của A bằng B trả 404; tài khoản chưa đăng nhập trả 401 |
| API OpenAPI | Đạt trong test | Có route cá nhân; không còn route admin |
| Benchmark RAG cũ | Có dữ liệu tham khảo | Retrieval và chunking trên 1 PDF, 70 câu answerable; xem báo cáo benchmark ngày 13/11/2026 |

Các kiểm tra trên xác minh luồng ứng dụng và cô lập tài khoản ở API, chưa thay thế đánh giá câu trả lời RAG hoặc thử nghiệm trên website thật.

## Việc còn phải làm để kết luận chất lượng

1. Rà soát độc lập toàn bộ nhãn trong `golden_dataset_v2_draft.csv`; đổi trạng thái thành đã duyệt chỉ sau khi reviewer thật đối chiếu tài liệu gốc.
2. Chạy answer-quality đủ bộ câu hỏi với cấu hình/corpus đã đóng băng. Reviewer chấm đúng, đủ, bám nguồn, citation và từ chối đúng; báo riêng answerable, thiếu căn cứ và ngoài phạm vi.
3. Kiểm thử nguồn trường được phép sử dụng: trang thông báo HTML, các liên kết nội bộ, PDF có văn bản, PDF scan, lỗi mạng, trang chặn robots và liên kết chuyển hướng. Lưu URL thử nghiệm, thời gian, trang trích xuất, lỗi và citation mở về nguồn.
4. Thử ma trận khoa/ngành/khóa và hai tài khoản bằng tài liệu có nhãn phạm vi. Xác nhận không truy xuất nhầm tài liệu cá nhân hoặc tài liệu không thuộc đối tượng.
5. Cho một nhóm sinh viên nhỏ hoàn thành các tác vụ chính; ghi số người, tác vụ, lỗi và phản hồi thực tế. Không tự tạo số liệu người tham gia.
6. Chụp ảnh màn hình, lưu cấu hình, phiên bản corpus/dataset và lệnh chạy để phụ lục có thể tái lập.

## Điều kiện nghiệm thu đề xuất

- Đăng ký/đăng nhập, cập nhật hồ sơ, tạo và hoàn tất việc cần làm.
- Thêm/xóa tài liệu PDF hoặc DOCX cá nhân; thêm nguồn web, xem nội dung đã lấy, quét cập nhật và đọc báo cáo thay đổi.
- Hỏi đáp có căn cứ, mở citation đúng nguồn; câu hỏi ngoài corpus được từ chối phù hợp.
- Có kiểm tra truy cập chéo giữa hai tài khoản và lọc nguồn theo đối tượng.
- Báo cáo nêu rõ corpus, bộ câu hỏi, cấu hình, chỉ số, lỗi tiêu biểu và giới hạn; không suy rộng benchmark một PDF thành chất lượng toàn trường.

## Giới hạn ghi trong báo cáo

- Website đăng nhập, nội dung chỉ render bằng JavaScript, hoặc chặn bot có thể không thu thập được.
- PDF scan chưa có OCR nên có thể không trích được chữ.
- Quét lại hiện do người dùng bấm; chưa gửi cảnh báo nền tự động.
- Benchmark hiện hữu dùng một tài liệu; kết quả là bằng chứng trên corpus đó, không phải kết luận chung cho mọi khoa/ngành.
- Golden Dataset v2 còn draft đến khi hoàn tất cross-review.

## Tài liệu kết quả hiện có

- Kế hoạch đánh giá nền tảng cá nhân: `plan_personal_platform.md`.
- Kế hoạch và benchmark RAG hiện tại: `README.md`, `results/bao_cao_tom_tat_de_nop_v2.md`.
- Biểu mẫu chấm câu trả lời: `answer_quality_review_template.csv`.
- Golden Dataset đang chờ rà soát: `golden_dataset_v2_draft.csv`.
