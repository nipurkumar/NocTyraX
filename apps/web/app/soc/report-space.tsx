"use client";

import { useEffect, useRef, useState } from "react";
import type { ReportSnapshot } from "../../lib/studio-data";

// Small, dependency-free WebGL scene. Render only on resize or control changes.
const VERTEX = `attribute vec3 position; attribute vec3 color; varying vec3 shade;
uniform float yaw; uniform float pitch; uniform float aspect;
void main(){float c=cos(yaw),s=sin(yaw),p=cos(pitch),q=sin(pitch);
vec3 v=vec3(c*position.x+s*position.z,position.y,-s*position.x+c*position.z);
v=vec3(v.x,p*v.y-q*v.z,q*v.y+p*v.z); gl_Position=vec4(v.x/max(1.0,aspect),v.y,-v.z*.3,1.0);shade=color;}`;
const FRAGMENT = `precision mediump float; varying vec3 shade; void main(){gl_FragColor=vec4(shade,1.0);}`;
function shader(gl: WebGLRenderingContext, type: number, source: string) {
  const s=gl.createShader(type); if (!s) throw new Error("Shader unavailable");
  gl.shaderSource(s,source); gl.compileShader(s);
  if (!gl.getShaderParameter(s,gl.COMPILE_STATUS)) { gl.deleteShader(s); throw new Error("Shader unavailable"); }
  return s;
}
function geometry(values: number[]) {
  const data: number[]=[];
  const max=Math.max(1,...values); const step=1.8/Math.max(1,values.length);
  const faces=[[0,1,2,0,2,3],[4,6,5,4,7,6],[0,4,5,0,5,1],[3,2,6,3,6,7],[1,5,6,1,6,2],[0,3,7,0,7,4]];
  const shades=[.64,.44,.42,1,.8,.53];
  values.forEach((value,i)=>{
    if (value<=0) return;
    const x=-.9+i*step, w=step*.72, y=-.6, h=1.15*value/max, z=-.18, d=.36;
    const v=[[x,y,z],[x+w,y,z],[x+w,y+h,z],[x,y+h,z],[x,y,z+d],[x+w,y,z+d],[x+w,y+h,z+d],[x,y+h,z+d]];
    faces.forEach((face,j)=>face.forEach(k=>data.push(...v[k],.72*shades[j],.93*shades[j],.29*shades[j])));
  });
  return new Float32Array(data);
}
export function ReportSpace({report}: {report: ReportSnapshot}) {
  const [metric,setMetric]=useState(report.metrics[0]);
  const [yaw,setYaw]=useState(-24),[pitch,setPitch]=useState(18),[fallback,setFallback]=useState(false);
  const canvas=useRef<HTMLCanvasElement>(null);
  const selected=report.metrics.includes(metric)?metric:report.metrics[0];
  const values=report.series.map(r=>Number(r[selected]??0));
  useEffect(()=>{
    const element=canvas.current; if (!element) return;
    const gl=element.getContext("webgl",{alpha:false,antialias:true,preserveDrawingBuffer:false});
    if (!gl) {setFallback(true);return;}
    let program: WebGLProgram|null=null, buffer: WebGLBuffer|null=null, vs: WebGLShader|null=null, fs: WebGLShader|null=null;
    let observer: ResizeObserver|undefined;
    const lost=(e: Event)=>{e.preventDefault();setFallback(true);};
    element.addEventListener("webglcontextlost",lost);
    try {
      vs=shader(gl,gl.VERTEX_SHADER,VERTEX);fs=shader(gl,gl.FRAGMENT_SHADER,FRAGMENT);
      program=gl.createProgram(); if(!program)throw new Error("Program unavailable");
      gl.attachShader(program,vs);gl.attachShader(program,fs);gl.linkProgram(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error("Program unavailable");
      gl.useProgram(program);buffer=gl.createBuffer();if(!buffer)throw new Error("Buffer unavailable");
      gl.bindBuffer(gl.ARRAY_BUFFER,buffer);const mesh=geometry(values);gl.bufferData(gl.ARRAY_BUFFER,mesh,gl.STATIC_DRAW);
      const position=gl.getAttribLocation(program,"position"), color=gl.getAttribLocation(program,"color");
      gl.enableVertexAttribArray(position);gl.vertexAttribPointer(position,3,gl.FLOAT,false,24,0);
      gl.enableVertexAttribArray(color);gl.vertexAttribPointer(color,3,gl.FLOAT,false,24,12);
      gl.uniform1f(gl.getUniformLocation(program,"yaw"),yaw*Math.PI/180);gl.uniform1f(gl.getUniformLocation(program,"pitch"),pitch*Math.PI/180);
      const aspect=gl.getUniformLocation(program,"aspect");
      const draw=()=>{if(gl.isContextLost())return;const ratio=Math.min(devicePixelRatio||1,1.5);element.width=Math.max(1,Math.round(element.clientWidth*ratio));element.height=Math.max(1,Math.round(element.clientHeight*ratio));gl.viewport(0,0,element.width,element.height);gl.uniform1f(aspect,element.width/element.height);gl.clearColor(.035,.045,.035,1);gl.enable(gl.DEPTH_TEST);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.drawArrays(gl.TRIANGLES,0,mesh.length/6);};
      draw();observer=new ResizeObserver(draw);observer.observe(element);setFallback(false);
    }catch{setFallback(true);}
    return()=>{observer?.disconnect();element.removeEventListener("webglcontextlost",lost);if(buffer)gl.deleteBuffer(buffer);if(program)gl.deleteProgram(program);if(vs)gl.deleteShader(vs);if(fs)gl.deleteShader(fs);};
  // Report changes are immutable; selected metric and orbit control the scene.
  },[report,selected,yaw,pitch]);
  return <section className="nx-panel nx-final-scene"><div className="nx-final-heading"><div><span className="mono mission-kicker">REAL DATA / SPATIAL ANALYTICS</span><h3>UTC activity surface</h3></div><label>Metric<select value={selected} onChange={e=>setMetric(e.target.value)}>{report.metrics.map(m=><option key={m} value={m}>{m.replaceAll("_"," ")}</option>)}</select></label></div>
    <div className="nx-final-canvas"><canvas ref={canvas} aria-hidden="true" style={{visibility:fallback?"hidden":"visible"}}/>{(fallback||values.every(v=>v===0))&&<div className="nx-final-canvas-message">{fallback?"3D renderer unavailable — exact values below.":"No recorded activity in this interval."}</div>}</div>
    <div className="nx-final-controls"><label>Yaw<input type="range" min="-60" max="60" value={yaw} onChange={e=>setYaw(Number(e.target.value))}/></label><label>Pitch<input type="range" min="0" max="45" value={pitch} onChange={e=>setPitch(Number(e.target.value))}/></label><button className="button" onClick={()=>{setYaw(-24);setPitch(18);}}>Reset view</button></div>
    <p>Each bar is one UTC day, scaled to the largest observed value for the selected metric. Zero counts are not drawn. Exact counts are in the table.</p>
  </section>;
}
