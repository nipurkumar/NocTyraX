import test from "node:test";
import assert from "node:assert/strict";
import { boundedOrbit, dragOrbit, fitInvestigation, initialOrbit, logicalScene, projectSphere, sphereGrid, spherePoint } from "../lib/orbit-scene.ts";
import { investigationNodes, projectGraph } from "../lib/soc-graph.ts";
import { sourceTopology } from "../lib/telemetry-view.ts";

test("orbit clamps extreme and non-finite input", () => {
  assert.deepEqual(boundedOrbit({yaw:999,pitch:-999,zoom:999}),{yaw:180,pitch:-65,zoom:1.3});
  assert.deepEqual(boundedOrbit({yaw:NaN,pitch:Infinity,zoom:NaN}),initialOrbit);
  assert.deepEqual(dragOrbit(initialOrbit,0,0),initialOrbit);
  assert.notDeepEqual(dragOrbit(initialOrbit,20,10),initialOrbit);
});
test("logical sphere uses only observed nodes and exact counts", () => {
  const events = [
    {source:"lab.a",category:"network"},
    {source:"lab.a",category:"network"},
    {source:"lab.b",category:"system"},
  ];
  const scene=logicalScene(sourceTopology(events));
  assert.equal(scene.nodes.length,4);
  assert.deepEqual(scene.edges,[
    {from:"source:lab.a",to:"category:network",count:2},
    {from:"source:lab.b",to:"category:system",count:1},
  ]);
  assert.equal(scene.nodes.find(n=>n.id==="category:network").count,2);
  assert.deepEqual(logicalScene(sourceTopology([])),{nodes:[],edges:[]});
});
test("source layout remains bounded to the topology sample", () => {
  const events=Array.from({length:12},(_,i)=>({source:`lab.${i}`,category:"network"}));
  const topology=sourceTopology(events), scene=logicalScene(topology);
  assert.equal(topology.omitted,6);
  assert.equal(scene.nodes.length,7);
  assert.equal(scene.edges.length,6);
  assert.equal(scene.edges.reduce((n,e)=>n+e.count,0),6);
});
test("sphere projection remains finite and within the scene at supported zooms", () => {
  for(const yaw of [-180,-90,0,90,180]) for(const pitch of [-65,0,65]) {
    for(const line of sphereGrid()) for(const point of line) {
      const p=projectSphere(point,{yaw,pitch,zoom:1.3});
      assert.ok([p.x,p.y,p.depth].every(Number.isFinite));
      assert.ok(p.x>=0&&p.x<=600&&p.y>=0&&p.y<=320);
    }
  }
  assert.notDeepEqual(projectSphere(spherePoint(0,0),initialOrbit),projectSphere(spherePoint(0,0),{...initialOrbit,yaw:90}));
});

test("investigation nodes fit the viewport at all supported orbit extremes", () => {
  const nodes=investigationNodes({incident_id:"case",alert_id:"alert",event_id:"event",rule_code:"rule",source:"lab"});
  for(let yaw=-180;yaw<=180;yaw+=15) for(let pitch=-65;pitch<=65;pitch+=5) {
    for(const n of fitInvestigation(projectGraph(nodes,yaw,pitch),1.3)) {
      assert.ok(n.x-24*n.scale>=0&&n.x+24*n.scale<=600);
      assert.ok(n.y-24*n.scale>=0&&n.y+24*n.scale<=320);
    }
  }
});
