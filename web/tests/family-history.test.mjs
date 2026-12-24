import assert from "node:assert/strict";
import test from "node:test";

import { missingFollowupFields } from "../components/risk-console/followup-fields.ts";
import { assessmentInput } from "../lib/profile-form.ts";

const full = {
  age: 40, height_cm: 160, weight_kg: 60, bp: 120, sex: "female",
  family_history: false, high_chol: false, chol_check: true, stroke: false,
  heart_disease_or_attack: false, diff_walk: false, phys_activity: true, fruits: false,
  veggies: true, smoker: false, heavy_alcohol_consump: false, general_health: 2,
  mental_health_days: 0, physical_health_days: 0, any_healthcare: true, no_doc_bc_cost: false,
  education: 1, income: 1,
};

test("each blank field can be filled in, regardless of the model or its defaults", () => {
  assert.deepEqual(missingFollowupFields(full), []);
  for (const field of Object.keys(full).filter((key) => !["age", "bp"].includes(key))) {
    assert.deepEqual(missingFollowupFields({ ...full, [field]: null }), [field]);
    assert.deepEqual(missingFollowupFields({ ...full, [field]: undefined }), [field]);
  }
});

test("previously skipped questions stay editable and only submitted answers disappear", () => {
  const input = { ...full, screening_mode: "symptoms", family_history: null, smoker: null, skipped_fields: ["family_history", "smoker"] };
  assert.deepEqual(missingFollowupFields(input), ["family_history", "smoker"]);
  const updated = assessmentInput({ ...input, family_history: false });
  assert.deepEqual(updated.skipped_fields, ["smoker"]);
  assert.deepEqual(missingFollowupFields(updated), ["smoker"]);
  assert.deepEqual(input.skipped_fields, ["family_history", "smoker"]);
});
