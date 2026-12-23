import assert from "node:assert/strict";
import test from "node:test";

import { missingFollowupFields } from "../components/risk-console/followup-fields.ts";

const missing = (...defaulted_fields) => missingFollowupFields({ safety: { defaulted_fields } }).map(({ field }) => field);

test("family history is asked first, and only when the model uses it", () => {
  assert.deepEqual(missing("Smoker", "FamilyHistory"), ["family_history", "smoker"]);
  assert.deepEqual(missing("Smoker"), ["smoker"]);
});
