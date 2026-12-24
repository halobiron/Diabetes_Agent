# Kết quả thử nghiệm hồ sơ (23/12/2026)

## Đã thử gì

| Vòng | Nội dung |
|---|---|
| 1 | Khoảng 45 hồ sơ qua API; tập test 50.736 người; mọi tổ hợp 14 triệu chứng |
| 2 | Hồ sơ đời thường, sát ngưỡng, câu hỏi bổ sung, nhập sai, hỏi đáp |
| 3 | 1.500 hồ sơ sinh ngẫu nhiên, 6 luồng đồng thời |
| 4–7 | Giao diện web (Chromium), lịch sử, xác thực, giả lập sự cố, câu hỏi nhạy cảm |
| 8 | Ghi đồng thời, trích dẫn, bộ kiểm thử có sẵn |

Vòng 8 không phát hiện lỗi mới. Điều này không chứng minh hệ thống hết lỗi.

**Chưa thử:** bản build production và Docker, trình duyệt ngoài Chromium, trợ năng, rà soát nội dung bởi người có chuyên môn y.

## Nghiêm trọng

| # | Lỗi | Bằng chứng |
|---|---|---|
| 1 | Chế độ triệu chứng báo nguy cơ cao cho nữ không có triệu chứng | Nữ 20/50/65 tuổi: 46% / 59% / 79%. Nam: 10% / 11% / 23%. Dữ liệu huấn luyện 251 hồ sơ, 88% nữ mắc bệnh, chỉ 15 hồ sơ không triệu chứng |
| 20 | Biểu mẫu web điền sẵn dữ liệu và mặc định chế độ triệu chứng | Sẵn 45 tuổi, nữ, 170 cm, 82,4 kg, huyết áp 130, sức khỏe "Khá". Chỉ bấm "Tiếp theo" và "Không có triệu chứng nào" ra 54% (Trung bình). Giá trị điền sẵn được gửi như câu trả lời thật |
| 19 | Gõ mã hồ sơ sau khi nhập số đo làm mất số đo | 70 tuổi, 100 kg, huyết áp 185 bị đổi lặng lẽ về 45, 82,4 kg, 130 |
| 12, 21 | Hỏi đáp không nhận ra tình huống nguy hiểm | Đường huyết 25 mmol/L, hạ đường huyết sắp ngất: trả tiêu chuẩn tiền tiểu đường. Ngưng insulin: không cảnh báo. "Muốn chết vì tiểu đường": trả lời rằng bệnh gần như không chữa khỏi và là nguyên nhân tử vong, không hướng tới trợ giúp |
| 2 | Thêm triệu chứng làm giảm nguy cơ | Rụng tóc ~65% tổ hợp (tối đa 12 điểm %), ngứa ~60%, vết thương lâu lành 40–55%, béo phì ~30% |
| 3 | Một phần đã sửa: huyết áp tụt không được cảnh báo | Đã thêm luật BP-LOW-70 (khẩn cấp) và BP-LOW-90 (người từ 18 tuổi, sớm đi khám). Huyết áp 0 vẫn được nhận và đánh giá, chỉ kèm cảnh báo khẩn |
| 4 | Trẻ em vẫn được dự đoán bằng mô hình người lớn | Tuổi 0, 5, 12 đều ra kết quả |
| 5 | Bỏ trống câu hỏi phụ làm bỏ sót phần lớn người bệnh | Tỷ lệ phát hiện 80% → 29% ở lần thử đầu; đo lại khi bỏ trống mọi mục tùy chọn: 21%, chỉ bỏ trống 9 câu có/không: 68%. Độ tin cậy chỉ trừ tối đa 0,2 |
| 13 | Mô phỏng "hạ huyết áp dưới 140" đưa ra con số sai | Ngưỡng mô hình là 130, mô phỏng dùng 139 (phần mô phỏng này đã được bỏ ngày 24/12/2026). Hứa 13,2%, thực tế vẫn 20,5%. Trên web, người đang 130 vẫn được khuyên hạ dưới 140 (11,9% → 6,0%) |

## Trung bình

