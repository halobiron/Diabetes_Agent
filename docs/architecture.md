# Kiến trúc hệ đa agent hỗ trợ bệnh tiểu đường

Hệ thống có ba vai trò. **Agent chẩn đoán** chạy mô hình Deep Learning (MLP). **Agent tư vấn** dùng RAG trên cơ sở tri thức (KB) Neo4j để đưa khuyến nghị có trích dẫn. **Agent điều phối** nối hai agent trên, áp dụng bộ luật an toàn và chính sách Q-learning. Ngoài ra người dùng có thể hỏi đáp trực tiếp với KB qua chat RAG.

## Kiến trúc tổng quan

```mermaid
flowchart TD
    subgraph UI["Giao diện"]
        WEB["Next.js / API client"]
    end

    WEB -->|"hồ sơ bệnh nhân"| API["FastAPI: /v1/predict"]
    WEB -->|"câu hỏi"| CHAT["FastAPI: /v1/chat"]
    API --> ORCH

    subgraph ORCH["Agent điều phối (Orchestrator)"]
        direction TB
        SAFE["SafetyGuard: luật an toàn và xử lý xung đột"]
        POLICY["QPolicy: chọn bước hỗ trợ tiếp theo"]
        MEM["MemoryAgent: hồ sơ tương tự"]
    end

    ORCH -->|"1. chẩn đoán"| DIAG
    DIAG -->|"xác suất, mức nguy cơ, đặc trưng ảnh hưởng"| ORCH
    ORCH -->|"2. tư vấn"| ADV
    ADV -->|"khuyến nghị, giải thích, nguồn trích dẫn"| ORCH
    ORCH --> OUT["Kết quả có cấu trúc + trace theo agent"]
    OUT --> AUDIT[("logs/decisions.jsonl")]

    subgraph DIAG["Agent chẩn đoán (DiagnosisAgent)"]
        direction TB
        RM["RiskModel: MLP + LightGBM, hiệu chỉnh theo NHANES"]
        FE["FeatureExplainer: độ nhạy từng đặc trưng"]
        RM --> FE
    end

    subgraph ADV["Agent tư vấn (AdvisorAgent)"]
        direction TB
        RET["RetrievalAgent: RAG ngữ nghĩa + liên kết đồ thị"]
        REC["RecommendationAgent"]
        EXP["ExplanationAgent"]
        RET --> REC --> EXP
    end

    BRFSS[("BRFSS2015: 253.680 mẫu")] -.->|"huấn luyện"| RM

    subgraph KBS["Cơ sở tri thức"]
        NEO[("Neo4j: 23 thực thể, 43 quan hệ, 381 đoạn, 39 nguồn")]
        CHR[("Ma trận vector bge-m3 (trong bộ nhớ): 381 đoạn")]
    end

    RET <-->|"đoạn bằng chứng, liên kết yếu tố nguy cơ"| NEO
    RET <-->|"tìm theo cosine"| CHR
    CHAT --> RET
```

## Đối chiếu với tài liệu kiến trúc (`docs/pdf/project_architecture_multiagent_diabet_v1.pdf`)

PDF mô tả 8 agent; mã nguồn gộp một số vai trò thành công cụ do Orchestrator gọi. Bảng dưới nói rõ phần nào là agent thật, phần nào chỉ là thành phần, để không nhận quá mức khi vấn đáp.

| Agent trong PDF | Trong mã nguồn | Ghi chú |
|---|---|---|
| Patient Data Agent | `PatientRequest` (Pydantic) trong `api/app.py` + `RiskModel.assess` | Không phải agent riêng: kiểm tra đầu vào ở API; mục tùy chọn bỏ trống được lấy trung bình trên người cùng độ tuổi, không điền giá trị giả định. Dữ liệu sai trả HTTP 422 và dừng luồng. |
| DL Prediction Agent | `agents/diagnosis_agent.py` (`DiagnosisAgent`) | Agent thật; gọi MLP đã huấn luyện. |
| Rule-Based Agent | `tools/rules.py`, `tools/safety.py` (`SafetyGuard`) | Thành phần do Orchestrator gọi, không phải agent độc lập. |
| KG/RAG Agent | `agents/retriever.py` (`RetrievalAgent`), nằm trong `AdvisorAgent` | Agent thật. |
| Coordinator Agent | `agents/orchestrator.py` (`Orchestrator`) | Agent thật; sinh/nhận `request_id`, chạy trace. |
| Explanation Agent | `agents/explainer.py`, `agents/recommender.py` | Agent thật (qua `AdvisorAgent`). |
| Monitoring / Audit Agent | `RunLog` trong `agents/orchestrator.py` + `tools/audit_logger.py` | Không phải agent riêng: ghi vết từng bước và audit log. |
| RL Agent | `rl/` (`QPolicy`, `StateTracker`) | Chỉ huấn luyện trên môi trường mô phỏng; luật an toàn luôn có quyền ưu tiên. |

