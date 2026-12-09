import test from "node:test";
import assert from "node:assert/strict";
import { investigationNodes, investigationEdges, projectGraph } from "../lib/soc-graph.ts";

const graph = { incident_id:"case-a", alert_id:"alert-a", event_id:"event-a", rule_code:"reported-high-v1", source:"lab.sensor" };
test("investigation scene contains only the four recorded relationship nodes", () => {
  const nodes = investigationNodes(graph);
  assert.deepEqual(nodes.map(node => node.id), ["incident","alert","event","source"]);
  assert.deepEqual(nodes.map(node => node.detail), ["case-a","reported-high-v1","event-a","lab.sensor"]);
  assert.deepEqual(investigationEdges, [[0,1],[1,2],[2,3]]);
});
test("3D rotation projects finite coordinates and preserves source nodes", () => {
  const nodes = investigationNodes(graph);
  const before = JSON.stringify(nodes);
  for (const yaw of [-60,0,60]) for (const pitch of [-40,0,40]) {
    const projected = projectGraph(nodes,yaw,pitch);
    assert.equal(projected.length,4);
    assert.ok(projected.every(node => [node.x,node.y,node.depth,node.scale].every(Number.isFinite) && node.scale>0));
  }
  assert.notDeepEqual(projectGraph(nodes,0,0),projectGraph(nodes,40,20));
  assert.equal(JSON.stringify(nodes),before);
});
