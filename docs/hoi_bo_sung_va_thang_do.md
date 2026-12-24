# Hỏi bổ sung và thang tham khảo

Trang kết quả giúp người dùng hiểu số đo của mình nằm ở đâu và bổ sung thông tin còn thiếu. Các lựa chọn dưới đây dựa trên phạm vi dự án và nguồn tham khảo, chưa thử nghiệm với người dùng thật.

## Thang tham khảo

API trả `measurement_scales` cho BMI và huyết áp tâm thu: giá trị, vùng, đơn vị, ghi chú phạm vi và nguồn.

- **Huyết áp:** phân loại cần cả tâm thu và tâm trương, mà dự án chỉ nhận tâm thu, nên không kết luận "bình thường".
- **BMI:** thang của Bộ Y tế (tiêu chuẩn WHO cho người châu Á: thừa cân từ 23, béo phì từ 25) áp dụng từ 20 tuổi. Người 18–19 tuổi chỉ thấy giá trị, không có vùng.
- Mỗi vùng có nhãn chữ và mở được bằng bàn phím. Giá trị ngoài miền hiển thị được ghi rõ, không sửa số đo.
- Thang không phải mục tiêu điều trị cá nhân, không phải ngưỡng của mô hình và không thay các ngưỡng cảnh báo trong [bộ luật](bo_luat.md).

## Câu hỏi bổ sung

- Giao diện hỏi từng câu một, kèm tiến độ. Triệu chứng, tiền sử và thói quen còn thiếu được gom thành ba câu chọn nhiều. Câu một đáp án tự sang câu sau; người dùng có thể bỏ qua, quay lại hoặc cập nhật kết quả bất cứ lúc nào sau câu trả lời đầu tiên.
- Trả lời xong, web gửi lại hồ sơ đã đánh giá cùng câu trả lời. API chạy lại dự đoán, luật, truy xuất và khuyến nghị; trang kết quả tính lại tại chỗ và ghi số người ước tính của lượt trước.
- "Chưa rõ" được giữ là chưa trả lời, không đổi thành "Không". Mục đã bỏ qua (`skipped_fields`) không bị hỏi lại.

## Chuỗi bằng chứng và vết xử lý

- `evidence_trail`: với mỗi yếu tố làm tăng nguy cơ mà người dùng đã khai, liệt kê các đoạn bằng chứng mà đồ thị tri thức nối với yếu tố đó. Yếu tố không có đoạn liên kết được ghi rõ.
- `trace`: tên, thời gian, kết quả và chi tiết của từng bước; bước lỗi ghi cơ chế dự phòng đã dùng.

Mã chính: [tools/patient_guidance.py](../tools/patient_guidance.py), [agents/orchestrator.py](../agents/orchestrator.py), [followup.tsx](../web/components/risk-console/followup.tsx), [scale.tsx](../web/components/risk-console/scale.tsx).

## Nguồn đối chiếu ngày 03/11/2026

- [Bộ Y tế, Quyết định 2892/QĐ-BYT (2022)](https://hoatieu.vn/phap-luat/quyet-dinh-2892-qd-byt-2022-tai-lieu-chuyen-mon-huong-dan-chan-doan-dieu-tri-benh-beo-phi-217088): bảng 4.1, các nhóm BMI cho người châu Á.
- [AHA — Understanding Blood Pressure Readings](https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings): tâm thu/tâm trương và các mốc tham khảo.
- [W3C — Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): truyền đạt thông tin bằng nhãn, không chỉ bằng màu.
