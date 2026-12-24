# RAG truy xuất cơ sở tri thức như thế nào

Tài liệu này dùng để trả lời câu hỏi "RAG và KB liên quan với nhau ra sao" khi demo.

## 1. KB chứa gì

KB được xây từ 39 tài liệu y khoa: hai hướng dẫn năm 2020 của Bộ Y tế (QĐ 5481 về ĐTĐ típ 2, QĐ 3087 về tiền ĐTĐ), cẩm nang của HCDC, bản tóm tắt của WHO (tiếng Anh), 4 tờ thông tin tiếng Việt của NDSS (Úc), 6 bài của Vinmec và 13 bài của các bệnh viện khác và báo Sức khỏe & Đời sống (ăn uống, thai kỳ, bàn chân, insulin, vắc xin, đi máy bay), 1 trang tiếng Anh của CDC về sức khỏe tinh thần, 5 trang tiếng Anh của NIDDK (răng miệng, mắt, thận, bàng quang, lối sống), bản tin của WHO về bỏ thuốc lá và 5 bản tóm tắt nghiên cứu trên PubMed (giảm cân, vận động, rau và trái cây, huyết áp).

| Thành phần | Số lượng | Lưu ở đâu | Vai trò |
|---|---|---|---|
| Đoạn bằng chứng (`Evidence`) | 381 | Neo4j (vector giữ trong bộ nhớ) | Văn bản gốc để trích dẫn |
| Thực thể (`Entity`) | 23 | Neo4j | Bệnh, yếu tố nguy cơ, xét nghiệm, can thiệp |
| Quan hệ | 43 | Neo4j | Nối thực thể với nhau, mỗi quan hệ trỏ về đoạn bằng chứng |
| Nguồn (`Source`) | 39 | Neo4j | Tên, nhà xuất bản, năm, đường dẫn |

Hai nơi lưu có hai việc khác nhau:
- **Chỉ mục vector trong bộ nhớ:** 381 vector bge-m3 cho các đoạn; chat dùng thêm 1.264 vector cho từng cặp câu của đoạn tiếng Việt và 707 vector cho bản dịch của đoạn tiếng Anh, dựng lúc khởi động, tìm đoạn văn có nghĩa gần với câu hỏi bằng một phép nhân ma trận.
- **Nguồn web, PDF và đa ngôn ngữ:** đoạn từ web và từ PDF (Bộ Y tế, HCDC, NDSS) cùng nằm trong một chỉ mục; bge-m3 là mô hình đa ngôn ngữ nhưng chấm đoạn khác ngôn ngữ với câu hỏi thấp hơn khoảng 0,046 điểm. Vì vậy lúc thu thập, mỗi đoạn tiếng Anh được dịch máy sang tiếng Việt (`VietAI/envit5-translation`) và chat tìm trên cả hai bản. Mỗi nguồn lưu `lang`; đoạn không phải tiếng Việt được đánh dấu "(nguồn tiếng Anh)" trong câu trả lời và bằng nhãn EN ở giao diện. Người dùng luôn thấy nguyên văn, không thấy bản dịch máy, vì bản dịch có thể sai.
- **Neo4j (đồ thị):** cho biết yếu tố nguy cơ nào dẫn tới can thiệp hay xét nghiệm nào, và đoạn bằng chứng nào chứng minh quan hệ đó.

## 2. Luồng truy xuất

```
Câu hỏi
  │ 0. câu không dấu: khôi phục dấu theo từ và cặp từ trong KB (chỉ chat)
  │ 1. nhúng bằng BAAI/bge-m3 (GPU: fp16)
  ▼
Ma trận vector: độ tương đồng cosine với 381 đoạn; ở chat, lấy điểm cao hơn
giữa cả đoạn và cặp câu khớp nhất trong đoạn
  │ 2. bỏ đoạn có điểm < 0.55 (chat; luồng bệnh nhân 0.5)
  ▼
Đoạn còn lại ──────────────┐
  │                        │ 3. nhận ra yếu tố nguy cơ trong câu hỏi bằng
  │                        │    tên + `aliases` của RiskFactor trong Neo4j
  │                        │    ("mập", "bố mẹ", ...)
  │                        ▼
  │                  Neo4j: yếu tố -INCREASES_RISK_OF→ bệnh
  │                         yếu tố ← can thiệp/xét nghiệm
  │                         (dùng cả hai loại liên kết)
  ▼                        ▼
4. đoạn có liên kết đồ thị được cộng 0.03 điểm; đoạn chung với câu hỏi
   một từ hiếm (có trong tối đa 5 đoạn) được cộng 0.05; đoạn tiếng Việt
   được cộng 0.03 vì người đọc hiểu trực tiếp
  ▼
5. xếp theo điểm cuối, lấy tối đa 5 đoạn
  ▼
6. viết câu trả lời, đánh số [n] kèm nguồn. Có GEMINI_API_KEY thì LLM viết từ
   các đoạn ở bước 5 (mục 2.1). Nếu không, ghép từ 3 đoạn đầu:
   mỗi đoạn chỉ trích các câu gần câu hỏi nhất (khoảng 320 ký tự),
   phần bị lược đánh dấu "…"; câu "Tuy nhiên…" luôn đi kèm câu nó giới hạn.
   Câu hỏi nằm trong bài viết không được trích. Nếu KB không hề nhắc đến điều được hỏi,
   câu mở đầu nói rõ như vậy
```

Lý do và số đo của từng bước: [đánh giá truy xuất, mục 3 và 4](danh_gia_truy_xuat_va_do_tre.md).

