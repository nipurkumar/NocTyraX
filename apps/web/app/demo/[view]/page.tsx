import { notFound } from "next/navigation";
import { isView, views } from "../../../lib/demo";
import { DemoWorkspace } from "../workspace";

export function generateStaticParams(){return views.filter(v=>v.id!=="mission-control").map(v=>({view:v.id}));}
export const dynamicParams = false;
export default async function Page({params}:{params:Promise<{view:string}>}){
  const {view}=await params;
  if(!isView(view)||view==="mission-control")notFound();
  return <DemoWorkspace view={view}/>;
}
