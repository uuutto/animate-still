const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const files={mask:'assets/mask.png',pack:'downloads/animate-still.zip'};
for(const id of ['pond','snow','race','bay']){
 files[id]='assets/'+id+'.mp4';
 files[id+'Pic']='assets/'+id+'.webp';
}
const embedded=typeof asset!=='undefined';
$('#size').textContent='ZIP · '+packMB+' MB';
const urlCache={};
function url(k){
 if(!embedded) return files[k];
 if(urlCache[k])return urlCache[k];
 const type=k==='pack'?'application/zip':k==='mask'?'image/png':k.endsWith('Pic')?'image/webp':'video/mp4';
 const s=atob(asset[k]), arr=new Uint8Array(s.length);
 for(let i=0;i<s.length;i++)arr[i]=s.charCodeAt(i);
 delete asset[k];
 return urlCache[k]=URL.createObjectURL(new Blob([arr],{type}));
}
function pressed(el,v){el.setAttribute("aria-pressed",String(v))}
function choose(list,identity){for(const el of $$(list))pressed(el,el===identity)}
let timer;
function tell(message){
 const t=$('#feedback');t.textContent=message;t.classList.add('on');
 clearTimeout(timer);timer=setTimeout(()=>t.classList.remove('on'),2900);
}
function save(href,name){
 const a=document.createElement('a');a.href=href;a.download=name;document.body.append(a);a.click();a.remove();
}
$$('[data-download]').forEach(b=>b.onclick=()=>save(url('pack'),'插画转动图工作流-工具包.zip'));
const offline=$('#offline');
offline.hidden=embedded;
async function getFile(path){
 const res=await fetch(path);
 if(!res.ok) throw Error(path);
 return res;
}
async function asBase64(path){
 const blob=await (await getFile(path)).blob();
 return new Promise((resolve,reject)=>{
  const reader=new FileReader();
  reader.onload=()=>resolve(reader.result.split(',')[1]);
  reader.onerror=reject;
  reader.readAsDataURL(blob);
 });
}
offline.onclick=async()=>{
 const label=offline.lastChild, text=label.textContent;
 offline.disabled=true;label.textContent='正在打包…';
 try{
  const [html,css,js]=await Promise.all(['index.html','style.css','client.js'].map(async p=>(await getFile(p)).text()));
  const map=Object.fromEntries(await Promise.all(Object.entries(files).map(async ([k,path])=>[k,await asBase64(path)])));
  const data='const standard='+JSON.stringify(standard).replaceAll('<','\\u003c')+'; const packMB='+JSON.stringify(packMB)+'; const asset='+JSON.stringify(map)+';';
  const end='<'+'/script>';
  const result=html.replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+css+'</style>')
   .replace('<script src="content.js">'+end,()=>'<script>'+data+end)
   .replace('<script src="client.js">'+end,()=>'<script>'+js+end);
  const file=URL.createObjectURL(new Blob([result],{type:'text/html;charset=utf-8'}));
  save(file,'插画转动图工作流.html');
  setTimeout(()=>URL.revokeObjectURL(file),60000);
 }catch{tell('打包未完成，请联网打开在线教程再试。')}
 finally{label.textContent=text;offline.disabled=false}
};
const model={
 auto:{tip:"让 Codex 看图选动作。第一次可以只试一处，例如发梢随风轻摆，背景的直线保持笔直。"},
 hair:{tip:"附上原画和已有的眨眼脚本。先看闭眼时的刘海，再看发梢抬起时露出的背景。只有长发需要重新调风力。",direct:"主动作是长发随风摆动。固定发根和发夹，让不同发束的发梢稍微错开。保留原有眨眼、视线和刘海。若没有旧脚本，按原画眼角绘制眼睑和睫毛。保持头部、嘴角、衣领、身体、背景和镜头固定。预览闭眼帧和摆幅最大的帧。"},
 pond:{title:"风过荷塘",num:"01",note:"两束头发先后扬起，水纹从荷梗后方掠过。",tip:"想象风从一侧吹过。发梢先动，裙边稍晚跟上，水纹只影响水面。",direct:"主动作是发梢随风扬起。固定发根，让前后两束有时间差，裙摆稍后响应。水面有透视压扁的细波和碎光，保护岸线、入水点和人物轮廓。"},
 snow:{title:"雪暮道口",num:"02",note:"远雪落在人物身后，近处的雪花掠过发梢。",tip:"用大小、清晰度和速度表现雪花的远近。避免把头发后面的屋顶和铁轨一起拉弯。",direct:"主动作是分层落雪。细小的远雪被人物遮住，近处偶尔飘过虚焦雪片。长发顺风轻摆，人物可以偶尔眨眼。保持眼神、屋檐和铁轨稳定。"},
 race:{title:"赛道风起",num:"03",note:"旗角和发尾迎风起伏，双手握住的旗杆保持笔直。",tip:"找出支点。风吹动旗子的外缘，握旗的手、旗杆和衣服上的文字应当稳定。",direct:"主动作是旗面受风起伏，从旗杆向外角传递，褶皱明暗跟着变化。长发顺风稍后响应，远处灯光轻微明灭。保护握旗的双手、笔直的旗杆、文字和赛道线。"},
 bay:{tip:"让雨落在玻璃外，热气从杯口升起。比对教程里的遮罩，看看哪里需要保留细小的空隙。",direct:"主动作是窗外的斜雨，玻璃上有少量水滴。扣除窗框、人物、杯身和衣袖，保留杯柄内的空隙。热气从杯口内侧升起并淡出，人物偶尔自然眨眼。"}
};
const movie=$('#movie'), still=$('#still'), range=$('#scrub'), play=$('#play'), bay=$('#bay');
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
const tryPlay=async v=>{
 try{await v.play()}catch(e){if(e.name!=='AbortError')tell('请点击播放，或换用支持 MP4 的浏览器。')}
};
function progress(){
 const t=movie.currentTime||0;
 range.value=t;range.style.setProperty('--progress',t/8*100+'%');
 $('#clock').textContent=t.toFixed(1)+' / 8s';
}
function icon(){
 const on=!movie.paused && !movie.hidden;
 play.setAttribute('aria-label',on?'暂停':'播放');
 play.querySelector('use').setAttribute('href',on?'#pause':'#start');
}
function showFilm(v){
 pressed($('#raw'),!v);pressed($('#film'),v);
 movie.hidden=!v;still.hidden=v;
 if(!v)movie.pause();
 icon();
}
function openScene(btn,autoPlay=true){
 const k=btn.dataset.id,m=model[k];
 choose('.case',btn);
 movie.pause();movie.poster=url(k+'Pic');still.src=movie.poster;still.alt=m.title+'原画';
 movie.src=url(k);movie.setAttribute('aria-label',m.title+'，8 秒循环');
 $('#canvas').dataset.scene=k;
 $('#note').textContent=m.note;$('#num').textContent=m.num;$('#titleSide').textContent=m.title;
 showFilm(true);progress();
 if(autoPlay)tryPlay(movie);
}
movie.onplay=movie.onpause=icon;movie.ontimeupdate=progress;
movie.onloadedmetadata=progress;
movie.onerror=()=>{showFilm(false);tell('当前浏览器无法解码 MP4，请换用其他浏览器。')};
$$('.case').forEach(btn=>{btn.querySelector('img').src=url(btn.dataset.id+'Pic');btn.onclick=()=>openScene(btn)});
$('#raw').onclick=()=>showFilm(false);
$('#film').onclick=()=>{showFilm(true);tryPlay(movie)};
play.onclick=()=>{if(movie.paused||movie.hidden){showFilm(true);tryPlay(movie)}else movie.pause()};
range.oninput=()=>{const t=Number(range.value);showFilm(true);movie.pause();movie.currentTime=Math.min(t,8-1/30);progress()};
const requested=new URLSearchParams(location.search).get('scene');
openScene($$('.case').find(btn=>btn.dataset.id===requested)||$('.case'),!reduced);
$('#bayPic').src=url('bayPic');$('#mask').src=url('mask');
bay.poster=url('bayPic');bay.src=url('bay');
bay.onplay=bay.onpause=()=>{$('#bayPlay').textContent=bay.paused?'播放':'暂停'};
$('#bayPlay').onclick=()=>bay.paused?tryPlay(bay):bay.pause();
$$('#modes button').forEach(b=>b.onclick=()=>{
 const mode=b.dataset.view, clip=mode==='clip';
 choose('#modes button',b);
 $('#mask').hidden=mode!=='mask';$('#bayPic').hidden=clip;
 bay.hidden=$('#bayPlay').hidden=!clip;
 $('#bayLength').hidden=clip;
 if(clip) {bay.currentTime=0;tryPlay(bay)}else bay.pause();
});
let sec=8, scene='auto', output=$('#output');
function refresh(){
 const m=model[scene], parts=standard.split('\n\n');
 if(m.direct)parts[1]=m.direct+' 画中没有的元素跳过，先说明哪些部位动、哪些部位固定。保持原画的构图、神态、笔触和配色。';
 output.value=parts.join('\n\n').replace('8 秒',sec+' 秒').replace('240 帧',sec*30+' 帧').replace('160 帧',sec*20+' 帧');
 output.scrollTop=0;$('#explain').textContent=m.tip;
}
$$('#choose button').forEach(b=>b.onclick=()=>{if(b.dataset.key!==scene){scene=b.dataset.key;choose('#choose button',b);refresh()}});
$$('#duration button').forEach(b=>b.onclick=()=>{if(+b.dataset.sec!==sec){sec=+b.dataset.sec;choose('#duration button',b);refresh()}});
const preset=new URLSearchParams(location.search).get('prompt');
const match=$$('#choose button').find(b=>b.dataset.key===preset);
if(match){scene=match.dataset.key;choose('#choose button',match)}
refresh();
$('#copy').onclick=async()=>{
 if(!output.value.trim())return tell("请先写下想动的细节。");
 try{await navigator.clipboard.writeText(output.value);tell("提示词已复制，附上原图后粘贴即可。")}
 catch{
  output.focus();output.select();let ok=false;
  try{ok=document.execCommand("copy")}catch{}
  tell(ok?"已复制提示词":"提示词已选中，请手动复制。");
 }
};
$('#txt').onclick=()=>{
 if(!output.value.trim())return tell("请先写下想动的细节。");
 const href=URL.createObjectURL(new Blob([output.value],{type:'text/plain;charset=utf-8'}));
 save(href,'插画转动图工作流-'+sec+'秒提示词.txt');setTimeout(()=>URL.revokeObjectURL(href),30000);
};
