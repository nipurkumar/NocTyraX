"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { has } from "../../lib/advanced-access";
import { organizationRequest, RequestError, type Access } from "../../lib/organizations";
import { socRequest, type StudioView, type StudioAction, type OperationalItem } from "../../lib/soc";
import { decodeBytes, downloadBlob, downloadJson, encodeBytes, reportCsv, MAX_EVIDENCE_BYTES, type SavedReport } from "../../lib/studio-data";
import { ReportSpace } from "./report-space";

type Row = {id: string; kind?: string; body?: string; title?: string; state?: string; created_by?: string; created_at: string; incident_id?: string; claimed_by?: string; due_at?: string; overdue?: boolean; filename?: string; provenance?: string; sha256?: string; size?: number};
type Page<T=Row> = {items: T[]; has_more: boolean};
const reportNames: Record<string,string> = {operations:"SOC operations",executive:"Executive security summary",incident:"Incident activity",intelligence:"Threat intelligence",detection:"Detection activity",analyst:"Team activity (not performance ranking)",assets:"Asset registration",audit:"Audit activity"};
const readable = (value: string) => value.replaceAll("_", " ");
const date = (value?: string) => value ? new Date(value).toLocaleString() : "—";
function canView(access: Access, view: StudioView) {
  if(view==="analytics")return has(access,"reports.read");
  if(view==="collaboration")return has(access,"incidents.read","incidents.investigate");
  if(view==="custody")return has(access,"incidents.read","evidence.read");
  return has(access,"organization.manage");
}
function Pagination({offset,more,onChange,disabled}: {offset:number;more:boolean;onChange:(v:number)=>void;disabled:boolean}) {
  return <div className="nx-toolbar"><button className="button" disabled={disabled||offset===0} onClick={()=>onChange(Math.max(0,offset-50))}>Previous</button><span>Page {offset/50+1}</span><button className="button" disabled={disabled||!more||offset>=10000} onClick={()=>onChange(offset+50)}>Next</button></div>;
}
export function StudioConsole({tenant,view}: {tenant:string;view:StudioView}) {
  const [access,setAccess]=useState<Access|null>(null),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(""),[message,setMessage]=useState("");
  const [kinds,setKinds]=useState<string[]>([]),[report,setReport]=useState<SavedReport|null>(null),[page,setPage]=useState<Page|null>(null),[tasks,setTasks]=useState<Page|null>(null),[inbox,setInbox]=useState<Page|null>(null);
  const [cases,setCases]=useState<Page<OperationalItem>|null>(null),[caseOffset,setCaseOffset]=useState(0),[selected,setSelected]=useState(""),[offset,setOffset]=useState(0),[taskOffset,setTaskOffset]=useState(0),[inboxOffset,setInboxOffset]=useState(0),[revision,setRevision]=useState(0);
  const [admin,setAdmin]=useState<Record<string,unknown>|null>(null);
  const mounted=useRef(false),lock=useRef(false);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  const chosen=cases?.items.find(c=>c.id===selected);
  const open=chosen?.state==="open";
  useEffect(()=>{
    let active=true; const controller=new AbortController(); const signal=controller.signal;
    setLoading(true);setError("");setPage(null);setTasks(null);setInbox(null);
    (async()=>{
      const a=await organizationRequest<Access>(`${tenant}/access`);if(!active)return;setAccess(a);
      if(!canView(a,view)){setReport(null);setCases(null);setAdmin(null);return;}
      if(view==="analytics"){
        const [catalog,history]=await Promise.all([socRequest<{kinds:string[]}>(tenant,"studio-report-kinds",{signal}),socRequest<Page>(tenant,"studio-reports",{offset,signal})]);
        if(active){setKinds(catalog.kinds);setPage(history);setReport(old=>old&&catalog.kinds.includes(old.snapshot.kind)?old:null);}
      }else if(view==="assurance"){
        const data=await socRequest<Record<string,unknown>>(tenant,"studio-admin",{signal});if(active)setAdmin(data);
      }else{
        const list=await socRequest<Page<OperationalItem>>(tenant,"incidents",{offset:caseOffset,signal});if(!active)return;setCases(list);
        const id=list.items.some(c=>c.id===selected)?selected:list.items[0]?.id??"";
        if(id!==selected){setSelected(id);setOffset(0);setTaskOffset(0);return;}
        if(view==="collaboration"){
          const incoming=await socRequest<Page>(tenant,"case-inbox",{offset:inboxOffset,signal});if(active)setInbox(incoming);
          if(id){const [notes,work]=await Promise.all([socRequest<Page>(tenant,"case-notes",{id,offset,signal}),socRequest<Page>(tenant,"case-tasks",{id,offset:taskOffset,signal})]);if(active){setPage(notes);setTasks(work);}}
        }else if(id){const files=await socRequest<Page>(tenant,"evidence-files",{id,offset,signal});if(active)setPage(files);}
      }
    })().catch(f=>{if(active){if(f instanceof RequestError&&f.status===401)location.replace("/sign-in");else setError(f instanceof Error?f.message:"Request failed");}}).finally(()=>{if(active)setLoading(false);});
    return()=>{active=false;controller.abort();};
  },[tenant,view,caseOffset,selected,offset,taskOffset,inboxOffset,revision]);
  async function mutate<T>(action:StudioAction,payload:Record<string,unknown>,label:string,after?:(result:T)=>void,refresh=true) {
    if(lock.current||loading)return;
    lock.current=true;setBusy(true);setError("");setMessage("");
    try{const result=await socRequest<T>(tenant,action,{payload});if(mounted.current){after?.(result);setMessage(label);if(refresh)setRevision(v=>v+1);}}
    catch(f){if(mounted.current){if(f instanceof RequestError&&f.status===401)location.replace("/sign-in");else setError(f instanceof Error?f.message:"Request failed");}}
    finally{lock.current=false;if(mounted.current)setBusy(false);}
  }
  function submit(e:FormEvent<HTMLFormElement>,action:StudioAction,label:string,transform:(data:FormData)=>Record<string,unknown>){e.preventDefault();const form=e.currentTarget;const payload=transform(new FormData(form));void mutate(action,payload,label,()=>form.reset());}
  async function capture(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const form=e.currentTarget;const data=new FormData(form);const file=data.get("file");
    if(!(file instanceof File)||!file.size||file.size>MAX_EVIDENCE_BYTES){setError("Choose a file between 1 byte and 256 KiB.");return;}
    if(!/^[A-Za-z0-9][A-Za-z0-9_. -]{0,119}$/.test(file.name)){setError("Use a simple ASCII filename, without paths, up to 120 characters.");return;}
    if(!window.confirm("Store these original bytes as immutable authorized evidence? The file is not scanned or executed."))return;
    try{const content=encodeBytes(new Uint8Array(await file.arrayBuffer()));if(mounted.current)await mutate("evidence-file-add",{incident_id:selected,filename:file.name,provenance:data.get("provenance"),content},"Evidence captured and hashed.",()=>form.reset());}catch(f){if(mounted.current)setError(f instanceof Error?f.message:"File could not be read.");}
  }
  function exportEvidence(row:Row,manifestOnly:boolean){
    if(!window.confirm(manifestOnly?"Export the authorized evidence manifest?":"Download untrusted evidence as an inert .bin file? Do not open or execute it outside an authorized analysis environment."))return;
    void mutate<{manifest:Record<string,unknown>;content:string|null}>("evidence-file-export",{id:row.id,include_content:!manifestOnly},"Evidence integrity verified and export recorded.",result=>{
      if(manifestOnly)downloadJson(result.manifest,`noctyrax-evidence-${row.id}.json`);
      else if(result.content) downloadBlob(new Blob([decodeBytes(result.content)],{type:"application/octet-stream"}),`evidence-${row.id}.bin`);
    },false);
  }
  const disabled=busy||loading;
  if(!access&&loading)return <section className="nx-panel" role="status">Verifying organization access…</section>;
  if(!access)return <section className="nx-panel"><p role="alert">{error||"Access unavailable."}</p><button className="button" onClick={()=>setRevision(v=>v+1)}>Retry</button></section>;
  if(!canView(access,view))return <section className="nx-panel"><h2>Restricted capability</h2><p>Your current organization grants or MFA session do not permit this workspace.</p><a className="button" href="/account">Account security</a></section>;
  return <div className="nx-final">
    <section className="nx-panel nx-final-hero nx-no-print"><span className="mono mission-kicker">NOCTYRAX / OPERATIONS STUDIO</span><h2>{view==="analytics"?"Evidence-led reporting":view==="collaboration"?"Investigation handover":view==="custody"?"Immutable evidence custody":"Security assurance"}</h2><p>{view==="analytics"?"Generate timestamped, reproducible reports from authorized organization records.":view==="collaboration"?"Coordinate case notes, shift handovers and time-bound tasks.":view==="custody"?"Preserve small original files, record provenance and verify SHA-256 on export.":"Inspect the enforced runtime boundary and explicitly configured capability limits."}</p><div className="nx-final-heading"><span className="r5-chip">Authorized organization</span><button className="button" disabled={disabled} onClick={()=>setRevision(v=>v+1)}>Refresh</button></div></section>
    {error&&<p role="alert" className="ow-error nx-no-print">{error}</p>}{message&&<p role="status" className="nx-final-status nx-no-print">{message}</p>}{loading&&<p role="status" className="nx-no-print">Loading authorized records…</p>}
    {view==="analytics"&&<>
      {has(access,"reports.generate")&&<section className="nx-panel nx-no-print"><h3>Generate report</h3><form className="console-form" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void mutate<SavedReport>("studio-report-generate",{kind:f.get("kind"),days:Number(f.get("days"))},"Report saved with integrity digest.",setReport);}}><fieldset disabled={disabled||!kinds.length}><div className="nx-final-form-grid"><label>Report category<select name="kind" required>{kinds.map(k=><option key={k} value={k}>{reportNames[k]??k}</option>)}</select></label><label>UTC days<select name="days"><option value="7">7 days</option><option value="14">14 days</option><option value="30">30 days</option></select></label></div><button className="button primary">Generate and save</button></fieldset></form></section>}
      {report&&<><section className="nx-panel nx-final-report"><div className="nx-final-heading"><div><span className="mono mission-kicker">{access.organization.display_name||access.organization.slug} / REPORT</span><h2>{reportNames[report.snapshot.kind]??report.snapshot.kind}</h2></div><span className="r5-chip">Saved snapshot</span></div><p>{report.snapshot.start} — {report.snapshot.end}</p><div className="nx-final-metrics">{report.snapshot.metrics.map(m=><div key={m}><small>{readable(m)}</small><strong>{report.snapshot.totals[m].toLocaleString()}</strong></div>)}</div><p>{report.snapshot.methodology}</p><div className="nx-final-scroll"><table className="nx-final-table"><caption>Recorded daily counts (UTC)</caption><thead><tr><th scope="col">Date</th>{report.snapshot.metrics.map(m=><th scope="col" key={m}>{readable(m)}</th>)}</tr></thead><tbody>{report.snapshot.series.map(row=><tr key={row.day}><th scope="row">{row.day}</th>{report.snapshot.metrics.map(m=><td key={m}>{row[m]}</td>)}</tr>)}</tbody></table></div><p className="mono nx-final-hash">SHA-256: {report.sha256}</p><div className="r5-actions nx-no-print"><button className="button" disabled={disabled} onClick={()=>downloadJson(report,`noctyrax-report-${report.id}.json`)}>JSON</button><button className="button" disabled={disabled} onClick={()=>downloadBlob(new Blob([reportCsv(report.snapshot)],{type:"text/csv;charset=utf-8"}),`noctyrax-report-${report.id}.csv`)}>CSV</button><button className="button primary" disabled={disabled} onClick={()=>window.print()}>Print / Save PDF</button></div></section><div className="nx-no-print"><ReportSpace report={report.snapshot}/></div></>}
      {page&&<section className="nx-panel nx-no-print"><h3>Report history</h3>{page.items.map(row=><article className="nx-final-record" key={row.id}><div><strong>{reportNames[row.kind??""]??row.kind}</strong><small>{date(row.created_at)}</small></div><button className="button" disabled={disabled} onClick={()=>void mutate<SavedReport>("studio-report-open",{id:row.id},"Saved report verified.",setReport,false)}>Open report</button></article>)}{!page.items.length&&<p>No saved reports in your authorized categories.</p>}<Pagination offset={offset} more={page.has_more} onChange={setOffset} disabled={disabled}/></section>}
    </>}
    {(view==="collaboration"||view==="custody")&&cases&&<section className="nx-panel"><h3>Choose incident</h3><label>Incident<select value={selected} disabled={disabled||!cases.items.length} onChange={e=>{setSelected(e.target.value);setOffset(0);setTaskOffset(0);}}>{cases.items.map(c=><option key={c.id} value={c.id}>{c.id} · {c.state}</option>)}</select></label>{!cases.items.length&&<p>No incidents on this page. Create an incident from an escalated alert first.</p>}<Pagination offset={caseOffset} more={cases.has_more} onChange={setCaseOffset} disabled={disabled}/>{chosen&&!open&&<p>Closed incident — records remain readable, new captures and task changes are disabled.</p>}</section>}
    {view==="collaboration"&&<>
      {inbox&&<section className="nx-panel"><h3>Work inbox</h3><p>Open tasks and tasks claimed by you in open incidents. Overdue status is calculated from the server clock.</p>{inbox.items.map(row=><article className="nx-final-record" key={row.id}><div><strong>{row.title}</strong><small>Incident {row.incident_id} · Due {date(row.due_at)}</small></div><span className="r5-chip">{row.overdue?"Overdue":row.state}</span></article>)}{!inbox.items.length&&<p>No outstanding tasks on this page.</p>}<Pagination offset={inboxOffset} more={inbox.has_more} onChange={setInboxOffset} disabled={disabled}/></section>}
      {chosen&&open&&<div className="nx-final-columns"><section className="nx-panel"><h3>Append case note</h3><form className="console-form" onSubmit={e=>submit(e,"case-note-add","Note recorded.",f=>({incident_id:selected,kind:f.get("kind"),body:f.get("body")}))}><fieldset disabled={disabled}><label>Note type<select name="kind"><option value="observation">Observation</option><option value="handover">Shift handover</option><option value="decision">Decision</option></select></label><label>Note<textarea name="body" rows={5} maxLength={1600} required/></label><button className="button primary">Record note</button></fieldset></form></section><section className="nx-panel"><h3>Create investigation task</h3><form className="console-form" onSubmit={e=>submit(e,"case-task-add","Task created.",f=>({incident_id:selected,title:f.get("title"),due_hours:Number(f.get("due_hours"))}))}><fieldset disabled={disabled}><label>Task title<input name="title" maxLength={160} required/></label><label>Due in hours<input name="due_hours" type="number" min={1} max={168} defaultValue={24} required/></label><button className="button primary">Create task</button></fieldset></form></section></div>}
      {tasks&&<section className="nx-panel"><h3>Case tasks</h3>{tasks.items.map(row=><article key={row.id} className="nx-final-record"><div><strong>{row.title}</strong><small>{row.state} · Due {date(row.due_at)}{row.overdue?" · OVERDUE":""}</small>{row.claimed_by&&<small>Claimed by {row.claimed_by===access.membership_id?"you":row.claimed_by}</small>}</div>{open&&row.state==="open"&&<button className="button" disabled={disabled} onClick={()=>void mutate("case-task-change",{id:row.id,action:"claim"},"Task claimed.")}>Claim</button>}{open&&row.state==="claimed"&&row.claimed_by===access.membership_id&&<div className="r5-actions"><button className="button primary" disabled={disabled} onClick={()=>void mutate("case-task-change",{id:row.id,action:"complete"},"Task completed.")}>Complete</button><button className="button" disabled={disabled} onClick={()=>void mutate("case-task-change",{id:row.id,action:"release"},"Task released.")}>Release</button></div>}{open&&["open","claimed"].includes(row.state??"")&&has(access,"incidents.close")&&<button className="button" disabled={disabled} onClick={()=>{const reason=window.prompt("Reason for cancelling this task (recorded in the case journal)");if(reason?.trim())void mutate("case-task-change",{id:row.id,action:"cancel",reason:reason.trim()},"Task cancelled and reason recorded.");}}>Cancel task</button>}</article>)}{!tasks.items.length&&<p>No tasks on this page.</p>}<Pagination offset={taskOffset} more={tasks.has_more} onChange={setTaskOffset} disabled={disabled}/></section>}
      {page&&<section className="nx-panel"><h3>Case journal</h3>{page.items.map(row=><article className="nx-final-note" key={row.id}><div className="nx-final-heading"><strong>{row.kind}</strong><small>{date(row.created_at)}</small></div><p>{row.body}</p><small>Member {row.created_by}</small></article>)}{!page.items.length&&<p>No notes on this page.</p>}<Pagination offset={offset} more={page.has_more} onChange={setOffset} disabled={disabled}/></section>}
    </>}
    {view==="custody"&&<>
      {chosen&&open&&has(access,"evidence.upload")&&<section className="nx-panel"><h3>Capture original bytes</h3><p>Maximum 256 KiB per file, 32 files per incident and 512 per organization. No malware scanning, inline rendering or executable processing. Use authorized evidence only.</p><form className="console-form" onSubmit={capture}><fieldset disabled={disabled}><label>Original file<input type="file" name="file" required/></label><label>Acquisition provenance<input name="provenance" maxLength={240} required/></label><button className="button primary">Capture evidence</button></fieldset></form></section>}
      {page&&<section className="nx-panel"><h3>Custody records</h3>{page.items.map(row=><article className="nx-final-note" key={row.id}><div className="nx-final-heading"><strong>{row.filename}</strong><span className="r5-chip">{row.size} bytes</span></div><p>{row.provenance}</p><small>{date(row.created_at)} · Member {row.created_by}</small><p className="mono nx-final-hash">{row.sha256}</p>{has(access,"evidence.export")&&<div className="r5-actions"><button className="button" disabled={disabled} onClick={()=>exportEvidence(row,true)}>Export manifest</button><button className="button" disabled={disabled} onClick={()=>exportEvidence(row,false)}>Download .bin</button></div>}</article>)}{!page.items.length&&<p>No captured files on this page.</p>}<Pagination offset={offset} more={page.has_more} onChange={setOffset} disabled={disabled}/><p>Manual manifest export uses the NocTyraX evidence schema. No automatic EviNexus import or external transfer is configured.</p></section>}
    </>}
    {view==="assurance"&&admin&&<section className="nx-panel"><h3>Runtime policy</h3><dl className="nx-final-policy">{Object.entries(admin).map(([k,v])=><div key={k}><dt>{readable(k)}</dt><dd>{readable(String(v))}</dd></div>)}</dl><p>Runtime database checks passed for this request. This is not a penetration test or a production certification. External AI and EviNexus transport remain disabled.</p><div className="r5-actions"><a className="button" href="/account">Authentication settings</a><a className="button" href="/account/activity">Account security history</a></div></section>}
  </div>;
}
