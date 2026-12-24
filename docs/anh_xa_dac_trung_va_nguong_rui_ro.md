# Ánh xạ đặc trưng và ngưỡng rủi ro

Tài liệu này giải thích hai quyết định trong Bước 3: `bp → HighBP` và cách tách ngưỡng nhị phân khỏi các mức Low/Medium/High.

## 1. `bp → HighBP`

- Mô hình huấn luyện trên BRFSS 2015, trong đó `HighBP` là câu trả lời "đã từng được nhân viên y tế cho biết bị huyết áp cao" (0/1). Đây là **chẩn đoán tự khai báo**, không phải số đo.
- API nhận huyết áp tâm thu `bp` (mmHg). Khi người dùng không cung cấp `high_bp`, hệ thống suy ra `HighBP = 1` nếu `bp >= 130`.
- Mốc 130 mmHg theo phân loại ACC/AHA (tăng huyết áp giai đoạn 1). Hằng số nằm ở `HIGH_BP_SYSTOLIC_CUTOFF` trong `models/risk_model.py`.
- Nếu người dùng gửi `high_bp` (hoặc `HighBP`) thì giá trị đó được ưu tiên, không suy ra từ `bp`.

**Hạn chế cần nêu trong báo cáo:**
- Một lần đo 130 mmHg không bằng chẩn đoán tăng huyết áp; ánh xạ này là xấp xỉ.
- Không có huyết áp tâm trương nên không áp dụng được điều kiện `>= 80` của ACC/AHA.
- `bp` còn được dùng ở nơi khác với mốc riêng (cảnh báo an toàn 160/180 trong `tools/safety.py`, giải thích 140 trong `agents/explainer.py`). Các mốc này phục vụ cảnh báo lâm sàng, không liên quan đến đặc trưng đưa vào mô hình.

## 2. Ngưỡng nhị phân và các mức Low/Medium/High

Trước đây `classify_risk` dùng mốc cố định 0.4/0.7, còn ngưỡng 0.26 chọn trên validation không được dùng khi dự đoán. Tỉ lệ mắc trong dữ liệu khoảng 14% nên xác suất hiệu chỉnh hiếm khi vượt 0.4, và một ca xác suất 0.30 vừa bị cờ "dương tính" theo ngưỡng 0.26 vừa bị gán "Low".

Hiện nay hai khái niệm tách riêng nhưng nhất quán, cả hai mốc đều chọn trên **validation**:

| Khái niệm | Quy tắc | Nguồn |
|---|---|---|
| Cờ nhị phân (dương tính) | `prob >= selected_threshold` | Precision cao nhất với recall validation ít nhất 80% (mục tiêu thử nghiệm) |
| Low | `prob < low_max` (= `selected_threshold`) | như trên |
| Medium | `low_max <= prob < high_min` | |
| High | `prob >= high_min` | Xác suất thấp nhất trên validation mà precision của các ca được cờ đạt ít nhất 0.5 |

Hệ quả: mọi ca bị cờ dương tính đều từ Medium trở lên, không bao giờ là Low. Các mốc lưu trong `risk_bands` của artifact và `metrics.json`. Artifact cũ không có `risk_bands` thì dùng lại mốc 0.4/0.7.

## 3. Lưu ý khi diễn giải

- Các mức Low/Medium/High là phân tầng để ưu tiên theo dõi, không phải chẩn đoán.
- `high_min` chọn theo precision nên phụ thuộc tỉ lệ mắc của tập dữ liệu; cần chọn lại khi áp dụng sang quần thể khác.

## 4. Tối ưu ngày 26/11/2026

Artifact mặc định hiện phối hợp 75% xác suất MLP cũ với 25% LightGBM mới.
Sáu cấu hình LightGBM và 18 tổ hợp được so sánh trên validation; không dùng test
để chọn mô hình hoặc ngưỡng. LightGBM được huấn luyện/hiệu chuẩn trong phần train
cũ (121.766 dòng fit, 30.442 dòng calibration). MLP cũ giữ nguyên trọng số.

- Ngưỡng nhị phân/Low: `0.14146671639492997`; ngưỡng High: `0.397420176322333`
  (đã được thay bằng ngưỡng ở mục 8).
- Test cũ: recall 60,277% → 79,997%; FN 2.808 → 1.414; FP 6.980 → 12.956.
- Precision 37,906% → 30,385%; accuracy 80,708% → 71,677%; F1 0,46543 → 0,44042.
- AUC 0,82581 → 0,82663; AP 0,41441 → 0,41893. Cải thiện xếp hạng nhỏ.
- Nếu chỉ hạ ngưỡng MLP cũ: FN 1.420, FP 12.991; ensemble mới giảm thêm 6 FN và 35 FP.

