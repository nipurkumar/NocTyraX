
import test from "node:test";
import assert from "node:assert/strict";
import { filterEvents, receivedBuckets, sourceTopology } from "../lib/telemetry-view.ts";

const snapshot = Date.parse("2026-01-02T00:00:00Z");
const hour = 3600000;
const event = (id, source, category, severity, hours) => ({
  id, source, category, severity, occurred_at: new Date(snapshot - hours * hour).toISOString(),
  received_at: new Date(snapshot - hours * hour).toISOString(),
});
const records = [
  event("a", "gateway-1", "network", "high", 0),
  event("b", "gateway-1", "authentication", "low", 2),
  event("c", "endpoint-1", "endpoint", "critical", 24),
  event("d", "endpoint-1", "endpoint", "info", 25),
  event("e", "gateway-1", "network", "medium", -1),
];

test("telemetry filters combine constraints without mutating the input", () => {
  assert.deepEqual(filterEvents(records, {query:"GATEWAY", severity:"high", category:"network"}).map(e=>e.id), ["a"]);
  assert.deepEqual(filterEvents(records, {query:"missing", severity:"", category:""}), []);
  assert.equal(records.length, 5);
});
test("received buckets include exact window boundaries and exclude future or old records", () => {
  const buckets = receivedBuckets(records, snapshot);
  assert.equal(buckets.length, 12);
  assert.equal(buckets[0].count, 1);
  assert.equal(buckets[11].count, 2);
  assert.equal(buckets.reduce((sum, b)=>sum+b.count, 0), 3);
});
test("invalid timestamps and empty telemetry produce no invented activity", () => {
  assert.equal(receivedBuckets([{...records[0], received_at:"invalid"}], snapshot).reduce((sum,b)=>sum+b.count,0),0);
  assert.deepEqual(sourceTopology([]), {sources:[], categories:[], links:[], omitted:0});
});
test("topology counts only observed source/category pairs", () => {
  const graph = sourceTopology(records);
  assert.deepEqual(graph.sources, [{name:"gateway-1",count:3},{name:"endpoint-1",count:2}]);
  assert.deepEqual(graph.links, [
    {source:"gateway-1",category:"authentication",count:1},
    {source:"gateway-1",category:"network",count:2},
    {source:"endpoint-1",category:"endpoint",count:2},
  ]);
});
test("topology is bounded to six sources and explicitly counts omitted sources", () => {
  const graph = sourceTopology(Array.from({length:8},(_,i)=>event(String(i),`source-${i}`,"network","info",1)));
  assert.equal(graph.sources.length,6);
  assert.equal(graph.links.length,6);
  assert.equal(graph.omitted,2);
});
