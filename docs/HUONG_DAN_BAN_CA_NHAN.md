# UniAssist cá nhân

Bản hiện tại bổ sung tài khoản sinh viên, hồ sơ cá nhân, tài liệu và việc cần làm riêng, lọc tài liệu theo khoa/ngành/khóa, cùng chức năng nhập một trang web công khai vào kho RAG.

## Chạy

Giữ cách chạy hiện tại trong README: cấu hình Ollama và model embedding, sau đó chạy `start.ps1` từ PowerShell. Tài khoản được tạo từ màn hình đăng nhập. Backend tự tạo `backend/data/users.db` khi khởi động; mật khẩu được lưu dưới dạng hash, còn phiên đăng nhập có thời hạn 30 ngày.

Trong **Không gian của tôi**, mỗi sinh viên tự tải PDF/DOCX hoặc nhập URL HTTPS của một trang công khai. Crawler kiểm tra `robots.txt`, đi theo liên kết cùng website tối đa 20 trang/độ sâu 2, và lấy tối đa 5 PDF liên kết (20 MB mỗi file). PDF có văn bản được trích xuất theo trang; PDF scan cần OCR trước. Nguồn được lập chỉ mục vào kho riêng ngay sau khi thêm; nếu điền khoa/ngành/khóa thì nguồn chỉ được truy xuất khi hồ sơ khớp. Có thể bấm **Cập nhật** ở nguồn để quét lại.

Sinh viên cập nhật khoa, ngành và khóa ở **Không gian của tôi**. Tài liệu, website, danh sách việc cần làm và lịch sử chat được tách riêng theo tài khoản. Mục **Tài liệu trường** hiển thị kho chung hiện có.

## Ghi chú vận hành

- Khi thêm nguồn web hoặc file, ứng dụng tự lập chỉ mục; thao tác chỉ hoàn tất sau khi index thành công.
- Khi thay metadata phạm vi của tài liệu, cập nhật chỉ mục lại để bộ lọc sử dụng nhãn mới.
- Crawler giới hạn trong cùng website; không tự chạy theo lịch và không đăng nhập vào cổng sinh viên.
- Tài khoản tự đăng ký phù hợp cho môi trường trường/lớp thử nghiệm có kiểm soát. Nếu mở dịch vụ công khai trên Internet, cần bổ sung xác minh email, giới hạn đăng nhập, HTTPS và quy trình sao lưu dữ liệu.
