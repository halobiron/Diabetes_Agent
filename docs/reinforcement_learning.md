# Policy Reinforcement Learning: chọn bước hỗ trợ tiếp theo

Mã nguồn: [rl/environment.py](../rl/environment.py), [rl/policy.py](../rl/policy.py), [rl/state_tracker.py](../rl/state_tracker.py), huấn luyện bằng [scripts/train_support_policy.py](../scripts/train_support_policy.py), tích hợp tại `Orchestrator._choose_next_step`. Kiểm thử: [tests/test_rl.py](../tests/test_rl.py).

## Phản hồi là mô phỏng

Dự án không có phản hồi thật từ bệnh nhân hay bác sĩ. Phân bố mức nguy cơ và bằng chứng ban đầu, khả năng tìm mở rộng cải thiện bằng chứng (60%) và mọi giá trị reward đều là giả định, ghi trong `rl/environment.py`. Kết quả chỉ cho biết các chiến lược khác nhau ra sao dưới các giả định đó.

## State, action, reward

- **State** (18 trạng thái): mức rủi ro (Low/Medium/High), `evidence_status` (none/limited/sufficient), đã tìm mở rộng chưa.
- **Action**: `retrieve_more_evidence` (tối đa một lần, chỉ khi bằng chứng chưa đủ) và ba bước kết thúc `recommend_routine`, `recommend_followup`, `escalate_to_clinician`.
- **Reward**: tìm thêm −0,05. Bước kết thúc +1 nếu đúng mức cần (High: chuyển bác sĩ; Medium: sớm khám; Low: thường quy). Sai mức thì phạt, nặng nhất khi bỏ sót ca cần chuyển tuyến (−2), nhẹ khi chuyển tuyến thừa (−0,4 đến −0,8). Lời khuyên không chuyển tuyến được +0,2 nếu bằng chứng đủ, −0,2 nếu không có.
- **Thuật toán**: Q-learning dạng bảng, 60.000 episode, ε giảm dần. Policy lưu ở `artifacts/support_policy.json`.

## So sánh (20.000 episode đánh giá, mô phỏng)

| Chiến lược | Reward TB (±95% CI) | Số bước TB | Bỏ sót ca cần chuyển tuyến | Chuyển tuyến thừa |
|---|---|---|---|---|
| Q-learning | 1,059 ± 0,002 | 1,46 | 0% | 0% |
| Bảng kiểm cố định (luôn tìm thêm khi thiếu, rồi theo mức rủi ro) | 1,053 ± 0,002 | 1,60 | 0% | 0% |
| Chỉ theo mức rủi ro | 1,029 ± 0,002 | 1,00 | 0% | 0% |
| Ngẫu nhiên | −0,206 ± 0,014 | 1,15 | 16,5% | 24,8% |

Q-learning cao hơn rất ít. Ba chiến lược đầu đều không bỏ sót vì mức cần chỉ phụ thuộc mức rủi ro, thứ chiến lược nào cũng thấy. Vì vậy không thể nói RL an toàn hơn quy tắc cố định.

## Tích hợp vào Orchestrator

Sau lượt xử lý đầu, Orchestrator hỏi policy tối đa 2 bước:

- `retrieve_more_evidence`: chạy lại RetrievalAgent với `broaden=True`, rồi tính lại bằng chứng, luật an toàn và khuyến nghị.
- Bước kết thúc: trả về làm `policy.next_step`; nội dung khuyến nghị vẫn do luật và RecommendationAgent tạo.
- **Luật có quyền ưu tiên**: nếu policy chọn mức thấp hơn mà luật đã chuyển tuyến, `next_step` bị thay bằng `escalate_to_clinician` và `overridden_by_rules = true`. Policy không thay đổi `safety`.

Không có file policy thì Orchestrator bỏ qua bước này và `policy` là `null`.

Huấn luyện lại: `python scripts/train_support_policy.py`.