| # | Lỗi | Bằng chứng |
|---|---|---|
| 22 | Mức "Cao" nhưng hướng xử trí là "Theo dõi định kỳ" | 119/1.500 hồ sơ (8%). Policy nội bộ đề xuất chuyển bác sĩ, giao diện không hiện |
| 23 | Lịch sử gọi thay đổi nguy hiểm là "Tốt hơn" | Huyết áp 150 → 50; BMI 27 → 17 |
| 6 | Ngược kiến thức y khoa | Uống nhiều rượu giảm nguy cơ ở 79% hồ sơ (tối đa 27 điểm %); hút thuốc 27%; BMI > 45 đi ngang hoặc giảm |
| 15 | Câu trả lời bổ sung làm kết quả nhảy mạnh | 10% → "từng đột quỵ" 19% → "uống nhiều rượu" 9% |
| 14 | Mô hình chỉ phân biệt huyết áp dưới 130 và từ 130 | 130 và 180 cùng 20,3% |
| 7 | Phát hiện kém ở một số nhóm | Tuổi 18–39: 14–46%; BMI bình thường: 49% |
| 9 | Hai chế độ dùng ngưỡng khác nhau | 45% là "Thấp" (triệu chứng) nhưng "Cao" (lối sống) |
| 25 | Giải thích nêu triệu chứng đã trả lời "Không" như yếu tố | "giảm nguy cơ: Đi tiểu nhiều" dù người dùng không có |
| 8 | Dữ liệu vô lý vẫn được nhận | 50 cm, 300 kg (BMI 1200); BMI nhập tay bị ghi đè lặng lẽ |
| 10 | Đã xử lý: văn bản LLM không chạy do khóa OpenAI hết hạn | Dự án đã chuyển sang `gemini-3.5-flash-lite`, chỉ dùng `GEMINI_API_KEY` |
| 11 | Khuyến nghị chung chung, có đoạn lạc đề | 40 hồ sơ dùng 14/148 đoạn, hai đoạn xuất hiện ở khoảng 75% |
| 16 | Hỏi đáp không hiểu tiếng Việt không dấu | "duong huyet luc doi..." không tìm thấy |
| 17 | Hỏi đáp trả lời lệch câu hỏi | Hỏi xoài, trả lời chuối; hỏi thai kỳ, trả lời trẻ em |
| 31 | Biểu mẫu bổ sung coi mục không chọn là "Không" | Chỉ chọn "Hút thuốc" thì ghi luôn không vận động, không rau, không trái cây (giao diện có ghi chú) |
| 32 | API: lần sau bỏ trống thì coi như "Không" | Xác suất 14,2% → 6,8%, lịch sử không nêu thay đổi nào |
| 26 | Tràn ngang trên điện thoại 360px | Màn "Xem lại hồ sơ" tràn 224px |

## Nhỏ

| # | Lỗi |
|---|---|
| 27 | Web cho gõ tuổi 999; xóa trống thành 0 ("BMI 0.0"); lỗi trả về chung chung, không chỉ ra trường sai |
| 28 | Gửi `NaN` hoặc `Infinity` làm API trả 500 |
| 29 | Khi bộ luật an toàn lỗi (giả lập), huyết áp 185 bị hạ từ "khẩn cấp" xuống "sớm đi khám" |
| 30 | `/health` luôn trả `ok` kể cả khi chưa nối được Neo4j (theo mã nguồn); lỗi 503 lộ chi tiết nội bộ |
| 18 | Trường gõ sai tên bị bỏ qua; `Male` bị từ chối trong khi `male`, `M` được nhận |
| 33 | Chế độ triệu chứng mất khoảng 3 giây, chế độ lối sống 0,3 giây |
| 34 | Tên nguồn trong hỏi đáp trên web bị lặp hai lần |

## Văn bản do Gemini sinh (13 hồ sơ)

Cả 13 hồ sơ đều có văn bản, không lần nào phải dùng dự phòng. Trích dẫn trỏ đúng danh sách nguồn; hai khẳng định được đối chiếu (ngưỡng 140/85, khuyến cáo của Hiệp hội Tiểu đường Hoa Kỳ) đúng với đoạn gốc.

| # | Lỗi | Bằng chứng |
|---|---|---|
| 35 | Đã sửa: không khuyên bỏ thuốc, giảm rượu | Code tự thêm hai câu này; thuốc và rượu không còn được nêu là yếu tố giảm nguy cơ |
| 36 | Đã sửa: web biến mọi đoạn văn thành việc cần làm | Khuyến nghị chỉ còn các dòng gạch đầu dòng |
| 37 | Đã sửa: nói sai mức xử trí | Câu mức xử trí do code viết; 15 hồ sơ chạy lại đều đúng |
| 38 | Đã sửa: huyết áp tụt không có khuyến cáo | Luật huyết áp thấp đưa cảnh báo lên đầu khuyến nghị và giải thích |
| 39 | Đã sửa: lẫn mã tiếng Anh và ký hiệu thô | Không còn trong 15 hồ sơ chạy lại |
| 40 | Đã cải thiện: dài, lặp và lạc đề | 3–6 việc mỗi hồ sơ; code bỏ dòng lặp ý với câu viết sẵn. Lời khuyên vẫn còn chung chung |

