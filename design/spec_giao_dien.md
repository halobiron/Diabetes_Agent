# Spec: làm lại giao diện web

Trạng thái: đã duyệt và đã build ngày 24/12/2026. Mockup bấm được: `design/mockup.html`.

## Mục tiêu
Người dùng nhập hồ sơ không bị rối, mở kết quả là thấy ngay ba điều: có gì khẩn cấp không, nguy cơ ở mức nào, cần làm gì. Mọi màn hình dùng chung một lưới nên nội dung thẳng hàng.

## Người dùng
Người dùng phổ thông (gồm người lớn tuổi) và sinh viên, giảng viên xem demo. Theo `PRODUCT.md`.

## Lỗi của giao diện hiện tại
| Chỗ | Vấn đề |
|---|---|
| Trang kết quả | Cảnh báo khẩn nằm dưới hai khối nhập bổ sung, cách đầu trang khoảng 1.350 px ở màn 1440 px |
| Thanh tab | 7–8 tab không vừa khung, tab cuối bị cắt giữa chữ |
| Khung chung | Trang nhập liệu và trang kết quả dùng hai lưới khác nhau; khối trong thẻ lệch nhau 20 và 24 px |
| Ô số | Chữ "Chưa nhập" thấp hơn tâm ô khoảng 4 px so với nút − và + |
| Nhập liệu, desktop | Cột phải gần như trống, chỉ có khung Hỏi đáp |
| Mobile | Hàng triệu chứng lúc một dòng lúc hai dòng; nhãn "Chưa rõ" bị ngắt đôi; thẻ kết quả lặp lại trước khi tới nội dung |
| Lặp nội dung | Cùng một cảnh báo xuất hiện ở dải đỏ, tab An toàn và Việc nên làm |

## Luồng chính
1. **Nhập 4 bước:** Số đo, Triệu chứng, Tiền sử, Thói quen. Danh sách bước luôn hiện kèm tóm tắt câu đã trả lời, bấm để sửa (mobile: thanh bước trên đầu). Không còn bước Xem lại riêng.
2. **Phân tích.** Hồ sơ cũ có nút Phân tích ngay ở mọi bước, chỉ cần sửa phần thay đổi.
3. **Kết quả, 3 mục:**
   - *Kết quả:* cảnh báo khẩn (nếu có), mức nguy cơ, một danh sách "Bạn nên làm gì" do agent soạn theo hồ sơ (việc có nghiên cứu thì kèm phần trăm giảm, liên kết tới bài gốc và số người còn mắc khi áp mức đó lên điểm mô hình; số liệu nằm trong Neo4j), trả lời thêm câu còn thiếu.
   - *Lịch sử:* biểu đồ và phần khác so với lần trước; bảng tất cả các lần nằm trong phần mở rộng.
   - *Chi tiết:* Số đo, Bằng chứng, Đồ thị, Mô hình.
4. Hỏi đáp và Sửa hồ sơ nằm trên thanh đầu.

## Tinh gọn
Giữ mọi chức năng theo `PRODUCT.md`, bỏ phần lặp:

| Trước | Sau |
|---|---|
| 6 bước nhập | 4 bước; Cảm nhận chung nhập vào Thói quen, Xem lại thay bằng tóm tắt ở danh sách bước |
| 14 triệu chứng, mỗi câu 3 nút (42 nút) | 14 thẻ, chạm vào mục mình có, rồi xác nhận các mục còn lại: "Tôi không có" hoặc "Có mục tôi chưa rõ" |
| 8 mục kết quả | 3 mục |
| Thang BMI ở bước nhập | Một dòng BMI và nhãn cạnh hình người; thang đầy đủ ở Chi tiết |
| Cảnh báo huyết áp lặp ở 3 chỗ | Một dải đỏ ở đầu trang Kết quả; căn cứ của luật ở Chi tiết |
| Đoạn "Giải thích bằng lời" ngay dưới biểu đồ | Phần mở rộng trong Chi tiết, Mô hình |
| Đoạn trích hiện hết | Hiện 3 dòng, có nút Đọc hết |