**Hợp đồng thông điệp (mục 6.1 của PDF).** Mỗi bước trong `trace.steps` mang `request_id`, `agent`, `component`, `status`, `ms`, `detail` và `version` (phiên bản mô hình cho `risk_model`/`feature_explainer`, phiên bản policy cho `support_policy`, loại KB cho `retriever`, `agents-v1` cho các bước còn lại). `trace` có thêm `request_id` và `versions`. Phần `payload` và `evidence` của thông điệp không nằm trong từng bước mà ở kết quả cuối (`retrieved_context`, `evidence_trail`, `recommendation`, `actions`). `request_id` do API sinh và truyền vào `Orchestrator.run`, nên trùng với bản ghi audit.

**Audit (mục 3 của PDF).** `logs/decisions.jsonl` ghi `request_id`, `model_version`, `versions`, `total_ms`, trạng thái và thời gian từng bước, danh sách thành phần lỗi (`degraded`) và `evidence_status`, bên cạnh mức rủi ro, xác suất và hướng xử trí.

**Không kê thuốc, không nêu liều (mục 10 của PDF).** Kho tri thức giữ nguyên văn tài liệu gốc (trừ các câu bị loại bằng `exclude` trong `sources.json`), trong đó có liều khởi đầu của metformin và lúc nào giảm liều. `RetrievalAgent` đánh dấu các đoạn có hướng dẫn liều (`is_dosing_text`) và không bao giờ trả chúng cho người dùng, cả ở luồng đánh giá lẫn chat. Một đoạn bị coi là có liều khi chữ "liều" đi cùng con số trong một câu, khi nói tăng, giảm hay chỉnh liều, hoặc khi có số đơn vị. Số đoạn bị loại hiện có trong `trace.withheld_dosing_passages` của `/v1/chat`.

## Liên hệ với kiến trúc phân cấp trong bài báo

Dự án lấy cảm hứng từ kiến trúc Main Agent, Work-Agents và State Tracker, nhưng chỉ ở quy mô một bệnh. Agent điều phối đóng vai Main Agent, hai agent chẩn đoán và tư vấn cùng bộ luật là các work-agent, `StateTracker` là State Tracker, và reward có thành phần entropy reduction. Dự án không có nhiều bộ phân loại bệnh con và không có hội thoại mô phỏng nhiều bệnh như bài báo.

## Luồng xây dựng cơ sở tri thức

```mermaid
flowchart LR
    SEED["artifacts/kb_diabet.cypher: bản seed trong Git"] -->|"cypher-shell"| NEO[("Neo4j: 23 thực thể, 43 quan hệ tuyển chọn")]
    SRC["data/corpus/sources.json: 39 nguồn (Bộ Y tế, HCDC, WHO, CDC, NIDDK, NDSS, PubMed, các bệnh viện, Sức khỏe & Đời sống)"] --> COL["scripts/collect_corpus.py: tải, làm sạch, chia đoạn, dịch máy đoạn tiếng Anh để tìm kiếm"]
    NEO -->|"thực thể và quan hệ hiện có"| COL
    COL -->|"381 đoạn, ID theo nội dung"| NEO
    NEO -->|"export_kb_cypher.py"| SEED
    NEO --> EMB["bge-m3 (GPU nếu có)"] --> CHR
```

## Các thành phần

