# Knowledge graph Neo4j về tiểu đường

Neo4j là nguồn sự thật của tri thức; `artifacts/kb_diabet.cypher` là bản seed trong Git (CI nạp file này). Ứng dụng, đánh giá RAG, kiểm thử tích hợp và báo cáo truy vấn dữ liệu trong Neo4j.

KB gồm: nguồn trong [data/corpus/sources.json](../data/corpus/sources.json) (web, PDF và bản tóm tắt PubMed, tiếng Việt và tiếng Anh: Bộ Y tế, Vinmec, WHO, CDC, NIDDK, tạp chí y khoa), các đoạn bằng chứng tự động trích và chia đoạn, và thực thể/quan hệ tuyển chọn thủ công lưu trong Neo4j. Mỗi quan hệ mang `evidence_ids` trỏ tới đoạn bằng chứng.

ID đoạn bằng chứng ổn định theo nội dung: `ev-<nguồn>-<8 ký tự sha256 của văn bản đã chuẩn hóa khoảng trắng>` (`evidence_id` trong [tools/neo4j_kb.py](../tools/neo4j_kb.py)). Trang nguồn thêm hoặc bớt đoạn khác không làm đổi ID của đoạn còn nguyên.

## Lược đồ

| Nút | Nhãn | Thuộc tính chính |
|-----|------|------------------|
| Thực thể | `:Entity` + `:Condition` / `:RiskFactor` / `:Test` / `:Intervention` | `id`, `name`, `description`, `key` (tên đặc trưng của mô hình: `BMI`, `HighBP`, `Age`…; riêng `glucose` không phải đầu vào của mô hình); `action` (chỉ ở `:Intervention`): câu nói việc cần làm |
| Bằng chứng | `:Evidence` | `id`, `text`, `section` |
| Nguồn | `:Source` | `id`, `title`, `publisher`, `year`, `url`, `lang` (`vi` hoặc `en`) |

Quan hệ giữa các thực thể: `INCREASES_RISK_OF`, `DIAGNOSES`, `REDUCES_RISK_OF`, `ADDRESSES` (can thiệp → yếu tố nguy cơ), `SHOULD_TEST_WITH`, `INCLUDES` (can thiệp lớn → can thiệp nhỏ nằm trong nó). Mỗi quan hệ mang `evidence_ids`; mỗi `Evidence` có `(:Evidence)-[:FROM]->(:Source)`. Nhờ vậy mọi khẳng định truy vấn ra đều đi kèm trích dẫn.

`REDUCES_RISK_OF` từ một can thiệp tới `type2_diabetes` có thể mang mức giảm nguy cơ đã công bố:

| Thuộc tính | Nghĩa |
|---|---|
| `effect_percent`, `effect_percent_max` | Mức giảm (%), hoặc hai đầu của khoảng |
| `effect_per` | Đơn vị nếu mức giảm tính theo từng nấc: "mỗi kg giảm được", "mỗi 5 mmHg hạ được" |
| `effect_study` | Mô tả nghiên cứu, hiện cạnh phần trăm |
| `effect_evidence_id` | Đoạn nêu con số |

Đoạn được dẫn phải nêu đúng con số (hoặc hazard ratio tương ứng), nếu không `validate_kb` báo lỗi và không nạp. Khi làm mới nguồn mà đoạn đó biến mất, mức giảm bị bỏ theo.

Có 39 nguồn: hai hướng dẫn năm 2020 của Bộ Y tế (QĐ 5481, QĐ 3087), cẩm nang của HCDC, WHO, 4 tờ thông tin tiếng Việt của NDSS (Úc), 6 bài của Vinmec và 13 bài của các bệnh viện khác và báo Sức khỏe & Đời sống, 1 trang tiếng Anh của CDC (sức khỏe tinh thần) 5 trang tiếng Anh của NIDDK (răng miệng, mắt, thận, bàng quang, lối sống), bản tin của WHO về bỏ thuốc lá và 5 bản tóm tắt nghiên cứu trên PubMed (giảm cân, vận động, rau và trái cây, huyết áp). Đoạn tiếng Anh có thêm `section_vi` và `text_vi`: bản dịch máy chỉ để tìm kiếm, không bao giờ hiện cho người dùng. Nội dung bằng chứng là văn bản trích nguyên từ các tài liệu này (đã lọc quảng cáo, liều thuốc và phác đồ), riêng các bài của bệnh viện là trang truyền thông; cần người có chuyên môn rà soát trước khi dùng ngoài mục đích học tập.

### Ngưỡng BMI đã chốt

Các con số 23 / 25 / 35 trong nguồn không mâu thuẫn, chúng nói về những việc khác nhau:

| Ngưỡng | Ý nghĩa | Nguồn |
|---|---|---|
| BMI ≥ 23 | Ngưỡng sàng lọc đái tháo đường típ 2 cho người Việt; dùng làm yếu tố nguy cơ trong KB | Bộ Y tế QĐ 5481/QĐ-BYT (2020); WHO Asia-Pacific (thừa cân 23–24,9) |
| BMI ≥ 25 | Béo phì độ I theo chuẩn châu Á; cũng là ngưỡng thừa cân theo CDC/WHO chung | WHO Asia-Pacific 2000; CDC |
| BMI ≥ 30 | Béo phì theo CDC/WHO chung; béo phì độ II theo chuẩn châu Á | CDC; WHO Asia-Pacific |
| BMI > 35 | Béo phì nặng (độ II/III quốc tế); Vinmec chỉ nói nguy cơ rất cao, không phải ngưỡng sàng lọc | Vinmec |

