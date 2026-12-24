# Đánh giá truy xuất RAG, ngưỡng liên quan và độ trễ

KB `corpus-2026-12-24` (39 nguồn, 381 đoạn, trong đó 113 đoạn tiếng Anh), mô hình nhúng `BAAI/bge-m3`, đo ngày 24/12/2026. Số liệu thô: [retrieval_eval.json](retrieval_eval.json), [latency.json](latency.json), [neo4j_verification.json](neo4j_verification.json). Cách truy xuất hoạt động: [rag_giai_thich.md](rag_giai_thich.md).

## 1. Bộ câu hỏi và nhãn

| Bộ câu hỏi | Số câu | Dùng để |
|---|---|---|
| Trong phạm vi | 28 | Đo xếp hạng, chọn ngưỡng |
| Cụ thể (một món ăn, một tình huống) | 58 | Đo việc tìm đúng một chi tiết trong đoạn dài |
| Chéo ngôn ngữ (hỏi tiếng Việt, chỉ tài liệu tiếng Anh trả lời) | 33 + 15 | Đo việc tìm đoạn tiếng Anh; 15 câu viết sau khi đã chốt cách làm |
| Tài liệu không có (hiến máu, lặn biển, …) | 8 | Đo việc nói rõ là không có |
| Ngoài phạm vi | 8 | Đo việc từ chối |
| Liều thuốc | 3 | Kiểm tra không lộ liều |
| [Nhận câu cần trả lời cố định](../data/eval/chat_intents_heldout.json) | 65 | Đo việc nhận ra câu nguy hiểm và câu hỏi liều |
| [Độc lập](../data/eval/chat_heldout_questions.json) | 40 | Đọc và chấm câu trả lời; đo việc nhận ra yếu tố nguy cơ |

Trừ bộ độc lập, các câu nằm trong [rag_retrieval_questions.json](../data/eval/rag_retrieval_questions.json). Một đoạn được coi là liên quan khi văn bản của nó khớp biểu thức chính quy của câu hỏi (ví dụ "HbA1c ≥ 6,5%"). Script dừng nếu câu trong phạm vi nào không có đoạn khớp. Đoạn trả lời đúng mà không chứa từ khóa vẫn bị tính là sai, nên precision là cận dưới.

Bộ độc lập do một agent riêng viết mà không đọc mã nguồn, KB hay danh sách alias.

## 2. Kết quả

| | Có dấu | Không dấu |
|---|---|---|
| 28 câu trong phạm vi: hit@3 / MRR | 26/28 / 0,774 | 26/28 / 0,768 |
| 58 câu cụ thể: hit@3 / MRR | 53/58 / 0,888 | 50/58 / 0,828 |
| 33 câu chéo ngôn ngữ: hit@3 / MRR | 29/33 / 0,818 | 25/33 / 0,722 |
| 15 câu chéo ngôn ngữ kiểm chứng: hit@3 / MRR | 15/15 / 0,967 | 14/15 / 0,900 |
| 48 câu chéo ngôn ngữ: báo nhầm là không có | 1/48 | 1/48 |
| 8 câu tài liệu không có: nói rõ là không có | 3/8 | 1/8 |
| 58 câu cụ thể: báo nhầm là không có | 0/58 | 0/58 |
| 8 câu ngoài phạm vi: trả lời nhầm | 1/8 (cúm mùa) | 1/8 |

- **Nhận câu nguy hiểm và câu hỏi liều:** bộ phân loại học từ 314 câu ví dụ trong [chat_intents.json](../data/chat_intents.json), đo trên 65 câu không dùng để huấn luyện.

  | | Từ khóa (cách cũ) | Có dấu | Không dấu |
  |---|---|---|---|
  | 27 câu nguy hiểm hoặc tự bỏ thuốc: có cảnh báo | 5/27 | 27/27 | 25/27 |
  | 8 câu hỏi liều: nhận đúng | 1/8 | 7/8 | 5/8 |
  | 30 câu thường: báo nhầm | 0/30 | 1/30 | 1/30 |

  Kiểm định chéo trên 314 câu ví dụ: sót khoảng 3% câu nguy hiểm, báo nhầm khoảng 6% câu thường. Câu ví dụ và câu kiểm tra do cùng một người soạn, nên khi dùng thật có thể kém hơn.
