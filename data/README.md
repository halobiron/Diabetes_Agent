# Vòng đời dữ liệu

| Vị trí | Mục đích | Khi nào được đọc |
|---|---|---|
| `corpus/sources.json` | URL và cấu hình thu thập nguồn | Khi chạy `scripts/collect_corpus.py` |
| `corpus/.cache/` | HTML/PDF tải về, không đưa vào Git | Khi thu thập tài liệu |
| `train/` | CSV BRFSS tải về, không đưa vào Git | Khi huấn luyện và tạo báo cáo |
| `train/nhanes/` | Tệp NHANES tải về (khoảng 117 MB), không đưa vào Git | Khi hiệu chỉnh mô hình lối sống |
| `chroma/` | Lịch sử đánh giá theo mã bệnh nhân trong ChromaDB, không đưa vào Git | Khi ứng dụng đọc lịch sử hoặc lưu lần đánh giá mới |
| `chat_intents.json` | Câu ví dụ có nhãn dạy chatbot nhận ra câu nguy hiểm và câu hỏi liều thuốc | Khi API khởi động |
| `eval/chat_intents_heldout.json` | Câu kiểm tra việc nhận diện đó, không dùng để huấn luyện | Khi chạy test và `scripts/evaluate_retrieval.py` |
| `eval/rag_retrieval_questions.json` | Bộ câu hỏi có nhãn đánh giá RAG | Khi chạy `scripts/evaluate_retrieval.py` |
| Neo4j | Nguồn sự thật của tri thức: nguồn, đoạn bằng chứng, thực thể và quan hệ tuyển chọn | Ứng dụng, đánh giá RAG, kiểm thử tích hợp, báo cáo và `collect_corpus.py` |
| `../artifacts/` | Mô hình, policy và chỉ số đánh giá | Ứng dụng nạp mô hình/policy; báo cáo dùng chỉ số |
| `../artifacts/kb_diabet.cypher` | Bản seed của KB trong Git, xuất từ Neo4j | Khi dựng môi trường mới, chạy CI hoặc khôi phục cơ sở dữ liệu |

Luồng xây dựng KB: nạp `kb_diabet.cypher` vào Neo4j → sửa thực thể/quan hệ trực tiếp trong Neo4j khi cần → làm mới bằng chứng từ web/PDF bằng `collect_corpus.py` → xuất lại `kb_diabet.cypher` và commit. Đoạn bằng chứng có ID ổn định theo nội dung (`ev-<nguồn>-<8 ký tự sha256>`), nên đoạn không đổi thì quan hệ vẫn trỏ đúng sau mỗi lần thu thập lại.

Tài liệu đa ngôn ngữ (hiện hỗ trợ `vi` và `en`): mỗi nguồn trong `sources.json` khai báo `lang`; `collect_corpus.py` chuẩn hóa Unicode (NFC), lọc quảng cáo, câu tiểu sử tác giả và phần cuối bài, rồi dò ngôn ngữ nội dung bằng `lingua` và dừng nếu khác với `lang` khai báo (nguồn lỗi không bị nạp). `lang` được lưu ở node `Source` và đi kèm mỗi trích dẫn; câu trả lời tiếng Việt đánh dấu "(nguồn tiếng Anh)" trước đoạn trích từ nguồn không phải tiếng Việt và không hiện bản dịch. Đoạn tiếng Anh được `tools/translation.py` dịch máy sang tiếng Việt (`section_vi`, `text_vi` ở node `Evidence`) chỉ để tìm kiếm; lần chạy sau chỉ dịch đoạn mới. Mô hình dịch (1,1 GB) chỉ cần khi thu thập, ứng dụng không nạp. Thêm ngôn ngữ mới cần thêm mã vào `SOURCE_LANGUAGES` (`tools/neo4j_kb.py`), một mô hình dịch cho ngôn ngữ đó và luật liều thuốc trong `DOSING_PATTERN` (`agents/retriever.py`).

Mỗi mục của `sources.json` chọn cách đọc: `type: web` tải HTML, `type: pdf` tải PDF (Bộ Y tế, HCDC, NDSS), và `pages` chọn các trang cần đọc, `type: pubmed` lấy bản tóm tắt nghiên cứu qua E-utilities của NCBI, và `sections` chọn các phần của bản tóm tắt.

Khóa tùy chọn: `selector` (CSS, chỉ cho web) chỉ ra phần thân bài khi trang có nhiều khối phụ; `exclude` (regex) bỏ từng đoạn văn hoặc mục danh sách khớp mẫu (với PubMed là từng câu), dùng khi bài tốt nhưng có câu sai hoặc không an toàn, và lý do ghi ở `note`.

Ứng dụng truy vấn Neo4j và ChromaDB; không đọc bộ câu hỏi đánh giá hoặc CSV huấn luyện. Khởi tạo nạp mô hình đã huấn luyện tại `MODEL_ARTIFACT_PATH` (mặc định `artifacts/risk_model.joblib`). ChromaDB lưu lịch sử theo `patient_id`, mã lần đánh giá, thời điểm, phiên bản mô hình, số đo và dự đoán. Bộ nhớ lọc metadata để so sánh số đo với lần gần nhất; chỉ so sánh xác suất khi cùng phiên bản mô hình đã biết. Bản ghi cũ thiếu mã hồ sơ được giữ nguyên, không tự gán cho người mới. Tri thức nguồn được đọc từ Neo4j; truy xuất bằng chứng dùng chỉ mục vector NumPy riêng.

Chạy từ thư mục gốc dự án:

```powershell
# Chuẩn bị dữ liệu huấn luyện và artifact
.\.venv\Scripts\python.exe scripts/download_training_data.py
.\.venv\Scripts\python.exe scripts/train_diabetes_model.py

# Nạp KB có sẵn từ Cypher vào Neo4j (nạp biến môi trường Neo4j trước)
Get-Content -Encoding utf8 artifacts/kb_diabet.cypher | docker compose exec -T neo4j cypher-shell -u neo4j -p $env:NEO4J_PASSWORD

# Làm mới nguồn và đoạn bằng chứng từ web/PDF, giữ thực thể/quan hệ trong Neo4j
.\.venv\Scripts\python.exe scripts/collect_corpus.py

# Đánh giá RAG từ Neo4j
.\.venv\Scripts\python.exe scripts/evaluate_retrieval.py

# Xuất script nạp dữ liệu vào artifacts/kb_diabet.cypher
.\.venv\Scripts\python.exe scripts/export_kb_cypher.py
```

Các công cụ cần cấu hình `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` và `NEO4J_DATABASE`. Kiểm thử tích hợp và notebook báo cáo cũng cần Neo4j đã có dữ liệu. Môi trường mới nạp KB từ `artifacts/kb_diabet.cypher`; `collect_corpus.py` cần KB đã có trong Neo4j vì nó đọc thực thể và quan hệ từ đó. Sau mỗi lần sửa tri thức hoặc thu thập lại, chạy `export_kb_cypher.py` để đồng bộ bản seed. Ứng dụng truy vấn dữ liệu trong Neo4j sau khi nạp.

Các đường dẫn nằm trong metadata hoặc kết quả đánh giá đã lưu phản ánh thời điểm tạo artifact, không phải cấu hình đường dẫn hiện tại.