Phần lớn giảm bỏ sót đến từ đổi điểm vận hành, kèm tăng báo động nhầm. Mục tiêu
80% chưa được thẩm định lâm sàng; Low không loại trừ bệnh. Đây là so sánh ghép
cặp trên test đã được xem trong báo cáo cũ, chưa phải external validation mới.
Xác suất/ngưỡng trong artifact giữ đủ độ chính xác, chỉ làm tròn khi trình bày.

Các thư mục thí nghiệm đã được xóa khi dọn dự án. Mô hình đang dùng và các chỉ số
được giữ tại `artifacts/risk_model.joblib` và `artifacts/metrics.json`.
Các script tối ưu và tìm kiếm thí nghiệm cũng đã được xóa. Muốn chạy lại cần
khôi phục script từ Git và cung cấp bản MLP baseline riêng; ensemble đang dùng
không thay thế được baseline MLP. Lệnh huấn luyện BRFSS còn lại dùng chính sách
recall qua `--minimum-recall` (mặc định 0,8); không bảo đảm tái tạo đúng trọng số lịch sử.

## 5. Điều kiện chấp nhận bổ sung: precision ít nhất 50%

Yêu cầu hiện tại là đồng thời recall >=80% và precision >=50% trên validation.
Rà soát toàn bộ đường precision–recall của 25 cấu hình đã lưu cho thấy **0/25 đạt**.
Giữ recall >=80% thì precision tốt nhất 30,4025%; giữ precision >=50% thì recall
tốt nhất 31,7867%. Đây là số đo validation, không phải số đo trên test mới.
Đây là kết quả rà soát lịch sử; file trung gian theo từng ứng viên đã được xóa
khi dọn dự án.

Lệnh huấn luyện BRFSS mặc định dùng `--minimum-precision 0.5` bên cạnh
`--minimum-recall 0.8`. Nếu không có ứng viên đạt cả hai, lệnh dừng trước chấm test
và trước thay artifact; không tự hạ recall. Artifact hiện đang dùng của lần tối ưu
trước vẫn chưa đáp ứng yêu cầu precision mới. Lần rà soát này không đổi artifact
hoặc đổi ngưỡng để đánh đổi recall lấy precision.

## 6. Nhánh triệu chứng và đánh đổi được chấp nhận