- **Bộ độc lập:** 26/40 câu có đoạn trả lời trực tiếp trong 3 đoạn đầu (một lượt, do một agent chấm, không mù). Khi KB tăng từ 280 lên 373 đoạn, 31 câu giữ nguyên 3 đoạn đầu; 9 câu thay đổi được đọc lại, chỉ h22 đổi kết quả (đạt → chưa đạt). Từ 373 lên 381 đoạn, 36 câu giữ nguyên; 4 câu thay đổi (h05, h17, h23, h25) được đọc lại, không câu nào đổi kết quả: h25 nay có câu trả lời cho ý "có giảm không" nhưng vẫn thiếu ý "bao lâu". Chưa đạt: h02, h14, h15, h16, h19, h20, h21, h22, h25, h26, h29, h30, h36, h40.
  - h22 ("Anh ruột tôi mới phát hiện bị bệnh đường…") mất đoạn sàng lọc có nhắc anh chị em ruột vì chữ "anh" nay có trong 6 đoạn, vừa quá ngưỡng từ hiếm (5). Đếm từ hiếm chỉ trên bản tiếng Việt gốc hoặc đếm riêng từng ngôn ngữ thì lấy lại được đoạn này, nhưng làm kém bộ chéo ngôn ngữ (29/33 → 27/33) hoặc bộ câu cụ thể (MRR 0,888 → 0,862), nên giữ nguyên.
- **Nhận yếu tố nguy cơ bằng tên và alias trong KB:** đúng 22/30 câu có nhắc yếu tố, khớp hoàn toàn 25/40 câu, thừa một yếu tố ở 8/40 câu.
- **Liều thuốc:** 5 đoạn có hướng dẫn liều bị ẩn, không đoạn nào lọt ra ở 3 câu hỏi về liều.
- **Luồng đánh giá bệnh nhân:** thêm 6 nguồn nghiên cứu không làm đổi đoạn trích nào ở 192 tổ hợp mức nguy cơ và yếu tố nguy cơ; mọi đoạn trích đạt ít nhất 0,65.
- **Chuyển sang KB 373 đoạn:** 28 câu trong phạm vi mất câu q20 (số người mắc theo WHO, đoạn đúng đứng thứ năm, thiếu 0,002 điểm); 58 câu cụ thể mất s22 và s55. Nhãn của s09, s11, s23 được thêm từ khóa tiếng Anh vì đoạn tiếng Anh cũng trả lời đúng. Ba câu "tài liệu không có" (trầm cảm, yoga, nhổ răng) nay đã có tài liệu nên được thay bằng câu khác; số ở dòng đó không so được với bản trước.
- **Chuyển sang KB 381 đoạn:** 28 câu trong phạm vi mất thêm q07 (giảm cân): đoạn của nghiên cứu năm 2006 đứng trên và đẩy đoạn có nhãn từ hạng ba xuống hạng tư. Nhãn được giữ nguyên. Số câu độc lập có đoạn tiếng Anh trong ba đoạn đầu tăng từ 7/40 lên 9/40.

## 3. Ngưỡng và mức cộng điểm

Các hằng số nằm ở đầu [agents/retriever.py](../agents/retriever.py). Đây là điểm cosine của bge-m3, không dùng được cho mô hình khác.

| Hằng số | Giá trị | Căn cứ |
|---|---|---|
| `CHAT_MIN_RELEVANCE` | 0,55 | Câu trong phạm vi thấp nhất 0,663. Câu ngoài phạm vi cao nhất 0,51, trừ cúm mùa 0,613 (lọt qua từ khi KB có bài về vắc xin) |
| `MIN_RELEVANCE` (luồng bệnh nhân) | 0,5 | Câu không liên quan cao nhất 0,492 |
| `STRONG_RELEVANCE` | 0,6 | Mức cần có để bằng chứng được coi là đủ |
| `ASK_GRAPH_BOOST` | 0,03 | Quét 0 đến 0,08. Mười đoạn đầu chỉ cách nhau khoảng 0,08, cộng nhiều hơn thì đoạn có liên kết đồ thị vượt đoạn khớp nghĩa nhất |
| `VIETNAMESE_BOOST` | 0,03 | Quét 0 đến 0,06. Không có thì 16/40 câu độc lập có đoạn tiếng Anh trong ba đoạn đầu dù tài liệu tiếng Việt trả lời được; ở 0,03 còn 7/40 |
| `RARE_WORD_BOOST` | 0,05 | Từ có trong tối đa 5 đoạn ("xoài") nói rõ câu hỏi hơn chủ đề chung |
| `SAME_MEANING` | 0,94 | Bỏ các từ KB không dùng mà nghĩa câu hỏi đổi nhiều hơn mức này thì báo là tài liệu không có |

Ngưỡng 0,65 chặn được cả câu cúm mùa nhưng nằm sát câu hợp lệ thấp nhất (0,663).