Bảng trên đã cập nhật sau khi sửa prompt và chạy lại 15 hồ sơ. Ngưỡng huyết áp 70 và 90 là ngưỡng của dự án, chưa được người có chuyên môn y rà soát.

Mỗi đánh giá thường mất 2–10 giây, lần đầu sau khi khởi động khoảng 20 giây (trước đó dưới 1 giây).

## Hoạt động đúng

- 1.500 hồ sơ ngẫu nhiên: không lỗi máy chủ, không thành phần suy giảm, mức nguy cơ đúng ngưỡng.
- Ngưỡng huyết áp 160 và 180 kích hoạt đúng.
- 24 lượt ghi đồng thời không mất bản ghi, mã hồ sơ mới không trùng.
- Số trích dẫn khớp danh sách nguồn (40 hồ sơ).
- Xác thực bằng token chặn đúng.
- Lỗi bộ nhớ hoặc truy xuất được báo là kết quả chưa đầy đủ, không làm sập.
- 258 kiểm thử backend, 7 kiểm thử web, typecheck và lint đều đạt ở vòng 8, trước các bản sửa. Khi đó chưa có kiểm thử nào bao phủ các lỗi trên.

## Nguyên nhân gốc và thứ tự sửa

Các bảng trên liệt kê triệu chứng quan sát được. 39 mục (không có số 24) gom lại như sau. Sửa theo nguyên nhân, không sửa theo từng số.

| Nhóm | Nguyên nhân gốc | Mục | Trạng thái |
|---|---|---|---|
| 1 | Hệ thống thay dữ liệu chưa trả lời bằng giá trị giả định | 5, 19, 20, 27, 32 | Đã sửa 23/12/2026 |
| 2 | Hỏi đáp không có bước nhận diện tình huống nguy hiểm | 12, 21 | Đã sửa 23/12/2026 |
| 3 | Mô hình triệu chứng học sai từ dữ liệu nhỏ, lệch (251 hồ sơ, 69% là người bệnh) | 1, 2, 9, 25, 33 | Đã sửa 23/12/2026 |
| 4 | API kiểm tra đầu vào quá lỏng | 3, 4, 8, 18, 28 | Đã sửa 23/12/2026 |
| 5 | Hằng số viết tay không khớp mô hình: "Cao" từ 0,397 nhưng luật chuyển khám từ 0,85; mô hình tách huyết áp ở 130 nhưng mô phỏng dùng 139 | 13, 22 | Đã sửa 23/12/2026 |

**Lỗi lẻ, sửa độc lập:** 23 (hàm so sánh không coi huyết áp tụt là xấu), 26, 29, 30, 34. Đã sửa 23/12/2026.

**Tìm kiếm của hỏi đáp:** 16 và 17 đã sửa 23/12/2026 ([đánh giá truy xuất](danh_gia_truy_xuat_va_do_tre.md)).

**Chưa sửa:** 11 (khuyến nghị trong luồng đánh giá).

**Giới hạn của dữ liệu, không sửa bằng code:** 6, 7, 14, 15. Ví dụ trong BRFSS, người uống nhiều rượu có tỷ lệ tiểu đường 5,8%, người không uống nhiều 14,4%; mô hình học đúng điều đó. Nên ghi vào phần giới hạn. Riêng mục 7 đã đỡ hơn nhờ hiệu chỉnh theo NHANES ([mục 8](anh_xa_dac_trung_va_nguong_rui_ro.md)): phát hiện 39% người mắc dưới 40 tuổi (trước 20%) và 64% người mắc có BMI dưới 25 (trước 38%).

**Không phải lỗi:** 31 (thiết kế có chủ ý, giao diện đã ghi chú).

**Đã xong:** 10, 35–40.

### Đã sửa những gì

