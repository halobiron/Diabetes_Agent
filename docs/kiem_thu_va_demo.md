# Kiểm thử và demo

Kết quả ngày 24/12/2026, chạy trên Windows với Python 3.11 và Neo4j thật (KB `corpus-2026-12-24`):

| Phần | Kết quả |
|---|---|
| Kiểm thử backend | 431 đạt, độ phủ 92% |
| Kiểm thử web, lint, typecheck, build | 13 kiểm thử đạt, không lỗi |
| Demo tích hợp `--require-neo4j` | 16/16 ca, `kb_source=KnowledgeGraph` ([kết quả rút gọn](neo4j_verification.json)) |

## Chạy lại

Cần Neo4j đang chạy, đã nạp [artifacts/kb_diabet.cypher](../artifacts/kb_diabet.cypher) và biến môi trường từ `.env`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/demo_step12.py --require-neo4j
Push-Location web
npm test
npm run lint
npm run typecheck
npm run build
Pop-Location
```

Script demo dùng artifact thật, tạo dữ liệu và memory tạm, tự dừng các dịch vụ nó tạo và ghi kết quả vào `logs/step12-demo.json`. Thêm `--with-web` để chạy cả các ca qua Next.js (cần build web trước). Demo không gọi LLM thật.

## Các ca demo

| Ca | Kết quả cần xem |
|---|---|
| Hồ sơ đủ / thiếu trường tùy chọn | Điểm chất lượng 1 / giảm; liệt kê trường chưa trả lời |
| Thiếu BMI và chiều cao/cân nặng | HTTP 422 |
| Huyết áp 190 | Luật cảnh báo và chuyển bác sĩ khẩn, dù mô hình dự đoán thấp |
| Không có / ít bằng chứng | `evidence_status=none/limited`, lời khuyên nêu rõ giới hạn; giữ cảnh báo |
| Lỗi thành phần tùy chọn | `degraded`, nội dung dự phòng; lỗi policy không làm mất kết quả an toàn |
| Lỗi mô hình | HTTP 500, không tạo xác suất giả |
| Lặp hồ sơ / lịch sử | Có ca tương tự, `outcome_confirmed=false`, request ID đối chiếu audit |
| Backend ngừng | Ba proxy web trả HTTP 502 |

## Vai trò thành phần

Next.js/FastAPI nhận và kiểm tra hồ sơ; RiskModel chạy MLP; FeatureExplainer giải
thích đặc trưng; RetrievalAgent tìm bằng chứng có nguồn; SafetyGuard áp dụng luật;
QPolicy chọn bước tiếp theo; ExplanationAgent/RecommendationAgent tạo nội dung;
MemoryAgent lưu và tìm ca; Orchestrator điều phối và xử lý lỗi.