| Thành phần | Vai trò và mã nguồn |
|---|---|
| Dữ liệu và huấn luyện | 253.680 mẫu, 21 đặc trưng BRFSS; chia train/validation/test 60/20/20; `models/training_pipeline.py`, `models/mlp.py`. Chọn mô hình và ngưỡng bằng validation, đánh giá cuối trên test. |
| **Agent chẩn đoán** | `agents/diagnosis_agent.py`. Gọi `RiskModel.assess` (MLP + LightGBM, hiệu chỉnh theo NHANES), phân mức nguy cơ theo `risk_bands` của mô hình và gọi `FeatureExplainer`. Mô hình lỗi thì không trả xác suất giả; chỉ phần giải thích đặc trưng có phương án dự phòng. |
| **Agent tư vấn** | `agents/advisor_agent.py`. Gọi `RetrievalAgent` (RAG + KB), `RecommendationAgent`, `ExplanationAgent`. Lỗi truy xuất thì giữ bằng chứng trước đó; lỗi tạo văn bản thì dùng nội dung cố định. |
| **Agent điều phối** | `agents/orchestrator.py`. Gọi lần lượt hai agent, truyền kết quả giữa chúng, chạy `SafetyGuard`, cho các thành phần bất đồng trao đổi (`agents/dialogue.py`), chạy `QPolicy` tối đa 2 bước, và ghi lỗi thành phần vào `degraded`. Mỗi bước trong `trace.steps` có trường `agent` cho biết agent nào thực hiện. |
| RiskModel | `models/risk_model.py` nạp `artifacts/risk_model.joblib` (MLP + LightGBM) và `artifacts/nhanes_adjustment.json` (hiệu chỉnh theo xét nghiệm, thêm tiền sử gia đình), trả xác suất, nhãn theo ngưỡng và mức rủi ro. Glucose không thuộc đầu vào mô hình BRFSS. |
| RetrievalAgent | `agents/retriever.py` dùng `BAAI/bge-m3` (fp16 khi có GPU), chỉ mục vector numpy trong bộ nhớ và liên kết đồ thị để xếp hạng bằng chứng. Hàm `retrieve` phục vụ luồng chẩn đoán; hàm `ask` phục vụ chat và trả cả vết truy xuất. Chi tiết: [giải thích RAG](rag_giai_thich.md). |
| KB | `tools/neo4j_kb.py`: `KnowledgeGraph` truy vấn Neo4j cho ứng dụng, đánh giá RAG, kiểm thử tích hợp và báo cáo. Neo4j là nguồn sự thật; `collect_corpus.py` làm mới nguồn và đoạn bằng chứng từ web/PDF, giữ thực thể và quan hệ tuyển chọn trong Neo4j. KB gồm 23 thực thể, 43 quan hệ, 381 đoạn bằng chứng, 39 nguồn (26 tiếng Việt, 13 tiếng Anh; 7 nguồn đọc từ PDF: Bộ Y tế, HCDC, NDSS). Mỗi nguồn có `lang`, và câu trả lời tiếng Việt đánh dấu đoạn trích từ nguồn tiếng Anh. Đoạn tiếng Anh có thêm `text_vi`, bản dịch máy chỉ dùng để tìm kiếm (`tools/translation.py`). `artifacts/kb_diabet.cypher` là bản seed trong Git để dựng/nạp lại KB; `export_kb_cypher.py` cập nhật nó từ Neo4j. |
| Chat RAG | `POST /v1/chat` trong `api/app.py` và panel "Hỏi đáp" trong `web/components/risk-console/chat.tsx`. Tình huống nguy hiểm (ý định tự hại, dấu hiệu cấp cứu, đường huyết rất cao/thấp, dùng nhầm hoặc quá liều, tự ngưng thuốc) được `tools/chat_triage.py` nhận ra trước khi tìm tài liệu và nhận câu trả lời cố định. Việc nhận diện là một bộ phân loại (hồi quy logistic trên vector bge-m3 của câu hỏi) học từ các câu ví dụ trong `data/chat_intents.json`; muốn dạy cách nói mới thì thêm câu vào đó. Riêng con số đường huyết được đọc bằng mẫu để so với ngưỡng 70 và 300 mg/dL. Câu hỏi về liều thuốc cũng vậy: hệ thống nói không tư vấn liều và khuyên hỏi bác sĩ hoặc dược sĩ. Câu gõ không dấu được `tools/accents.py` khôi phục dấu. Còn lại trả câu trả lời có trích dẫn, nói rõ khi tài liệu không nhắc đến điều được hỏi, và từ chối khi không đoạn nào đạt ngưỡng liên quan 0,55 (`CHAT_MIN_RELEVANCE`; luồng đánh giá bệnh nhân dùng 0,5, xem [đánh giá truy xuất](danh_gia_truy_xuat_va_do_tre.md)). |
| SafetyGuard và luật | `tools/safety.py`, `tools/rules.py`: cảnh báo, mức chuyển tuyến, xử lý xung đột và điểm chất lượng dữ liệu. Luật có quyền ưu tiên so với dự đoán và policy RL. |
| QPolicy và StateTracker | `rl/policy.py`, `rl/environment.py`, `rl/state_tracker.py`: Q-learning lưu tại `artifacts/support_policy.json`; chọn truy xuất thêm, khuyến nghị hoặc chuyển bác sĩ. Reward gồm điểm phân loại mức xử trí và phần thưởng giảm entropy khi thu thập thông tin; `StateTracker` gom trạng thái cho policy. Huấn luyện bằng phản hồi mô phỏng. |
| RecommendationAgent | `agents/recommender.py` nhận bằng chứng, lịch sử, tác động đặc trưng, kết quả luật và các can thiệp hợp với hồ sơ (`tools/measures.py`) để soạn một danh sách việc nên làm (`actions`). Mức giảm nguy cơ và nguồn lấy từ KB; LLM viết cách thực hiện, không được tự thêm phần trăm. Có số đo nguy hiểm hoặc đánh giá theo triệu chứng thì không đưa mức giảm. Dùng Gemini khi có `GEMINI_API_KEY`, văn bản dự phòng khi không có key hoặc lỗi LLM. |
| ExplanationAgent | `agents/explainer.py` chạy sau cùng để giải thích theo kết quả luật và trạng thái bằng chứng cuối; hỗ trợ LLM và văn bản dự phòng. |
| FeatureExplainer | `tools/explainability.py`: độ nhạy đối với mô hình hiện tại; đánh dấu trường tự điền. |
| MemoryAgent | `memory/store.py`: lưu dự đoán và tìm hồ sơ tương tự bằng khoảng cách các chỉ số; `outcome_confirmed=false`, không coi dự đoán cũ là kết quả bệnh đã xác nhận. |
| API và giao diện | `api/app.py`, `web/`: kiểm tra dữ liệu, dự đoán, chat, hiển thị đánh giá/bằng chứng/lịch sử/hỏi đáp. API ghi audit bằng `tools/audit_logger.py`. |

