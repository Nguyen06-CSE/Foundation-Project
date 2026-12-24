const VI_MAP: Record<string, string> = {
  a: "[aàáảãạăằắẳẵặâầấẩẫậ]",
  e: "[eèéẻẽẹêềếểễệ]",
  i: "[iìíỉĩị]",
  o: "[oòóỏõọôồốổỗộơờớởỡợ]",
  u: "[uùúủũụưừứửữự]",
  y: "[yỳýỷỹỵ]",
  d: "[dđ]",
};

function escapeRegex(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function normalize(s: string): string {
  return s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
}

function canonicalTokens(s: string): string[] {
  return normalize(s)
    .replace(/([a-z])(\d)/g, "$1 $2")
    .replace(/(\d)([a-z])/g, "$1 $2")
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

function buildPattern(terms: string[]): RegExp | null {
  const patterns = terms.map((term) =>
    term
      .split("")
      .map((ch) => `${VI_MAP[ch] ?? escapeRegex(ch)}\\p{M}*`)
      .join(""),
  );
  const separators = terms.slice(0, -1).map((_, index) =>
    /\d/.test(terms[index]) || /\d/.test(terms[index + 1])
      ? "[^\\p{L}\\p{N}\\p{M}]*"
      : "[^\\p{L}\\p{N}\\p{M}]+",
  );
  const pattern = patterns.reduce(
    (result, value, index) =>
      result + (separators[index - 1] ?? "") + value,
    "",
  );
  try {
    return new RegExp(
      `(?<![\\p{L}\\p{N}\\p{M}])(${pattern})(?![\\p{L}\\p{N}\\p{M}])`,
      "giu",
    );
  } catch {
    return null;
  }
}

export function buildHighlightRegex(query: string, content: string): RegExp | null {
  const queryTokens = canonicalTokens(query);
  if (!queryTokens.length) return null;
  let terms: string[] = [];
  for (let length = queryTokens.length; length > 0; length -= 1) {
    for (let start = 0; start + length <= queryTokens.length; start += 1) {
      const candidate = queryTokens.slice(start, start + length);
      if (queryTokens.length > 1 && length === 1 && candidate[0].length === 1) continue;
      const candidateRegex = buildPattern(candidate);
      if (candidateRegex?.test(content)) {
        terms = candidate;
        break;
      }
    }
    if (terms.length) break;
  }
  return terms.length ? buildPattern(terms) : null;
}
