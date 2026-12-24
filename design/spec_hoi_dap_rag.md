# Hỏi đáp về đái tháo đường

Đề xuất để duyệt trước khi sửa ứng dụng.

## Mục tiêu và người dùng

Người dùng đọc câu trả lời ngắn bằng tiếng Việt và đối chiếu từng ý với đoạn gốc. Sinh viên có thể trình bày cách hệ thống tìm, xếp hạng và sử dụng tài liệu trước giảng viên.

## Luồng chính

1. Giữ khung Hỏi đáp, câu hỏi mẫu, ô nhập và các kiểm tra an toàn của `/v1/chat`. Cho phép chọn tổng hợp bằng Gemini hoặc chỉ trích xuất. Nêu rõ khi câu hỏi được gửi tới Gemini.
2. Truy xuất, xếp hạng như hiện tại. Chỉ gọi Gemini khi người dùng chọn tổng hợp, bằng chứng đủ và không có cảnh báo an toàn. Chỉ gửi câu hỏi và các đoạn được chọn kèm số thứ tự, không gửi hồ sơ đánh giá hay lịch sử bệnh nhân.
3. Gắn số nguồn ngay sau mỗi ý. Bấm số để mở đúng đoạn nguyên văn và làm nổi bật câu đối chiếu nếu xác định được vị trí trong bản gốc. Ghi rõ cách tạo câu trả lời thực tế.
4. Hiện các đoạn tìm được cạnh câu trả lời trên màn hình rộng, xếp dưới trên điện thoại. Phân biệt đoạn đã dẫn và đoạn chỉ tìm thấy. Giữ tên tài liệu, đơn vị xuất bản, năm và liên kết khi có. Cho xem toàn đoạn.
5. Cho mở vết RAG để xem số đoạn qua mỗi bước, điểm tương đồng, cách xếp hạng và các số nguồn được dẫn. Điểm tìm kiếm không phải độ tin cậy y khoa.

## Dữ liệu và xử lý lỗi

- Dùng kho Neo4j, `citations` và `trace` hiện có. Giữ ID và thứ tự từ máy chủ. Gemini không tự tạo tên nguồn, đường dẫn hoặc đoạn gốc.
- Thiếu khóa, lỗi mạng khi gọi Gemini, quá hạn, thiếu số dẫn hoặc số dẫn ngoài danh sách thì trả lời bằng trích xuất và báo lý do ngắn gọn. Kiểm tra số dẫn chỉ xác nhận nguồn tồn tại.
- Giữ thông báo hiện tại khi thiếu bằng chứng, ngoài phạm vi, khẩn cấp hoặc hỏi về dùng thuốc. Không đưa các trường hợp này qua Gemini. Nếu truy xuất lỗi, giữ câu hỏi để thử lại.

## Ngoài phạm vi

Không thay mô hình dự đoán, luật an toàn, dữ liệu huấn luyện, thuật toán xếp hạng hay giao diện đánh giá nguy cơ. Không bổ sung chẩn đoán, kê đơn hoặc lưu hội thoại.

## Kiểm tra sau khi duyệt

Kiểm thử riêng từng phần truy xuất, tổng hợp và giao diện. Kiểm tra chế độ trích xuất, các đường dự phòng, nguồn sai, câu hỏi nhạy cảm, bàn phím và màn hình hẹp. Chạy lại luồng hỏi đáp từ đầu đến cuối.
