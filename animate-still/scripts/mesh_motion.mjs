// Adapter for Mesh Avatar Studio 0.11.1. Read the local engine, never modify a checkout.
import {readFile} from 'node:fs/promises';
import {stdin} from 'node:process';

const src = await readFile(process.argv[2], 'utf8');
const windLine = /^([ \t]*)const wind = [^\n;]*cfg\.max[^\n;]*;/gm;
if (src.match(windLine)?.length !== 1 || !src.includes('export function createPhysics('))
  throw Error('Mesh physics.js 接口发生了变化。请检查风力输入，已停止渲染。');
// Replace just the free-running wind source, before integration and damping.
// The file is a standalone ES module in the supported release.
const code = src.replace(windLine, '$1const wind = cfg.breeze(t, j);');
const {createPhysics} = await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const chunks=[];
for await (const part of stdin) chunks.push(part);
const {seconds, strands, wind} = JSON.parse(Buffer.concat(chunks).toString('utf8'));
const tau=2*Math.PI, n=seconds*60;
const {sin} = Math;
for(const [i, s] of strands.entries()){
  s.name='lock-'+i;
  s.max*=wind;
  s.breeze=(time,j)=>{
    const u=j/3, t=tau*time/seconds;
    const p=s.phase+s.lag*u, f=s.flutter;
    const wave=.62*sin(2*t-p)+.23*sin(t-.61*p-.53)+.12*sin(3*t-1.1*p+.95*f)
             +.055*sin(5*t-1.4*p+.855*f);
    return s.max*(u**1.16)*(.63*wave+.045*sin(4*t+1.6*f-u));
  };
}
// The illustration's head, clothes and body are never submitted to avatar animation.
const fixed={applyHead(){},applyBody(){},TASSELS:[]};
const rig={strands,head:{maxRoll:0},body:{maxRoll:0}};
const {Physics}=createPhysics(fixed,rig);
const state=new Physics(), params={angleZ:0,bodyAngleZ:0};
const step=()=>state.step(params,1/60);
const sample=(i)=>state.out.strands.map((nodes,k)=>{
  const s=strands[k];
  return nodes.map(([x,y],j)=>[
    x*s.axis[0],
    x*s.axis[1]+y+s.max*s.lift*j/3*sin(2*tau*i/n-j/3*1.4+s.flutter*.25)
  ]);
});
// Warm the actual damped solver up until a complete period reproduces the
// preceding one, including velocities. Avoid a fake seam made by copying frame 0.
let previous, frames, error=Infinity;
for(let pass=0;pass<12;pass++){
  frames=[];
  for(let i=0;i<n;i++){frames.push(sample(i));step()}
  if(previous){
    error=0;
    for(let i=0;i<n;i++)for(let k=0;k<strands.length;k++)
      for(let j=0;j<4;j++)for(let d=0;d<2;d++)
        error=Math.max(error,Math.abs(frames[i][k][j][d]-previous[i][k][j][d]));
    if(error<.0001)break;
  }
  previous=frames;
}
if(!(error<.0001)) throw Error('弹簧未收敛。请检查刚度和时长。');
process.stdout.write(JSON.stringify({frames, error}));
