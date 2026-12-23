import assert from "node:assert/strict";
import test from "node:test";

import { assessmentInput, bodyInputError, mergeSavedProfile } from "../lib/profile-form.ts";

const EMPTY = { polyuria: null, itching: null };
const BLANK = { screening_mode: "symptoms", symptoms: EMPTY, age: null, height_cm: null, weight_kg: null, bp: null, smoker: null, sex: null };
const FULL = { ...BLANK, age: 70, height_cm: 165, weight_kg: 100, bp: 185 };

test("a blank form cannot be submitted and names the first missing measurement", () => {
  assert.match(bodyInputError(BLANK), /chưa nhập tuổi/);
  assert.match(bodyInputError({ ...FULL, height_cm: null }), /chưa nhập chiều cao/);
  assert.match(bodyInputError({ ...FULL, weight_kg: null }), /chưa nhập cân nặng/);
  assert.match(bodyInputError({ ...FULL, bp: null }), /chưa nhập huyết áp/);
  assert.equal(bodyInputError(FULL), null);
  assert.equal(bodyInputError({ ...FULL, height_cm: null, weight_kg: null, bmi: 27 }), null);
});

test("impossible values are refused with the field name", () => {
  assert.match(bodyInputError({ ...FULL, age: 999 }), /Tuổi/);
  assert.match(bodyInputError({ ...FULL, age: 45.5 }), /Tuổi/);
  assert.match(bodyInputError({ ...FULL, height_cm: 0 }), /Chiều cao/);
  assert.match(bodyInputError({ ...FULL, bp: 300 }), /Huyết áp/);
  assert.match(bodyInputError({ ...FULL, bp: 0 }), /Huyết áp.*115/);
  assert.match(bodyInputError({ ...FULL, age: 12 }), /từ 18 tuổi/);
  assert.match(bodyInputError({ ...FULL, height_cm: 100, weight_kg: 300 }), /BMI 300\.0/);
});

test("loading a saved profile keeps the measurements just typed", () => {
  const saved = { ...BLANK, age: 69, height_cm: 165, weight_kg: 82, bp: 130, smoker: true, sex: "male", patient_id: "HS-1" };
  const merged = mergeSavedProfile(BLANK, { ...BLANK, patient_id: "HS-1", age: 70, weight_kg: 100, bp: 185 }, saved);
  assert.deepEqual([merged.age, merged.weight_kg, merged.bp], [70, 100, 185]);
  assert.deepEqual([merged.height_cm, merged.smoker, merged.sex, merged.patient_id], [165, true, "male", "HS-1"]);
});

test("a stored BMI is not sent next to the height and weight that replace it", () => {
  assert.equal("bmi" in assessmentInput({ ...FULL, bmi: 27 }), false);
  assert.equal(assessmentInput({ ...FULL, height_cm: null, bmi: 27 }).bmi, 27);
});

test("someone without any symptom is assessed on health and lifestyle", () => {
  assert.equal(assessmentInput({ ...FULL, symptoms: { polyuria: false, itching: false } }).screening_mode, "lifestyle");
  assert.equal(assessmentInput({ ...FULL, symptoms: { polyuria: true, itching: false } }).screening_mode, "symptoms");
  assert.equal(assessmentInput({ ...FULL, symptoms: { polyuria: null, itching: false } }).screening_mode, "symptoms");
});
