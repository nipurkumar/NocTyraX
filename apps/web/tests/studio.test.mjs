import test from "node:test";
import assert from "node:assert/strict";
import { alerts, cases, views, isView, demoPath } from "../lib/demo.ts";
import { actions, initialSteps, simulate, defaultRule, parseRule, testRule, evidence, sha256, verifyEvidence, scenarios, adapters, previewAdapter } from "../lib/studio.ts";

test("six studio routes are unique, bounded and reachable through the shared registry",()=>{
  for(const id of ["soar","detection","evidence","training","integrations","settings"]){assert.ok(isView(id));assert.equal(demoPath(id),`/demo/${id}`);}
  assert.equal(new Set(views.map(v=>v.id)).size,views.length);assert.equal(isView("execute"),false);
});
test("playbook simulation waits for approval and does not mutate the draft",()=>{
  const snapshot=JSON.stringify(initialSteps);const run=simulate(initialSteps,alerts[0],[]);assert.deepEqual(run.map(s=>s.state),["Simulated","Simulated","Approval required","Waiting"]);assert.equal(JSON.stringify(initialSteps),snapshot);
});
test("simulated approval enables a recommendation only after the gate",()=>{
  const run=simulate(initialSteps,alerts[0],[3]);assert.equal(run[2].state,"Approved (demo)");assert.equal(run[3].state,"Simulated");assert.match(run[3].detail,/no action executed/);
  assert.equal(simulate([initialSteps[3]],alerts[0],[3])[0].state,"Blocked");
});
test("playbook conditions skip low severity and reject invalid drafts",()=>{
  assert.deepEqual(simulate(initialSteps,alerts.find(a=>a.severity==="Low"),[]).map(s=>s.state),["Simulated","Simulated","Skipped","Skipped"]);
  for(const steps of [[],[initialSteps[0],initialSteps[0]],[{id:1,action:"shell",when:"always"}],[{id:1,action:actions[0],when:"arbitrary"}],Array.from({length:13},(_,id)=>({id,action:"inspect",when:"always"}))])assert.throws(()=>simulate(steps,alerts[0],[]),/Invalid workflow/);
});
test("restricted rule applies AND across fields and OR across values",()=>{
  assert.ok(parseRule(defaultRule).rule);assert.deepEqual(testRule(defaultRule,alerts).records.map(a=>a.id),["NTX-1042","NTX-1038"]);
  const rule=JSON.parse(defaultRule);rule.detection.selection={source:"identity",severity:"high"};assert.deepEqual(testRule(JSON.stringify(rule),alerts).records.map(a=>a.id),["NTX-1038"]);
  rule.detection.selection={source:"unknown"};assert.deepEqual(testRule(JSON.stringify(rule),alerts).records,[]);
});
test("rule parser rejects unsupported conditions, modifiers, unknown fields and malformed values",()=>{
  for(const text of ["invalid","null","[]","{}","x".repeat(8001)])assert.ok(parseRule(text).error);
  for(const selection of [{},{"source|contains":"Identity"},{unknown:"x"},{source:[]},{source:[1]},{source:""},{source:null}]){const rule=JSON.parse(defaultRule);rule.detection.selection=selection;assert.ok(parseRule(JSON.stringify(rule)).error);}
  const rule=JSON.parse(defaultRule);rule.detection.condition="not selection";assert.ok(parseRule(JSON.stringify(rule)).error);
});
test("SHA-256 matches known vectors and fixture digests, detects changed bytes",async()=>{
  assert.equal(await sha256("abc"),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  for(const item of evidence){assert.ok(cases.some(c=>c.id===item.caseId));assert.ok(await verifyEvidence(item.content,item.sha256));assert.equal(await verifyEvidence(item.content+"x",item.sha256),false);assert.match(item.content,/SYNTHETIC/);}
});
test("training scenarios have unique IDs, valid case references and answer indexes",()=>{
  assert.equal(new Set(scenarios.map(s=>s.id)).size,scenarios.length);for(const s of scenarios){assert.ok(alerts.some(a=>a.caseId===s.caseId));assert.ok(s.correct>=0&&s.correct<s.options.length);assert.ok(s.explanation.length>0);}
});
test("adapter previews are scoped, normalized, synthetic and do not invent records",()=>{
  const all=adapters.flatMap(a=>{const records=previewAdapter(a.id,alerts);assert.ok(records.every(r=>r.dataset==="SYNTHETIC"&&r.source===a.source));return records;});assert.equal(all.length,alerts.length);assert.deepEqual(previewAdapter("unknown",alerts),[]);
});

test("multiple approval gates require separate simulated decisions",()=>{
  const steps=[{id:1,action:"approval",when:"always"},{id:2,action:"approval",when:"always"},{id:3,action:"recommend",when:"always"}];
  assert.deepEqual(simulate(steps,alerts[0],[1]).map(s=>s.state),["Approved (demo)","Approval required","Waiting"]);
  assert.equal(simulate(steps,alerts[0],[1,2])[2].state,"Simulated");
});