## Trình tự xử lý một yêu cầu

1. API kiểm tra dữ liệu; RiskModel chuẩn hóa, tính BMI khi cần và ghi nhận trường tự điền.
2. **Agent chẩn đoán:** RiskModel dự đoán; hệ thống xác định nhãn nhị phân và mức rủi ro theo ngưỡng của mô hình, rồi tính độ nhạy của đặc trưng.
3. **Agent điều phối** tìm ca tương tự. **Agent tư vấn** truy xuất bằng chứng KB/RAG.
4. Đánh giá trạng thái bằng chứng, áp dụng bộ luật, sau đó Agent tư vấn tạo khuyến nghị.
5. Nếu có policy, Agent điều phối chạy tối đa 2 bước. Tìm thêm bằng chứng thực sự gọi lại Agent tư vấn, luật và khuyến nghị.
6. Luật giữ quyền ưu tiên: policy không được hạ mức chuyển tuyến đã được luật yêu cầu.
7. Agent tư vấn giải thích kết quả cuối; MemoryAgent lưu dự đoán. API ghi audit và trả kết quả cho giao diện.

Lỗi thành phần tùy chọn có nội dung dự phòng và được công bố trong `degraded`. Lỗi bộ luật yêu cầu bác sĩ đánh giá; lỗi mô hình không tạo xác suất giả. `confidence_score` là điểm chất lượng dữ liệu theo heuristic, không phải độ tin cậy thống kê.

## Cấu hình và đánh giá

- Bắt buộc cấu hình `NEO4J_PASSWORD` và kết nối được Neo4j theo `NEO4J_URI`. Nạp `artifacts/kb_diabet.cypher` vào Neo4j trước khi chạy ứng dụng, đánh giá hoặc kiểm thử tích hợp. Biến môi trường phải được nạp từ `.env` trước khi chạy script; kiểm thử và notebook báo cáo tự nạp `.env` của dự án.
- Bắt buộc có mô hình đã huấn luyện tại `MODEL_ARTIFACT_PATH` và `nhanes_adjustment.json` cùng thư mục. Thiếu một trong hai thì khởi tạo báo lỗi. Dữ liệu BRFSS nằm ở `data/train/`, câu hỏi đánh giá RAG ở `data/eval/`; tri thức đã xử lý nằm trong Neo4j.
- Không có khóa LLM (`GEMINI_API_KEY`): vẫn chạy được dự đoán, KB/RAG, chat (ghép câu trích), luật, policy, memory và hai agent tạo văn bản bằng nội dung dự phòng.
- Kết quả kiểm tra mô hình hiện tại: xem [model card](../artifacts/model_card.md).
- RL dùng phản hồi mô phỏng; xem [môi trường và đánh giá policy](reinforcement_learning.md).
- Cách chạy và bằng chứng kiểm tra: [kiểm thử và demo](kiem_thu_va_demo.md), [KB Neo4j](neo4j_kb.md), [giải thích RAG](rag_giai_thich.md).
- Luồng bổ sung dữ liệu tương tác và thang chỉ số có nguồn: [hỏi bổ sung và thang đo](hoi_bo_sung_va_thang_do.md). API trả thêm `measurement_scales`; web hỏi từng mục chưa trả lời rồi tính lại trong một lượt.