**Vì sao chỉ cộng 0.03 (luồng bệnh nhân vẫn cộng 0.15).** Điểm cosine của các đoạn đúng chủ đề nằm sát nhau (10 đoạn đầu của câu "Béo phì ảnh hưởng đến nguy cơ tiểu đường thế nào?" chỉ cách nhau khoảng 0.05). Với mức cộng 0.15, mọi đoạn có liên kết đồ thị đều vượt lên trên đoạn khớp nghĩa nhất.

Nếu không có đoạn nào đạt ngưỡng, hệ thống từ chối trả lời thay vì bịa. Các ngưỡng là điểm cosine của bge-m3 và chỉ có nghĩa với model này: chat dùng **0.55**, luồng bệnh nhân dùng 0.5. Ở 0.55, 7/8 câu ngoài phạm vi bị từ chối (câu về cúm mùa lọt qua từ khi KB có bài về vắc xin, được đánh dấu bằng chứng hạn chế).

### 2.1. Sinh câu trả lời bằng LLM

`agents/chat_answer.py` gửi câu hỏi và các đoạn đã chọn cho Gemini. Câu trả lời chỉ được hiện khi:
- mỗi dòng trích dẫn ít nhất một đoạn có thật;
- mọi con số trên dòng có trong đoạn được dẫn hoặc trong câu hỏi;
- không có hướng dẫn liều thuốc.

Không đạt, lỗi gọi dịch vụ hoặc thiếu khóa thì dùng câu trả lời ghép câu trích. LLM trả lời rằng các đoạn không đáp được câu hỏi thì câu trả lời nói rõ như vậy. LLM không được gọi khi câu hỏi thuộc nhóm nguy hiểm, liều thuốc, tự ngưng thuốc, hoặc tài liệu không nhắc đến điều được hỏi. Trường `trace.generation` cho biết câu trả lời do mô hình nào viết (`extractive` là ghép câu trích). Câu hỏi được gửi tới dịch vụ Gemini.

## 3. Ví dụ đã chạy thật

| Câu hỏi | Điểm cao nhất | Yếu tố nhận ra | Kết quả |
|---|---|---|---|
| Béo phì có làm tăng nguy cơ tiểu đường không? | 0.83 | BMI | [1] là đoạn "càng nhiều mô mỡ… tế bào càng đề kháng insulin" (đo lại 11/11/2026) |
| Chẩn đoán đái tháo đường bằng xét nghiệm nào? | 0.83 | không | Trích đoạn về xét nghiệm đường huyết lúc đói, A1C |
| Hút thuốc lá ảnh hưởng thế nào? | 0.71 | Smoker | Đoạn "hút thuốc làm tăng nguy cơ kháng insulin" lên đầu |
| Cách nấu phở bò ngon | 0.24 | không | Từ chối |

## 4. Vì sao dùng cả vector lẫn đồ thị

- Chỉ dùng vector: tìm được đoạn "gần nghĩa" nhưng không biết đoạn nào là bằng chứng cho một quan hệ y khoa cụ thể.
- Thêm đồ thị: đoạn được chính quan hệ trong KB trích dẫn (ví dụ `Hút thuốc lá` → `Bỏ thuốc lá`) được ưu tiên, nên câu trả lời bám theo cấu trúc tri thức đã được kiểm duyệt.

## 5. Giới hạn cần nói thật khi bảo vệ

- Câu trả lời do LLM viết có thể diễn đạt lệch ý đoạn nguồn (bộ kiểm tra chỉ soát trích dẫn, con số, liều thuốc), kể cả khi dịch ý từ nguồn tiếng Anh. Câu trả lời ghép câu trích (khi không có LLM) giữ nguyên văn nhưng rời rạc hơn. Chưa có đánh giá độ trung thành trên tập lớn.
- Hệ thống không phân biệt câu hỏi "ảnh hưởng thế nào" với câu hỏi "nên làm gì": nó dùng mọi liên kết đồ thị của yếu tố nguy cơ. Đã thử nhận ý định bằng từ khóa và bằng embedding, nhưng không cách nào cho câu trả lời tốt hơn (xem [đánh giá truy xuất, mục 4](danh_gia_truy_xuat_va_do_tre.md)). Vì vậy, với câu hỏi "nên làm gì", đôi khi một đoạn nói về nguy cơ chen vào top 3.
- Yếu tố nguy cơ được nhận ra bằng alias trong KB, khớp nguyên từ. Trên bộ kiểm tra độc lập, alias nhận đúng 22/30 yếu tố; còn sót các cách nói như "cao máu", "70 ký", "150/95". Bổ sung alias là sửa dữ liệu KB, không phải sửa code.
- Độ liên quan chỉ do embedding quyết định. Bộ câu hỏi đánh giá do nhóm tự soạn, chưa có bác sĩ duyệt.
- KB nhỏ (39 nguồn), không thay thế tư vấn y tế.
- Ngưỡng BMI trong KB là 23 kg/m² theo Bộ Y tế. Các bài Vinmec còn nêu 25 và 35 cho các mục đích khác.

## 6. Cách chạy

- API: `POST /v1/chat` với `{"question": "..."}`. Kết quả gồm `answer`, `citations`, `status` và `trace` (các bước ở mục 2 kèm số liệu).
- Giao diện: panel **Hỏi đáp** trong giao diện Next.js (`web/components/risk-console/chat.tsx`, gọi qua `web/app/api/chat/route.ts`), mục "Cách hệ thống truy xuất" hiện cùng vết này.
- Mã: `RetrievalAgent.ask` trong [agents/retriever.py](../agents/retriever.py).
