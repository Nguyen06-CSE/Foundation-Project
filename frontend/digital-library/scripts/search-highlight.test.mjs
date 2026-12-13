import test from "node:test";
import assert from "node:assert/strict";

import { buildHighlightRegex } from "../src/utils/searchHighlight.ts";

test("highlights one accented phrase across flexible whitespace", () => {
  const regex = buildHighlightRegex(
    "khong co cha la nut goc",
    "Nút gốc: là nút không\ncó cha.",
  );

  assert.ok(regex);
  assert.equal("Nút gốc: là nút không\ncó cha.".match(regex)?.[0], "không\ncó cha");
});

test("chooses the longest contiguous segment instead of scattered terms", () => {
  const regex = buildHighlightRegex(
    "không có cha là nút gốc",
    "Nút gốc ở đây. Sau đó không có cha.",
  );

  assert.ok(regex);
  assert.equal(
    "Nút gốc ở đây. Sau đó không có cha.".match(regex)?.[0],
    "không có cha",
  );
});

test("keeps long exact phrases intact and does not match word substrings", () => {
  const query = Array.from({ length: 10 }, (_, index) => `từ${index}`).join(" ");
  const content = `từ0 từ1 từ2 từ3 từ4 từ5 từ6 từ7 từ8 từ9; cham`;
  const regex = buildHighlightRegex(query, content);

  assert.ok(regex);
  assert.equal(content.match(regex)?.[0], query);
  assert.equal("cha".match(buildHighlightRegex("cha", "cham") ?? /$ /), null);
});

test("does not consume a Vietnamese word as phrase separator", () => {
  const regex = buildHighlightRegex("a b", "a ở b");
  assert.equal(regex, null);
});

test("highlights a single numeric token", () => {
  const regex = buildHighlightRegex("4", "Chương 4");
  assert.ok(regex);
  assert.equal("Chương 4".match(regex)?.[0], "4");
});

test("escapes punctuation while matching accents and newlines", () => {
  const regex = buildHighlightRegex("cây (đỏ)", "CÂY\n(đỏ)");
  assert.ok(regex);
  assert.equal("CÂY\n(đỏ)".match(regex)?.[0], "CÂY\n(đỏ");
});
