import test from "node:test";
import assert from "node:assert/strict";
import { alerts, cases, caseProgress, demoPath, filterAlerts, isView, metrics, reviewAlert, severities, views } from "../lib/demo.ts";

test("fixtures have unique IDs, valid cases and reserved synthetic indicators",()=>{
  assert.equal(new Set(alerts.map(a=>a.id)).size,alerts.length);
  for(const a of alerts){assert.ok(cases.some(c=>c.id===a.caseId));assert.ok(severities.includes(a.severity));assert.match(a.indicator,/^(192\.0\.2\.|198\.51\.100\.|203\.0\.113\.|sync\.example\.test$|policy:|version:|role:|package:)/);}
});
test("queue sorts severity then time, filters case and entity, and handles empty results",()=>{
  const all=filterAlerts("","","",{});assert.equal(all.length,alerts.length);assert.equal(all[0].severity,"Critical");
  for(let i=1;i<all.length;i++){assert.ok(severities.indexOf(all[i-1].severity)<=severities.indexOf(all[i].severity));}
  assert.equal(filterAlerts(" LAB-APP-07 ","High","",{}).length,2);
  assert.equal(filterAlerts("INC-021","","",{}).length,4);
  assert.deepEqual(filterAlerts("not present","","",{}),[]);
});
test("review state is immutable, reversible and rejects unknown IDs",()=>{
  const initial={};const state=reviewAlert(initial,alerts[0].id);assert.deepEqual(initial,{});assert.equal(state[alerts[0].id],true);assert.equal(reviewAlert(state,alerts[0].id)[alerts[0].id],false);assert.equal(reviewAlert(state,"unknown"),state);
  assert.equal(filterAlerts("","","reviewed",state).length,1);assert.equal(filterAlerts("","","new",state).length,alerts.length-1);
});
test("metrics and case stages derive from fixture review decisions",()=>{
  assert.deepEqual(metrics({}),{total:8,open:8,critical:1,reviewed:0,cases:3});
  const state=reviewAlert({},alerts[0].id);assert.equal(metrics(state).critical,0);assert.equal(caseProgress("INC-021",state).stage,"In review");
  const completed=Object.fromEntries(alerts.filter(a=>a.caseId==="INC-021").map(a=>[a.id,true]));assert.deepEqual(caseProgress("INC-021",completed),{total:4,done:4,stage:"Reviewed"});assert.equal(metrics(completed).cases,2);
});
test("demo routes are explicitly bounded",()=>{assert.equal(demoPath("mission-control"),"/demo");assert.equal(demoPath("alerts"),"/demo/alerts");assert.ok(views.every(v=>isView(v.id)));assert.equal(isView("admin"),false);assert.equal(isView("../account"),false);});