Người dùng đã chấp thuận mở rộng đầu vào và dữ liệu. Nguồn mới là [UCI Early Stage
Diabetes Risk Prediction](https://archive.ics.uci.edu/dataset/529/early+stage+diabetes+risk+),
DOI `10.24432/C5VG8H`, CC BY 4.0. Đây là 520 dòng từ một bệnh viện ở Bangladesh;
sau loại hồ sơ trùng còn **251 hồ sơ khác nhau** (69% dương tính).

Nhánh này dùng tuổi và 14 triệu chứng/trạng thái được hỏi trực tiếp, không ghép nhãn
hoặc điểm số với BRFSS. Từ 23/12/2026, `artifacts/symptom_model.joblib` là gradient
boosting (`HistGradientBoostingClassifier`) hiệu chuẩn sigmoid CV 3 fold, có hai ràng buộc:

- **Đơn điệu:** thêm triệu chứng hoặc tăng tuổi không bao giờ làm giảm điểm. Random Forest
  trước đây giảm điểm khi thêm rụng tóc hoặc ngứa ở nhiều tổ hợp.
- **Không dùng giới tính:** 88% nữ trong mẫu dương tính so với 58% nam, nên mô hình cũ
  chấm nữ không có triệu chứng 46–79%.

Người không có triệu chứng nào có điểm 0,14–0,18 ở mọi tuổi (mức Thấp).

Chia 150 train / 51 validation / 50 holdout, seed 42; hồ sơ chỉ khác giới tính luôn nằm
cùng một phần. Ngưỡng 0,5 được giữ từ bản trước. Holdout đã được xem ở các bản trước nên
không phải test độc lập; nên dựa vào kiểm định chéo 5 fold lặp 5 lần:

| Đánh giá | AUC | Precision | Recall | Specificity |
|---|---:|---:|---:|---:|
| Kiểm định chéo (trung bình) | 0,917 | 89,6% | 88,6% | 77,2% |
| Holdout (50 hồ sơ) | 0,913 | 100% | 82,9% | 100% (9 hồ sơ âm) |

`artifacts/symptom_cv_metrics.json` là kiểm định lồng nhau của quy trình chọn mô hình cũ
(AUC 0,941), giữ lại để đối chiếu, không mô tả mô hình đang dùng. Chưa có xác nhận ngoài
hoặc trên người Việt Nam.

Vì mẫu giàu ca dương, điểm này không phải xác suất trong cộng đồng. Giao diện và văn bản
giải thích chỉ nêu mức Thấp/Trung bình/Cao, kèm lời khuyên xét nghiệm đường huyết khi mức
từ Trung bình hoặc có tiểu nhiều, khát nhiều, sụt cân đột ngột.

Huấn luyện lại: `python scripts/train_symptom_model.py` (thêm `--output <thư mục>` để thử
mà không ghi đè).

API `/v1/predict` nhận `screening_mode="symptoms"` và object `symptoms` đủ 14
boolean. Thiếu/chưa rõ bất kỳ mục nào hoặc tuổi ngoài 16–90 trả 422; không tự điền.
Giới tính không bắt buộc. Web chuyển sang nhánh lối sống khi cả 14 mục là Không. API cũ không có mode vẫn dùng nhánh lối sống. Form mới
hỏi triệu chứng theo hai nhóm và cho phép người dùng chọn nhánh lối sống.
Lịch sử giữ cả mode lẫn các câu trả lời, không so sánh xác suất khác phiên bản.

## 7. Mục chưa trả lời ở nhánh lối sống

Trước đây mục bỏ trống được lấp bằng trung vị huấn luyện, tức gần như câu trả lời của
người khỏe mạnh. Nay `RiskModel.probability` lấy trung bình ước tính trên câu trả lời của
100 người gần tuổi nhất trong mẫu huấn luyện lưu kèm artifact. Chỉ chọn theo tuổi để khi
thử các câu trả lời khác nhau, ước tính vẫn được so trên cùng nhóm người.

Đo trên 3 mẫu ngẫu nhiên 1.500 người của tập test (đã trả lời đủ: 74–83%):

| Bỏ trống | Tỷ lệ phát hiện, lấp trung vị (toàn tập test) | Lấy trung bình |
|---|---:|---:|
| 9 câu có/không | 68% | 76–84% |
| Mọi mục tùy chọn | 21% | 72–75% |

Phiên bản mô hình có thêm hậu tố `+avg-unanswered` để lịch sử không so ước tính mới với
ước tính tính theo cách cũ.

## 8. Hiệu chỉnh theo xét nghiệm (NHANES)

Nhãn BRFSS do người dân tự khai nên người mắc mà chưa biết bị tính là khỏe. Từ 23/12/2026, xác suất
của mô hình được đưa qua một hồi quy logistic nhỏ học trên NHANES 2011–2016 (14.778 người có HbA1c),
gồm log-odds của mô hình và câu trả lời "bố, mẹ hoặc anh chị em ruột mắc tiểu đường". Nếu bỏ trống câu
này thì dùng công thức riêng, không coi là "Không". Nhãn: đã được chẩn đoán hoặc HbA1c từ 6,5%.

Ngưỡng chọn theo cùng quy tắc ở mục 2: Thấp dưới 0,123; Cao từ 0,374.

Chấm một lần trên NHANES 2017–3/2020 (7.167 người, có trọng số khảo sát):

| | Trước | Sau | Sau, bỏ trống câu gia đình |
|---|---:|---:|---:|
| AUC | 0,826 | 0,847 | 0,826 |
| Phát hiện người mắc | 74% | 83% | 81% |
| – chưa được chẩn đoán | 61% | 73% | 70% |
| – dưới 40 tuổi (75 ca) | 20% | 39% | 31% |
| – BMI dưới 25 | 38% | 64% | 57% |
| – người gốc Á | 46% | 61% | 57% |
| Cảnh báo đúng (precision) | 35% | 32% | 30% |
| Số người bị cảnh báo | 30% | 36% | 38% |
| Số người ở mức Cao | 4% | 11% | 8% |
| Xác suất trung bình (thực tế 14,1%) | 11,1% | 13,7% | 13,1% |

**Hạn chế:**

- Chưa kiểm tra trên người Việt; người gốc Á ở Mỹ không thay được.
- NHANES không hỏi 7 trong 21 đầu vào của mô hình; các mục này được lấy trung bình như khi bỏ trống.
- Câu hỏi vận động của NHANES khác BRFSS (hoạt động ít nhất 10 phút trong tuần điển hình).
- Người 18–19 tuổi dùng công thức học từ người 20 tuổi trở lên.
- HbA1c đo một lần, có thể sai lệch ở người thiếu máu hoặc mắc bệnh huyết sắc tố.

Tệp: `artifacts/nhanes_adjustment.json` (ứng dụng dùng), `artifacts/nhanes_metrics.json` (toàn bộ số
đo). Tệp thứ nhất là bắt buộc: thiếu tệp hoặc tệp của phiên bản mô hình khác thì API không khởi động.
