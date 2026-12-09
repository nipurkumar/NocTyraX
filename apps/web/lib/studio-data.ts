export type ReportSnapshot = { schema: string; kind: string; start: string; end: string; days: number; metrics: string[]; series: ({day: string} & Record<string, string | number>)[]; totals: Record<string, number>; methodology: string };
export type SavedReport = {id: string; snapshot: ReportSnapshot; sha256: string};
export const MAX_EVIDENCE_BYTES = 262144;
export function csvCell(value: string | number) {
  let text = String(value);
  if (/^[\s]*[=+\-@\t\r\n]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}
export function reportCsv(report: ReportSnapshot) {
  return [["day_utc", ...report.metrics], ...report.series.map(row => [row.day, ...report.metrics.map(m => Number(row[m] ?? 0))])].map(row => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
}
export function encodeBytes(bytes: Uint8Array) {
  if (!bytes.length || bytes.length > MAX_EVIDENCE_BYTES) throw new Error("Evidence must be between 1 byte and 256 KiB.");
  let raw = "";
  for (let i = 0; i < bytes.length; i += 8192) raw += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(raw);
}
export function decodeBytes(content: string) {
  if (content.length > 4 * Math.ceil(MAX_EVIDENCE_BYTES / 3)) throw new Error("Invalid evidence size.");
  const raw = atob(content);
  if (!raw.length || raw.length > MAX_EVIDENCE_BYTES) throw new Error("Invalid evidence size.");
  return Uint8Array.from(raw, c => c.charCodeAt(0));
}
export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a"); link.href = url; link.download = filename;
  document.body.append(link); link.click(); link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function downloadJson(data: unknown, filename: string) {
  downloadBlob(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}), filename);
}
