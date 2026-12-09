const acronyms = new Set(["soc", "siem", "soar", "dfir", "edr", "xdr", "mfa", "api", "it", "ot", "iot", "ai", "cti", "ir", "iam"]);

export function formatDisplayName(value: string | null | undefined, fallback = "Organization"): string {
  const name = value?.trim();
  if (!name) return fallback;
  // Preserve intentionally mixed-case names, including product names.
  if (name !== name.toLowerCase() && name !== name.toUpperCase() && !/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)+$/.test(name)) return name;
  // Preserve all-uppercase names, except for machine-style separators.
  if (name === name.toUpperCase() && !/[-_]/.test(name)) return name;
  return name.split(/[-_\s]+/).filter(Boolean).map(word => {
    const lower = word.toLowerCase();
    if (acronyms.has(lower) || /^l[1-3]$/.test(lower)) return lower.toUpperCase();
    if (word !== lower && word !== word.toUpperCase()) return word;
    return lower.charAt(0).toUpperCase() + lower.slice(1);
  }).join(" ") || fallback;
}

export function displayInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  return (words.length > 1 ? words.slice(0, 2).map(word => word[0]).join("") : (words[0] || "NX").slice(0, 2)).toUpperCase();
}