Quy ước của dự án: KB và phần giải thích bằng chứng dùng ngưỡng sàng lọc **23** của Bộ Y tế. Thang đo hiển thị trên giao diện ([patient_guidance.py](../tools/patient_guidance.py)) dùng phân nhóm CDC (25/30) vì mô hình được huấn luyện trên dữ liệu BRFSS của Mỹ; hai thang phục vụ hai mục đích và không dùng thay cho nhau.

## Chạy

```powershell
Copy-Item .env.example .env          # đặt NEO4J_PASSWORD
docker compose up -d neo4j           # Browser: http://localhost:7474 (NEO4J_PASSWORD phải từ 8 ký tự trở lên, nếu không container thoát ngay)
```

Python không tự nạp `.env`; cần nạp các biến môi trường trước khi chạy script.

### Nạp KB từ Cypher

Với Neo4j đang chạy và `NEO4J_PASSWORD` đã được nạp vào môi trường:

```powershell
Get-Content -Encoding utf8 artifacts/kb_diabet.cypher | docker compose exec -T neo4j cypher-shell -u neo4j -p $env:NEO4J_PASSWORD
```

Script gồm ràng buộc, nguồn, thực thể, bằng chứng và quan hệ; dùng `MERGE` để nạp lại không nhân đôi dữ liệu. Script có bước dọn phiên bản KB cũ, nên chỉ nạp vào database dành cho KB của dự án.

### Sửa thực thể và quan hệ

Sửa trực tiếp trong Neo4j Browser, ví dụ gắn thêm bằng chứng cho một quan hệ:

```cypher
MATCH (:Entity {id: 'high_bmi'})-[r:INCREASES_RISK_OF]->(:Entity {id: 'type2_diabetes'})
SET r.evidence_ids = r.evidence_ids + 'ev-who-diabetes-6dcdf201'
```

Thực thể hoặc quan hệ mới cần đủ thuộc tính như trong `kb_diabet.cypher` (`id`, nhãn, `name`, `evidence_ids`…). Sau khi sửa, chạy `export_kb_cypher.py` để cập nhật bản seed; `export_kb` kiểm tra mọi quan hệ đều trỏ tới đoạn bằng chứng còn tồn tại.

### Làm mới bằng chứng từ web/PDF

```powershell
.\.venv\Scripts\python.exe scripts/collect_corpus.py --dry-run # trích, so với KB trong Neo4j, không nạp
.\.venv\Scripts\python.exe scripts/collect_corpus.py           # nạp nguồn và bằng chứng mới
```

Script đọc thực thể và quan hệ từ Neo4j và giữ nguyên, chỉ thay nguồn và đoạn bằng chứng. Nó in số đoạn mới và số đoạn bị bỏ, cảnh báo quan hệ mất một phần bằng chứng, và dừng nếu quan hệ nào mất hết bằng chứng (gắn lại `evidence_ids` rồi chạy lại, hoặc dùng `--drop-unsupported` để bỏ quan hệ đó). Script chỉ nạp khi thu thập đủ mọi nguồn.

### Cập nhật script Cypher từ Neo4j

```powershell
.\.venv\Scripts\python.exe scripts/export_kb_cypher.py
```

Công cụ đọc Neo4j và cập nhật `artifacts/kb_diabet.cypher` để dùng khi triển khai hoặc khôi phục KB.

Sau khi sửa tri thức hoặc thu thập lại, chạy công cụ này rồi commit `artifacts/kb_diabet.cypher`.

## Truy vấn từ code

KB hiện tại (`corpus-2026-12-24`): 23 thực thể, 43 quan hệ nghiệp vụ, 381 đoạn bằng chứng, 39 nguồn; trong Neo4j là 443 nút và 424 quan hệ. Demo `--require-neo4j` đạt 16/16 ca, xem [kết quả xác minh](neo4j_verification.json) và [cách kiểm tra lại](kiem_thu_va_demo.md).

`tools/neo4j_kb.py` → `KnowledgeGraph`:

- `relations_with_evidence(entity_id)`: mọi quan hệ của một thực thể cùng bằng chứng và nguồn.
- `support_for_risk_factors(["BMI", "HighBP"])`: can thiệp và xét nghiệm gắn với các yếu tố nguy cơ theo tên đặc trưng; dùng cho RetrievalAgent.
- `interventions()`: can thiệp, yếu tố nguy cơ nó cải thiện, can thiệp nhỏ nằm trong nó và mức giảm đã công bố; [tools/measures.py](../tools/measures.py) chọn việc hợp với hồ sơ từ đây.
- `all_evidence()`: toàn bộ đoạn bằng chứng kèm nguồn, RetrievalAgent nhúng chúng để tìm ngữ nghĩa. Khi chạy ứng dụng, Neo4j là bắt buộc: thiếu `NEO4J_PASSWORD` hoặc lỗi kết nối lúc khởi tạo sẽ báo lỗi. Ứng dụng, đánh giá và báo cáo đều đọc Neo4j.
- `export_kb()`: đọc toàn bộ tri thức hiện tại trong một truy vấn để tạo báo cáo và xuất Cypher.
- `stats()`.
