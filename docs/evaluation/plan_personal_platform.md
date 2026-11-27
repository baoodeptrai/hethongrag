# Kế hoạch đánh giá phần mở rộng UniAssist cá nhân

Giữ nguyên các benchmark retrieval, chunking và answer-quality hiện có làm mốc của bản RAG cũ. Báo cáo bản nâng cấp giữ các phần đó và thêm các đánh giá dưới đây; ghi rõ phiên bản/index/corpus dùng trong từng lần chạy.

## 1. Tài khoản và dữ liệu riêng

- Tạo ít nhất hai tài khoản độc lập; xác nhận hồ sơ, việc cần làm, lịch sử chat trên trình duyệt và tài liệu riêng của tài khoản A không xuất hiện ở tài khoản B.
- Thử truy cập/xóa ID tài liệu và việc cần làm của người kia; API phải trả 404 hoặc từ chối truy cập.
- Đảm bảo PDF riêng không xuất hiện ở danh sách/endpoint đọc PDF công khai.

## 2. Lọc tri thức theo đối tượng

- Tạo nguồn kiểm soát thuộc phạm vi toàn trường, từng khoa, ngành, khóa và tổ hợp phạm vi.
- Chạy câu hỏi giống nhau với hồ sơ sinh viên thuộc/không thuộc phạm vi; đo tỷ lệ truy xuất đúng đối tượng và số đoạn sai phạm vi.
- Báo cáo riêng các trường hợp hồ sơ thiếu khoa/ngành/khóa và tài liệu chưa có nhãn.

## 3. Website công khai

- Dùng danh sách URL được trường cho phép; ghi URL, HTTP status, robots.txt, thời gian lấy, số trang cùng host đã thăm, PDF liên kết đã đọc, độ sâu, số ký tự và kết quả indexing.
- Đo tỷ lệ lấy thành công, lỗi trích xuất, tài liệu trùng và tỷ lệ trích dẫn mở về đúng URL gốc.
- Thử URL chuyển hướng, trang không phải HTML, trang quá lớn và trang bị robots.txt chặn; thao tác bị từ chối với thông báo rõ.

## 4. Chất lượng RAG và trải nghiệm

- Chạy lại bộ answer-quality hiện hữu sau mỗi thay đổi model, chunking, retrieval hoặc prompt.
- Bổ sung câu hỏi theo từng khoa/ngành/khóa và tài liệu riêng; chấm correctness, completeness, groundedness, citation và refusal.
- Ghi thời gian phản hồi, lỗi lập chỉ mục và lỗi Ollama/Qdrant; không dùng confidence retrieval thay cho độ đúng câu trả lời.

## Bảng kết quả tối thiểu trong báo cáo

Ghi số mẫu, nguồn/corpus, cấu hình, cách chấm và ngày chạy. Báo cáo cả tổng thể lẫn từng nhóm hồ sơ; kèm ví dụ sai phạm vi, sai citation và giới hạn còn lại. Không gộp điểm của bản cũ với bản mới thành một kết quả duy nhất.
