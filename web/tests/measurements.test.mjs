import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { bandOf, BMI_BANDS, BP_SCALE } from "../lib/measurements.ts";

/** Đọc các dòng _band(...) của backend, thay hằng số bằng giá trị của nó. */
function backendBands() {
  const source = readFileSync(new URL("../../tools/patient_guidance.py", import.meta.url), "utf8");
  const constants = Object.fromEntries([...source.matchAll(/^([A-Z_]+) = ([\d.]+)$/gm)].map(([, name, value]) => [name, value]));
  const number = (text) => (text === "None" ? null : Number(constants[text] ?? text));
  return [...source.matchAll(/_band\((\S+), (\S+), "([^"]+)", "([^"]+)"\)/g)].map(([, min, max, label, tone]) => ({ min: number(min), max: number(max), label, tone }));
}

test("the bands shown while typing are the ones the API returns", () => {
  assert.deepEqual([...BMI_BANDS, ...BP_SCALE.bands], backendBands());
});

test("a value on a cut-off belongs to the upper band", () => {
  assert.equal(bandOf(BMI_BANDS, 22.9).label, "Bình thường");
  assert.equal(bandOf(BMI_BANDS, 23).label, "Thừa cân");
  assert.equal(bandOf(BP_SCALE.bands, 180).label, "Tâm thu từ 180");
});
