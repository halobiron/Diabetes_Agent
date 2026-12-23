# Hỏi bổ sung, thang tham khảo và mô phỏng "nếu thay đổi"

Trang kết quả giúp người dùng hiểu số đo của mình nằm ở đâu, bổ sung thông tin còn thiếu và xem thay đổi nào làm giảm ước tính. Các lựa chọn dưới đây dựa trên phạm vi dự án và nguồn tham khảo, chưa thử nghiệm với người dùng thật.

## Thang tham khảo

API trả `measurement_scales` cho BMI và huyết áp tâm thu: giá trị, vùng, đơn vị, ghi chú phạm vi và nguồn.

- **Huyết áp:** phân loại cần cả tâm thu và tâm trương, mà dự án chỉ nhận tâm thu, nên không kết luận "bình thường".
- **BMI:** thang của CDC áp dụng từ 20 tuổi. Người 18–19 tuổi chỉ thấy giá trị, không có vùng.
- Mỗi vùng có nhãn chữ và mở được bằng bàn phím. Giá trị ngoài miền hiển thị được ghi rõ, không sửa số đo.
- Thang không phải mục tiêu điều trị cá nhân, không phải ngưỡng của mô hình và không thay các ngưỡng cảnh báo trong [bộ luật](bo_luat.md).

## Câu hỏi bổ sung

- Giao diện gom mọi mục có/không chưa trả lời theo nhóm (gia đình, tiền sử bệnh, thói quen) để trả lời trong một lượt.
- Trả lời xong, web gửi lại hồ sơ đã đánh giá cùng câu trả lời. API chạy lại dự đoán, luật, truy xuất và khuyến nghị; trang kết quả nêu xác suất, số cảnh báo và hướng xử trí trước và sau.
- "Chưa rõ" được giữ là chưa trả lời, không đổi thành "Không". Mục đã bỏ qua (`skipped_fields`) không bị hỏi lại.
- API còn trả `followup`: mục chưa trả lời làm xác suất đổi nhiều nhất, tối thiểu 2 điểm phần trăm. Trường này là `null` khi luật yêu cầu bác sĩ đánh giá vì số đo nguy hiểm. Web không dùng trường này vì đã hỏi theo nhóm.

## Nếu thay đổi thì sao

`what_if` chạy lại mô hình cho từng thay đổi (giảm 5% cân nặng, vận động, bỏ thuốc lá, huyết áp dưới 130) và cho tất cả cùng lúc.

- Chỉ mô phỏng khi người dùng đã cung cấp giá trị hiện tại. Thay đổi không làm giảm ước tính thì không hiện.
- Mỗi kịch bản kèm nguồn từ KB. Đây là liên quan thống kê, không phải hiệu quả nhân quả.
- Bị ẩn khi có số đo nguy hiểm.

## Chuỗi bằng chứng và vết xử lý

- `evidence_trail`: với mỗi yếu tố làm tăng nguy cơ mà người dùng đã khai, liệt kê các đoạn bằng chứng mà đồ thị tri thức nối với yếu tố đó. Yếu tố không có đoạn liên kết được ghi rõ.
- `trace`: tên, thời gian, kết quả và chi tiết của từng bước; bước lỗi ghi cơ chế dự phòng đã dùng.

Mã chính: [tools/patient_guidance.py](../tools/patient_guidance.py), [tools/what_if.py](../tools/what_if.py), [agents/orchestrator.py](../agents/orchestrator.py), [grouped-followup.tsx](../web/components/risk-console/grouped-followup.tsx), [measurement-scales.tsx](../web/components/risk-console/measurement-scales.tsx).

## Nguồn đối chiếu ngày 03/11/2026

- [CDC — Adult BMI Calculator](https://www.cdc.gov/bmi/adult-calculator/index.html): các nhóm BMI và giới hạn từ 20 tuổi.
- [AHA — Understanding Blood Pressure Readings](https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings): tâm thu/tâm trương và các mốc tham khảo.
- [W3C — Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): truyền đạt thông tin bằng nhãn, không chỉ bằng màu.
