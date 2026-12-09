import test from "node:test";
import assert from "node:assert/strict";
import { csvCell, reportCsv, encodeBytes, decodeBytes, MAX_EVIDENCE_BYTES } from "../lib/studio-data.ts";

test("CSV escapes quotes and neutralizes spreadsheet formulas",()=>{
  assert.equal(csvCell('a"b'),'"a""b"');
  assert.equal(csvCell('=1+1'),'"\'=1+1"');
  assert.equal(csvCell('  @SUM(A1)'), '"\'  @SUM(A1)"');
});
test("CSV retains actual dates and counts including zero",()=>{
  assert.equal(reportCsv({metrics:["alerts"],series:[{day:"2026-12-08",alerts:0},{day:"2026-12-09",alerts:2}]}),'"day_utc","alerts"\r\n"2026-12-08","0"\r\n"2026-12-09","2"\r\n');
});
test("binary evidence round trips at the exact byte limit",()=>{
  const bytes=Uint8Array.from({length:MAX_EVIDENCE_BYTES},(_,i)=>i%256);
  assert.deepEqual(decodeBytes(encodeBytes(bytes)),bytes);
  assert.throws(()=>encodeBytes(new Uint8Array(MAX_EVIDENCE_BYTES+1)));
  assert.throws(()=>encodeBytes(new Uint8Array(0)));
});
