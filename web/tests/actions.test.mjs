import assert from "node:assert/strict";
import test from "node:test";

import { peopleAfter, splitActions } from "../lib/actions.ts";

const action = (kind, text, effect = null) => ({ id: effect ? text : null, kind, text, detail: null, effect });

test("the published reduction is applied to the model estimate", () => {
  assert.equal(peopleAfter(0.233, 0, 100), 23);
  assert.equal(peopleAfter(0.233, 26, 100), 17);
  assert.equal(peopleAfter(0.012, 11, 1000), 11);
});

test("one list: measures keep the API order and the safety sentence is not repeated", () => {
  const actions = [action("safety", "Khám ngay"), action("measure", "a", { percent: 58 }), action("measure", "b", { percent: 30 }), action("advice", "c")];
  const { measures, others } = splitActions(actions);
  assert.deepEqual(measures.map(({ text }) => text), ["a", "b"]);
  assert.deepEqual(others.map(({ text }) => text), ["c"]);
});
