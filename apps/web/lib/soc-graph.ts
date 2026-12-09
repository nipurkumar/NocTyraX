import type { Investigation } from "./soc";

export type GraphNode = { id: string; label: string; detail: string; xyz: [number, number, number]; color: string };
export function investigationNodes(graph: Investigation): GraphNode[] {
  return [
    { id:"incident", label:"Incident", detail:graph.incident_id, xyz:[-130,-65,30], color:"var(--accent)" },
    { id:"alert", label:"Alert", detail:graph.rule_code, xyz:[-35,20,-40], color:"var(--high)" },
    { id:"event", label:"Event", detail:graph.event_id, xyz:[75,-25,45], color:"var(--info)" },
    { id:"source", label:"Reported source", detail:graph.source, xyz:[165,75,-25], color:"var(--accent)" },
  ];
}
export const investigationEdges = [[0,1],[1,2],[2,3]] as const;
export function projectGraph(nodes: GraphNode[], yaw: number, pitch: number) {
  const radians = Math.PI / 180, a = yaw * radians, b = pitch * radians;
  return nodes.map(node => {
    const [x,y,z] = node.xyz;
    const xx = x*Math.cos(a) + z*Math.sin(a), zz = -x*Math.sin(a) + z*Math.cos(a);
    const yy = y*Math.cos(b) - zz*Math.sin(b), depth = y*Math.sin(b) + zz*Math.cos(b);
    const scale = 470 / (470 - depth);
    return {...node, x:300 + xx*scale, y:150 + yy*scale, depth, scale};
  });
}
