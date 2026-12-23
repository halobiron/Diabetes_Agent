# Symptom screening model

- Source: UCI Early Stage Diabetes Risk Prediction (2020), DOI 10.24432/C5VG8H.
- URL: https://archive.ics.uci.edu/dataset/529/early+stage+diabetes+risk+
- License: CC BY 4.0. Single-hospital questionnaire data, Sylhet, Bangladesh.
- 520 source rows; 251 distinct profiles after deduplication; 69% positive.
- Inputs: age and 14 explicitly answered symptom/state questions. Unknown is not No.
- Runtime range: age 16-90. BMI and systolic BP are still required by the surrounding
  application for reference displays and safety rules, but are not model features here.

## Model

Histogram gradient boosting (60 iterations, learning rate 0.08, min_samples_leaf 10, seed 42),
sigmoid calibration with three-fold CV within training, threshold 0.5. Two constraints:

- Monotonic: a higher age or an added symptom never lowers the score (checked on all 16,384
  symptom combinations at three ages in `tests/test_symptoms.py`).
- Sex is not an input: 88% of women in the sample are positive against 58% of men, which made
  the previous Random Forest score women without symptoms 46-79%.

| Evaluation | ROC AUC | Precision | Recall | Specificity |
|---|---:|---:|---:|---:|
| Grouped 5-fold CV, 5 repeats | 0.917 | 0.896 | 0.886 | 0.772 |
| Holdout, 50 profiles (9 negative) | 0.913 | 1.000 | 0.829 | 1.000 |

Split seed 42: 150 training / 51 validation / 50 holdout. Rows that differ only in sex share a
split. The holdout was seen in earlier versions, so it is not a new independent test.
`symptom_cv_metrics.json` describes the selection procedure of the previous model (AUC 0.941).

Retrain with `python scripts/train_symptom_model.py`.

## Scope

Educational prototype, not a diagnostic device. A separate task and dataset from BRFSS. No
external or Vietnamese validation. Because most of the sample is positive, the score is not a
population probability: the application shows the level only and advises a blood test. A Low
level does not rule out diabetes.
