import test from "node:test";
import assert from "node:assert/strict";
import { alerts, assetRecords, emptyHunt, entityGraph, huntRecords, indicatorRecords, observationsCsv, reviewAlert, reviewReport, techniques, views } from "../lib/demo.ts";

test("graph has unique nodes, valid endpoints and exactly three associations per signal",()=>{
  const g=entityGraph("");assert.equal(new Set(g.nodes.map(n=>n.id)).size,g.nodes.length);assert.equal(g.edges.length,alerts.length*3);
  for(const e of g.edges){assert.ok(g.nodes.some(n=>n.id===e.from&&n.kind==="Signal"));assert.ok(g.nodes.some(n=>n.id===e.to));}
  const scoped=entityGraph("INC-021");assert.equal(scoped.edges.length,12);assert.ok(scoped.nodes.every(n=>n.records.every(a=>a.caseId==="INC-021")));assert.deepEqual(entityGraph("unknown"),{nodes:[],edges:[]});
});
test("indicator catalog separates reserved network indicators from context markers",()=>{
  assert.equal(indicatorRecords().length,8);assert.equal(indicatorRecords("","IP address").length,3);assert.equal(indicatorRecords("EXAMPLE.TEST","Domain").length,1);assert.equal(indicatorRecords("","Context marker").length,4);assert.equal(indicatorRecords("unknown").length,0);
});
test("technique hypotheses link only to actual fixture observations",()=>{
  assert.equal(new Set(techniques.map(t=>t.id)).size,techniques.length);for(const t of techniques){assert.match(t.id,/^T\d{4}(\.\d{3})?$/);assert.ok(t.records.every(id=>alerts.some(a=>a.id===id)));}
});
test("hunt applies all structured filters and returns newest first",()=>{
  assert.equal(huntRecords(emptyHunt).records.length,8);const r=huntRecords({...emptyHunt,query:"LAB-APP-07",source:"Network",severity:"High",caseId:"INC-021",from:"08:30",to:"09:00"});assert.deepEqual(r.records.map(a=>a.id),["NTX-1035"]);assert.equal(r.error,"");assert.equal(huntRecords({...emptyHunt,query:"unknown"}).records.length,0);
});
test("hunt rejects reversed or malformed ranges, includes minute boundaries",()=>{
  for(const f of [{from:"09:00",to:"08:00"},{from:"25:00"},{to:"x"}])assert.ok(huntRecords({...emptyHunt,...f}).error);assert.equal(huntRecords({...emptyHunt,from:"09:42",to:"09:42"}).records.length,1);
});
test("asset summaries reflect current review state and highest open severity",()=>{
  const a=assetRecords({});assert.equal(a.length,3);assert.equal(a.reduce((sum,x)=>sum+x.records.length,0),alerts.length);assert.equal(a[0].highest,"Critical");assert.equal(assetRecords(reviewAlert({},alerts[0].id))[0].highest,"High");const all=Object.fromEntries(alerts.map(a=>[a.id,true]));assert.ok(assetRecords(all).every(a=>a.highest===null&&a.open===0));
});
test("CSV is labeled synthetic and neutralizes formula prefixes and quotes",()=>{
  const csv=observationsCsv([{...alerts[0],title:'=SUM(1,2) "example"'}]);assert.match(csv,/"SYNTHETIC"/);assert.ok(csv.includes(`"'=SUM(1,2) ""example"""`));assert.equal(observationsCsv([]).trim().split("\r\n").length,1);
});
test("report is scoped, derived from review state and explicitly non-operational",()=>{
  const report=reviewReport(reviewAlert({},alerts[0].id),"INC-021");assert.match(report,/Reviewed: 1\/4/);assert.match(report,/Unreviewed: 3/);assert.match(report,/Not operational evidence/);assert.ok(!report.includes("NTX-1039"));assert.equal(views.length,21);
});