Triệu chứng "chưa rõ" không bao giờ tự đổi thành Không: người dùng phải tự xác nhận. Còn mục chưa rõ, hoặc không có triệu chứng nào, thì đánh giá theo hồ sơ lối sống (đúng như hiện tại).

Câu khuyến nghị "Chú ý các yếu tố chính…" lặp lại mục Vì sao. Khi build, bỏ câu này ở nơi soạn khuyến nghị trong backend, không lọc chuỗi ở giao diện.

## Thay đổi chính
- Một lưới chung: cột trái 200 px, nội dung bên phải, lề thẻ 24 px (mobile 16 px).
- Hình 100 người thay đồng hồ kim. Nhánh triệu chứng vẫn chỉ hiện mức, không hiện phần trăm.
- Sáu nhân vật vẫn nói một câu ngắn và đổi nét mặt theo câu trả lời. Không có hiệu ứng mắt nhìn theo con trỏ, không có bấm vào nhân vật để hỏi.
- Màu chính đổi từ tím sang xanh dương để không lẫn với xanh lá, vàng, đỏ của mức nguy cơ.

## Chuyển động
Chuyển động dùng để giải thích, theo một mạch từ lúc nhập tới kết quả:
1. **Nhập liệu:** một nhân vật 3D là "bạn", đổi theo từng câu trả lời. Kéo để xoay.
   - Tuổi: màu tóc, đường chân tóc, nếp nhăn, kính (từ 55), dáng hơi khom, quần áo theo lứa tuổi (dưới 35, 35–59, từ 60).
   - Giới tính, chiều cao, cân nặng: kiểu tóc, chiều cao, vóc dáng.
   - Huyết áp: tim đập nhanh hơn, sáng hơn khi từ 130.
   - Tuổi, BMI, huyết áp có nhãn số chỉ đúng chỗ trên người.
   - Triệu chứng: nhân vật tự thay đổi.
     - Khát nhiều: cầm ly nước (tay bận thì ly để trên bàn). Ăn nhiều: bàn cơm và chồng bát đã ăn hết.
     - Sụt cân: gầy hẳn, đứng trên cân, mũi tên đi xuống. Béo phì: dáng người.
     - Mệt: vai rũ, mắt lim dim. Nhìn mờ: mắt phủ sương. Cáu gắt: cau mày, đỏ mặt, bốc khói. Rụng tóc: tóc hói từng mảng.
     - Ngứa: nốt đỏ, tay gãi. Vết thương lâu lành: băng gạc ở ống chân. Yếu hoặc liệt một phần: chống nạng.
     - Tiểu nhiều (vàng), nấm sinh dục, cứng cơ (đỏ): vẫn là điểm sáng, vì khó vẽ hoặc vẽ ra kém tế nhị.
   - Bệnh tim: tim có vết nứt, đập lỗi nhịp. Cholesterol cao: mảng mỡ vàng bám trên tim. Đột quỵ: nửa mặt và tay trái xệ, người nghiêng. Khó đi lại: chống gậy. Tiền sử gia đình: một phụ huynh và một anh chị em đứng cạnh, tuổi tính theo tuổi của bạn; phụ huynh có giọt máu đỏ trên ngực. Mục đã chọn vẫn hiện khi sang bước khác.
   - Thói quen: điếu thuốc ở miệng, ly bia trên tay, trái cây và rau chung một tô trên bàn nhỏ bên cạnh, chạy bộ. Không có đồ vật lơ lửng. Sức khỏe chung: nét mặt và tư thế.
2. **Phân tích:** máy quay lùi ra, 100 người đi vào đứng thành hàng trước mặt bạn.
3. **Kết quả:** khung cảnh bay về chỗ của nó ở trang kết quả, số người mắc bệnh theo ước tính đổi màu lần lượt, con số đếm lên cùng lúc.
4. **Bạn nên làm gì:** chạm một việc có mức giảm đã công bố, số người tránh được trong đám đông chuyển sang xanh.