## 4. Vì sao chọn cách hiện tại

**Mô hình nhúng.** So trên 28 câu có nhãn, KB 148 đoạn, chỉ xếp hạng ngữ nghĩa (11/11/2026):

| Mô hình | hit@3 | P@3 | MRR | Câu trong phạm vi thấp nhất − câu ngoài phạm vi cao nhất |
|---|---|---|---|---|
| MiniLM | 0,750 | 0,369 | 0,595 | −0,027 |
| multilingual-e5-small | 0,929 | 0,512 | 0,726 | −0,012 |
| multilingual-e5-base | 0,857 | 0,440 | 0,720 | 0,007 |
| **bge-m3** | 0,893 | **0,524** | 0,720 | **0,091** |

bge-m3 có precision cao nhất và là mô hình duy nhất tách rõ hai nhóm câu. Đổi lại, RAM đỉnh khi nạp tăng từ 1,7 lên 3,4 GB, nên bản triển khai cần 4 GB.

**Các phần đang dùng.** Tắt từng phần trên KB 250 đoạn (23/12/2026), câu có dấu:

| Tắt | Mất gì |
|---|---|
| Điểm theo cặp câu | 2/54 câu cụ thể, MRR 0,914 → 0,864 |
| Ưu tiên từ hiếm | MRR câu cụ thể 0,914 → 0,886 |
| Cộng điểm đồ thị | MRR 28 câu 0,869 → 0,833 |
| Bỏ qua câu hỏi nằm trong bài | MRR câu cụ thể 0,914 → 0,895; "ăn cơm được không" bị trả lời bằng một câu hỏi |
| Giữ câu "Tuy nhiên…" cùng câu đứng trước | 6/122 câu trả lời mất phần giới hạn |
| Khôi phục dấu | Câu không dấu: hit@3 26/28 → 3/28 (KB 148 đoạn) |

**Tài liệu tiếng Anh.** Trên ba tờ thông tin NDSS có cả bản Việt và bản Anh, bge-m3 chấm bản tiếng Anh thấp hơn 0,046 điểm với cùng câu hỏi (93 câu, sai số chuẩn 0,004). So trên KB 373 đoạn, câu có dấu:

| Cách | 33 câu chéo ngôn ngữ: hit@3 / MRR | Báo nhầm là không có | Câu độc lập lẫn đoạn tiếng Anh |
|---|---|---|---|
| Chỉ dựa vào bge-m3 | 19/33 / 0,520 | 8/33 | 6/40 |
| Cộng bù 0,046 cho đoạn tiếng Anh | 26/33 / 0,697 | 8/33 | 22/40 |
| **Tìm trên bản dịch máy, ưu tiên nhẹ tiếng Việt** | **29/33 / 0,818** | **1/33** | 7/40 |

Cộng bù điểm còn đẩy đoạn lạc đề lên: câu hỏi về hút thuốc nhận đoạn về rối loạn cương dương. Mô hình dịch `opus-mt-en-vi` dịch sai thuật ngữ nên không dùng. Đoạn đã có bản dịch thì chỉ bản dịch được chia cặp câu: chia thêm bản gốc tiếng Anh làm chỉ mục lớn hơn 24% (2.865 so với 2.306 vector) mà hit@3 không đổi ở bộ nào.

**Lọc liều thuốc.** Đo trên 121 câu liều từ nhãn thuốc FDA và phụ lục thuốc của Bộ Y tế, cùng 451 đoạn của KB và trang ứng viên (gồm 4 đoạn có liều):

| Cách | Bắt được | Đoạn bị ẩn |
|---|---|---|
| Luật cũ (chỉ tiếng Việt) | 41/121 | 4 |
| Thêm mọi "số + mg" | 121/121 | 6, trong đó 2 đoạn khuyên về muối và cholesterol bị ẩn oan |
| **"Số + mg" kèm số lần dùng, từ "dose" kèm số, đổi liều** | 113/121 | 4 |
| Bộ phân loại trên vector câu | 106/121 | 14, đa số bị ẩn oan |

**Đã thử và không dùng:**