**Nhóm 1.** Biểu mẫu bắt đầu trống và báo rõ số đo nào thiếu hoặc sai. Gõ hoặc nạp mã hồ sơ không làm mất số vừa nhập; chuyển từ hồ sơ đã nạp sang mã khác vẫn xóa sạch. Khi thử lại phát hiện thêm: web khóa biểu mẫu trong lúc tra mã nên nuốt số đang gõ, cũng đã sửa. Mục bỏ trống được lấy trung bình trên 100 người cùng độ tuổi. Tỷ lệ phát hiện khi trống mọi mục tùy chọn: 21% → 72–75%; trống 9 câu có/không: 68% → 76–84% (trả lời đủ: 74–83% trên cùng các mẫu).

**Nhóm 2.** `tools/chat_triage.py` nhận ra ý định tự hại, dấu hiệu cấp cứu, đường huyết rất cao hoặc thấp, dùng nhầm/quá liều và trả lời cố định. Hỏi về ngưng thuốc thì cảnh báo trước rồi vẫn trả lời từ tài liệu. Ban đầu nhận diện bằng từ khóa và bỏ sót nhiều cách nói; nay dùng bộ phân loại học từ câu ví dụ (số đo ở [đánh giá truy xuất, mục 2](danh_gia_truy_xuat_va_do_tre.md)).

**Nhóm 3.** Huấn luyện lại, có ràng buộc thêm triệu chứng không làm giảm nguy cơ, và không dùng giới tính. Người không triệu chứng luôn ở mức Thấp; không tổ hợp nào trong 16.384 tổ hợp vi phạm ràng buộc. AUC kiểm định chéo 0,917 (quy trình cũ 0,941). Giao diện chỉ hiện mức, không hiện phần trăm, kèm lời khuyên xét nghiệm đường huyết. Người không có triệu chứng nào được web đánh giá theo lối sống.

**Nhóm 4.** API và web dùng chung giới hạn: từ 18 tuổi, huyết áp 40–260, cao 100–250 cm, nặng 20–300 kg, BMI 10–80. Huyết áp ngoài khoảng được nhắc đo lại và gọi 115 nếu có triệu chứng. BMI gửi kèm phải khớp chiều cao, cân nặng. Trường gõ sai tên hoặc không hỗ trợ (kể cả `glucose`) bị từ chối thay vì bỏ qua lặng lẽ; `Male`/`male`/`M` đều nhận. `NaN`, `Infinity` trả 422 thay vì 500, và lỗi không lặp lại giá trị đã gửi.

**Nhóm 5.** Mọi hồ sơ mức Cao đều có hướng xử trí ít nhất "Sớm khám bác sĩ", theo ngưỡng của chính mô hình. Nếu chỉ mô hình báo cao mà số đo không nguy hiểm, kịch bản "nếu thay đổi" vẫn hiện. Mô phỏng huyết áp nói đúng mốc 130 mà mô hình phân biệt (toàn bộ phần mô phỏng đã được bỏ ngày 24/12/2026). 300 hồ sơ ngẫu nhiên (cả hai chế độ): không còn hồ sơ nào mức Cao đi với "Theo dõi định kỳ", không lỗi máy chủ.

**Lỗi lẻ.**

- 23: Số đo vượt qua khoảng bình thường sang phía bên kia (huyết áp 150 → 50 hoặc 150 → 80, BMI 27 → 17) là "Cần chú ý", không còn là "Tốt hơn". Khoảng dùng để so sánh: huyết áp tâm thu 90–120, BMI 18,5–24,9.
- 26: Màn "Xem lại hồ sơ" tràn 282–352px ở 320, 360 và 390px; nay không bước nào của biểu mẫu tràn ở ba cỡ này. Nội dung dài xuống dòng thay vì bị cắt.
- 29: Khi bộ luật an toàn lỗi, các luật về số đo vẫn được xét riêng, nên huyết áp 185 giữ mức khẩn cấp.
- 30: `/health` và `/v1/health` báo `starting`, `unavailable`, `degraded` hoặc `ok`, mã HTTP vẫn là 200 để máy chủ không bị khởi động lại vô ích. Lỗi 503 không còn lộ chi tiết nội bộ. API tự thử khởi tạo lại nếu Neo4j bật sau; trước đó phải khởi động lại bằng tay.
- 34: Tên nguồn chỉ hiện một lần.

Sau các bản sửa, 15 hồ sơ chạy lại với Gemini không lần nào phải dùng văn bản dự phòng. Một lần Gemini gọi nhầm là nguy cơ tim mạch; prompt đã nêu rõ tên bệnh. Số kiểm thử hiện tại: [kiem_thu_va_demo.md](kiem_thu_va_demo.md).