Nhánh triệu chứng dừng ở nhân vật "bạn" với các triệu chứng đã chọn, không có đám đông, vì mô hình này không cho phần trăm.

Phần còn lại của giao diện: chuyển bước trượt theo hướng đi tới hoặc quay lại, ô chọn ở menu lướt tới mục mới, thanh và số chạy tới giá trị mới, huyết áp kéo được trên thang đo.

Kỹ thuật và giới hạn:
- three.js, khoảng 160 KB sau nén, tải sau khi form đã dùng được. Form không bao giờ chờ 3D.
- Máy không có WebGL: dùng hình 100 người dạng phẳng, form chạy như thường.
- Máy chậm: tự giảm độ nét khung 3D. Ngừng vẽ khi khung ra khỏi màn hình hoặc tab bị ẩn.
- Máy bật giảm chuyển động: mọi thứ nhảy thẳng tới trạng thái cuối.
- Mọi thông tin trong cảnh 3D đều có bằng chữ và số bên cạnh; cảnh 3D ẩn với trình đọc màn hình.

## Nguồn dữ liệu
Giữ nguyên các API hiện có (`predict`, `chat`, `kb`, `patients`, `history`, `health`).
Biểu đồ Lịch sử đọc thêm `model_version` mà API đã trả về, để không nối hai lần chấm bằng hai phiên bản mô hình.

## Xử lý lỗi
Giữ nguyên hành vi: lỗi số đo hiện cạnh ô, mất kết nối thì giữ dữ liệu đã nhập, bước dự phòng ghi trong Kỹ thuật, không có bằng chứng thì nói rõ.

## Ngoài phạm vi
Backend (trừ câu khuyến nghị lặp nêu trên), mô hình, ngưỡng, luật an toàn, chế độ tối, đăng nhập.

## Thứ tự build sau khi duyệt
1. Màu, chữ, khung chung, thanh đầu.
2. Bốn bước nhập, cùng nhân vật "bạn".
3. Màn phân tích, tổng quan kết quả với 100 người, bổ sung câu thiếu.
4. Bạn nên làm gì, Lịch sử.
5. Chi tiết (bốn phần) và Hỏi đáp.

Sau mỗi phần: kiểm tra kiểu, lint, test, và chạy lại luồng ở 390, 768 và 1440 px.

## Quyết định đã chốt
1. Hình 100 người thay đồng hồ kim.
2. Màu chính xanh dương thay tím.
3. Thừa cân tính từ BMI 23 ở mọi nơi, theo Quyết định 2892/QĐ-BYT (2022): thừa cân 23–24,9; béo phì độ I 25–29,9; độ II từ 30. Backend (thang đo, chọn việc nên làm, lịch sử) đã đổi theo.
4. Bỏ câu "Chú ý các yếu tố chính…" ở nơi soạn khuyến nghị.
5. Chụp lại ảnh giao diện trong báo cáo và README.

## Khác mockup
- Mục Nếu thay đổi và thẻ Việc nên làm được gộp thành một thẻ "Bạn nên làm gì" ở trang Kết quả. Agent soạn một danh sách theo hồ sơ. Việc nào có nghiên cứu thì hiện "Giảm X%", nguồn, và chạm được để đổi hình 100 người. Số phần trăm và nguồn nằm trong cơ sở tri thức, web không giữ bản riêng.
- Khi có số đo nguy hiểm hoặc đánh giá theo triệu chứng, danh sách đưa việc đi khám hoặc xét nghiệm lên trước và không hiện phần trăm.
- "Vì sao ra mức này" nằm ở Chi tiết, phần Mô hình.
- Ở thẻ này, số người giảm được tô xanh dương thay vì xanh lá. Khi nguy cơ ở mức thấp, số người mắc bệnh cũng màu xanh lá nên hai nhóm bị lẫn.
- Lời của luật an toàn nằm ngay dưới bước tiếp theo, không lặp lại trong Bạn nên làm gì.
