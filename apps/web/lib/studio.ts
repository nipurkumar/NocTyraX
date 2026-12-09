// Synthetic-only tools. No network, account access, arbitrary execution or file uploads.
import type { DemoAlert } from "./demo";

export const actions = ["inspect", "summarize", "approval", "recommend"] as const;
export type Action = typeof actions[number];
export type Step = { id: number; action: Action; when: "always" | "elevated" };
export const actionLabels: Record<Action,string> = {inspect:"Inspect signal",summarize:"Prepare review summary",approval:"Request simulated approval",recommend:"Draft response recommendation"};
export const initialSteps: Step[] = [{id:1,action:"inspect",when:"always"},{id:2,action:"summarize",when:"always"},{id:3,action:"approval",when:"elevated"},{id:4,action:"recommend",when:"elevated"}];
export function simulate(steps: readonly Step[], alert: DemoAlert, approved: readonly number[]) {
  if (!steps.length || steps.length > 12 || new Set(steps.map(s=>s.id)).size !== steps.length || steps.some(s=>!actions.includes(s.action)||!['always','elevated'].includes(s.when))) throw new Error("Invalid workflow.");
  let waiting=false, granted=false;
  return steps.map(step=>{
    let state="Simulated", detail="";
    if(waiting){state="Waiting";detail="An earlier approval gate is pending.";}
    else if(step.when==="elevated"&&!['Critical','High'].includes(alert.severity)){state="Skipped";detail="Severity condition did not match.";}
    else if(step.action==="approval"){granted=approved.includes(step.id);waiting=!granted;state=granted?"Approved (demo)":"Approval required";detail="No real authorization or dispatch occurs.";}
    else if(step.action==="recommend"&&!granted){state="Blocked";detail="A matching prior approval gate is required.";}
    else if(step.action==="inspect")detail=`${alert.id} · ${alert.asset} · ${alert.severity}`;
    else if(step.action==="summarize")detail=alert.summary;
    else detail=alert.next+" Recommendation only; no action executed.";
    return {id:step.id,action:step.action,state,detail};
  });
}

export const ruleFields = ["source","severity","asset","actor","indicator","title"] as const;
export const defaultRule = JSON.stringify({title:"Synthetic identity signal",logsource:{category:"demo"},detection:{selection:{source:"Identity",severity:["High","Critical"]},condition:"selection"}},null,2);
type RuleField=typeof ruleFields[number];
type Rule = {title:string;logsource:{category:"demo"};detection:{selection:Partial<Record<RuleField,string|string[]>>;condition:"selection"}};
const plain=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==="object"&&!Array.isArray(x)&&Object.getPrototypeOf(x)===Object.prototype;
const only=(x:Record<string,unknown>,keys:string[])=>Object.keys(x).every(k=>keys.includes(k));
export function parseRule(text:string):{rule:Rule|null;error:string}{
  const bad=(error:string)=>({rule:null,error});
  if(text.length>8000)return bad("Rule exceeds 8,000 characters.");
  let raw:unknown;try{raw=JSON.parse(text);}catch{return bad("Use valid JSON (a YAML 1.2-compatible subset).");}
  if(!plain(raw)||!only(raw,["title","logsource","detection"])||typeof raw.title!=="string"||!raw.title.trim()||raw.title.length>160)return bad("Provide a title, logsource and detection only.");
  const {logsource,detection}=raw;
  if(!plain(logsource)||!only(logsource,["category"])||logsource.category!=="demo")return bad('logsource.category must be "demo".');
  if(!plain(detection)||!only(detection,["selection","condition"])||detection.condition!=="selection"||!plain(detection.selection))return bad('Only detection.selection with condition "selection" is supported.');
  const entries=Object.entries(detection.selection);
  if(!entries.length||entries.some(([k,v])=>!ruleFields.some(f=>f===k)||!(typeof v==="string"?v.trim().length>0&&v.length<=200:Array.isArray(v)&&v.length>0&&v.length<=20&&v.every(s=>typeof s==="string"&&s.trim().length>0&&s.length<=200))))return bad("Selection must use supported fields with nonempty strings or arrays of strings.");
  return {rule:raw as Rule,error:""};
}
export function testRule(text:string,records:readonly DemoAlert[]){
  const {rule,error}=parseRule(text);if(!rule)return {records:[] as DemoAlert[],error};
  const matches=records.filter(a=>Object.entries(rule.detection.selection).every(([key,value])=>(Array.isArray(value)?value:[value]).some(v=>v.toLowerCase()===a[key as RuleField].toLowerCase())));
  return {records:matches,error:""};
}

export const evidence = [
  {id:"EV-001",caseId:"INC-021",name:"synthetic-identity.txt",content:"SYNTHETIC FIXTURE\nNTX-1042 | LAB-APP-07 | svc-build | 192.0.2.42\n",sha256:"bec6db33b1582d1d1eb4cba877dbe8083d5de9f4a88aeded2235508c5db86e0b"},
  {id:"EV-002",caseId:"INC-022",name:"synthetic-inventory.txt",content:"SYNTHETIC FIXTURE\nNTX-1039 | LAB-WS-12 | version:baseline\n",sha256:"5c8653346d216d392464ffe7362b3041afdd6058039e7f319736681027d665fe"},
  {id:"EV-003",caseId:"INC-023",name:"synthetic-role.txt",content:"SYNTHETIC FIXTURE\nNTX-1038 | LAB-ID-02 | role:operator\n",sha256:"720a4007366490e7b37533fe47c0f70690f2626c2fac4ce971a29544223ed9d4"},
] as const;
export async function sha256(text:string){const bytes=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(text));return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,"0")).join("");}
export async function verifyEvidence(content:string,expected:string){return (await sha256(content))===expected;}

export const scenarios = [
  {id:"LAB-01",caseId:"INC-021",title:"Service identity anomaly",level:"Intermediate",question:"What is the most defensible first step after an unusual service account sign-in?",options:["Declare credential compromise immediately","Compare the sign-in with approved deployment windows and identity baseline","Disable the account without approval"],correct:1,explanation:"An anomaly is a lead, not proof. Establish expected behavior and preserve the related observations before escalating."},
  {id:"LAB-02",caseId:"INC-022",title:"Inventory drift",level:"Foundation",question:"A software version differs from inventory. What should you establish first?",options:["Compare the version against the approved baseline and change history","Assume the host is infected","Delete the inventory record"],correct:0,explanation:"A version difference can be an authorized update. Check change history and document the discrepancy."},
  {id:"LAB-03",caseId:"INC-023",title:"Unexpected permissions",level:"Intermediate",question:"Repeated sign-in failures precede an unexpected role change. What conclusion is justified?",options:["The account was definitely brute-forced","The role change is harmless","Review approval records and correlated account activity before attributing intent"],correct:2,explanation:"The observations warrant investigation but cannot establish intent or causation alone."},
] as const;
export const adapters = [
  {id:"identity",name:"Identity events",source:"Identity",description:"Authentication and permission observations"},
  {id:"endpoint",name:"Endpoint events",source:"Endpoint",description:"Endpoint policy observations"},
  {id:"network",name:"Network events",source:"Network",description:"DNS and connection observations"},
  {id:"inventory",name:"Inventory events",source:"Inventory",description:"Asset baseline observations"},
] as const;
export function previewAdapter(id:string,records:readonly DemoAlert[]){const adapter=adapters.find(a=>a.id===id);if(!adapter)return [];return records.filter(a=>a.source===adapter.source).map(a=>({dataset:"SYNTHETIC",id:a.id,source:a.source,asset:a.asset,actor:a.actor,severity:a.severity,time:a.time}));}
