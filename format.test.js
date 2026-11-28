import test from "node:test";
import assert from "node:assert/strict";
import { formatPrice } from "./format.js";

test("formats prices with two decimals", () => {
  assert.equal(formatPrice(27.5), "$27.50");
});