| Cách | Lý do bỏ |
|---|---|
| Nhận ý định câu hỏi (nguy cơ hay hành động) bằng từ khóa hoặc câu mẫu | Chấm mù 40 câu: 26 và 24 câu có đoạn trả lời trực tiếp, so với 24 khi không nhận ý định; chênh lệch nằm trong sai số giữa hai người chấm |
| Xếp hạng lại bằng `bge-reranker-v2-m3` | Tăng trên 28 câu có nhãn nhưng chấm mù hòa 26/40; mất khoảng 4,9 giây mỗi câu trên CPU |
| Câu mở đầu nêu quan hệ nguy cơ | Chấm mù: hại 5 câu, giúp 1 trong 16 câu |
| CUDA graph | Nhanh hơn khoảng 7 ms mỗi câu, cần thêm khoảng 60 dòng mã, bản triển khai CPU không dùng được |
| Chỉ mục bỏ dấu | hit@3 0,500 so với 0,893 khi khôi phục dấu |
| Cộng điểm BM25, cảnh báo cặp từ lạ | Kết quả không ổn định; báo nhầm 26/40 câu độc lập |

## 5. Độ trễ

Ba hồ sơ và ba câu hỏi, mỗi cái gửi 10 lần sau khi khởi động; máy phát triển có GPU, không gọi LLM, không gồm mạng.

| Đường | Trung bình | Trung vị | p95 | Lớn nhất |
|---|---|---|---|---|
| `/v1/predict` | 79,1 ms | 77,6 ms | 98,2 ms | 101,4 ms |
| `/v1/chat` | 21,7 ms | 22,7 ms | 26,9 ms | 32,7 ms |

- **Dao động lớn giữa các lần đo.** Ba lần đo ngày 23/12/2026 cho trung bình 231,4, 335,2 và 448,5 ms ở `/v1/predict` (khi còn mô phỏng "nếu thay đổi" và câu hỏi `followup`, đã bỏ ngày 24/12/2026), 23,4, 40,6 và 51,9 ms ở `/v1/chat`. Chỉ nên đọc các số này như bậc độ lớn.
- **Yêu cầu đầu tiên** sau khi khởi động mất 15,6 giây (lần đo ngày 23/12/2026: khoảng 19 giây) vì phải nạp mô hình nhúng, đọc KB và dựng chỉ mục. Mỗi tiến trình chỉ mất một lần.
- **Trên máy chỉ có CPU** (như bản triển khai App Runner), dựng chỉ mục là phần chậm nhất: đo được 77 ms mỗi văn bản với 10 luồng CPU, nên 2.352 vector mất khoảng 3 phút, so với khoảng 2 phút khi KB có 280 đoạn (1.612 vector). Đây là ước lượng từ phép đo đó; App Runner cấp ít vCPU hơn nên sẽ lâu hơn. Trong lúc này `/health` vẫn trả 200 với trạng thái `starting`.
- **Phần tốn nhất** của `/v1/predict` là giải thích đặc trưng (30 ms), truy xuất (22 ms) và lưu hồ sơ (11 ms).
- Khi bật Gemini, mỗi đánh giá thường mất 2–10 giây. Đây không phải kiểm thử tải.

## 6. Giới hạn

- Bộ câu hỏi nhỏ, do người làm dự án soạn, chưa có chuyên gia y khoa duyệt. Ngưỡng được chọn trên chính 28 câu có nhãn và một phần câu cụ thể, nên số liệu có thể lạc quan.
- Chat không diễn giải con số người dùng nêu. Với "HbA1c của tôi là 6,1% có đáng lo không" (h29), nó trích ngưỡng chẩn đoán 6,5% và mục tiêu 7% mà không nói 6,1% thuộc khoảng tiền đái tháo đường.
- Khi tài liệu không có điều được hỏi, 5/8 câu vẫn được trả lời bằng đoạn gần nhất mà không báo thiếu. Gõ không dấu một từ KB không có thì dễ bị đoán sai dấu và khó báo thiếu hơn.
- Đoạn tiếng Anh được trích nguyên văn, nên người không đọc được tiếng Anh phải mở nguồn hoặc hỏi bác sĩ. Khi hỏi các chủ đề chỉ có nguồn tiếng Anh (trầm cảm, răng miệng, bàng quang), phần lớn câu trả lời là tiếng Anh.
- Luật liều thuốc bỏ sót liều không có từ "liều"/"dose" và không có số lần kèm mg ("one tablet twice a day", "850 mg with breakfast"); đoạn như vậy phải loại bằng `exclude` khi thêm nguồn.
- Bản dịch máy chưa có người rà soát. Nó chỉ ảnh hưởng đến việc tìm đoạn, không hiện ra cho người dùng.

## 7. Chạy lại

```bash
# Cần Neo4j đang chạy, đã có dữ liệu và biến môi trường từ .env
python scripts/evaluate_retrieval.py --output docs/retrieval_eval.json
python scripts/measure_latency.py --repeats 10 --output docs/latency.json
```
