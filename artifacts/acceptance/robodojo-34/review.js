'use strict';
const el=id=>document.getElementById(id), all=REVIEW.tasks, labels=['头部','左腕','右腕'];
const pad=n=>String(n).padStart(2,'0'), fps=25;
let current, visible=[], playing=false, generation=0, primary=0;
const screens=document.querySelector('.screens');
// 一个解码器驱动三个画面，切换主视角时无需重新加载。
const video=document.createElement('video');
video.muted=true;
video.playsInline=true;
video.preload='auto';
video.onerror=()=>{pause();el('warn').textContent='无法播放视频。请完整解压文件夹并使用支持 H.264 的浏览器。'};
const views=labels.map((label,i)=>{
  const btn=document.createElement('button');
  btn.innerHTML='<canvas width="640" height="480"></canvas><span>'+label+'</span>';
  btn.ariaLabel='切换到'+label;
  btn.onclick=()=>{if(primary===i)toggle();else focusCamera(i)};
  screens.append(btn);
  return btn.firstChild;
});
function paint(){
  if(video.readyState<2)return;
  const w=video.videoWidth/3,h=video.videoHeight/2;
  views.forEach((canvas,i)=>{
    const x=i?2*w:0, y=i===2?h:0, scale=i?1:2;
    canvas.getContext('2d').drawImage(video,x,y,w*scale,h*scale,0,0,640,480);
  });
}
video.onloadeddata=video.onseeked=paint;
function focusCamera(i){
  primary=i;
  views.forEach((v,j)=>v.parentElement.classList.toggle('big',j===i));
}
function badge(t){return t.success?'成功':'未成功'}
function filter(){
  const q=el('query').value.trim().toLowerCase();
  visible=all.filter(t=>[pad(t.id),t.key,t.title].some(x=>x.toLowerCase().includes(q)) &&
    (!el('group').value||t.group===el('group').value)&&(!el('status').value||badge(t)===el('status').value));
  el('count').textContent=visible.length+' / 34';
  el('list').replaceChildren();
  visible.forEach(t=>{
    const b=document.createElement('button');
    b.dataset.id=t.id;
    b.innerHTML='<em>'+pad(t.id)+'</em><b>'+t.title+'<small>'+t.group+'</small></b><span class="'+(t.success?'ok':'bad')+'">'+(t.success?'✓ ':'× ')+t.score+'</span>';
    b.onclick=()=>select(t);
    el('list').append(b);
  });
  if(!visible.length){el('list').innerHTML='<p class="empty">没有匹配的任务。请调整筛选条件。</p>';pause()}
  else if(!visible.includes(current))select(visible[0]);
  updateList();
}
function updateList(){
  const idx=visible.indexOf(current);
  el('prev').disabled=idx<=0;el('next').disabled=idx<0||idx>=visible.length-1;
  el('list').querySelectorAll('button').forEach(b=>{
    const active=+b.dataset.id===current.id;
    b.classList.toggle('active',active);
    b.setAttribute('aria-current',String(active));
    if(active){
      const box=el('list'),r=b.getBoundingClientRect(),l=box.getBoundingClientRect();
      if(r.top<l.top||r.bottom>l.bottom)box.scrollTop+=r.top-l.top-box.clientHeight/2+b.clientHeight/2;
    }
  });
}
function pause(){
  generation++;playing=false;video.pause();
  el('play').textContent='▶';el('play').ariaLabel='播放';
}
function display(k){
  const [step,goal]=current.timeline[k];
  el('seek').value=k;el('frame').textContent=(k+1)+' / '+current.timeline.length;
  el('goal').textContent=goal;el('step').textContent=step+' / '+current.steps+' 步';
  const b=el('timeline').children[k];
  el('timeline').querySelector('.active')?.classList.remove('active');
  if(b)b.classList.add('active');
}
function seek(k){
  pause();
  k=Math.min(current.timeline.length-1,Math.max(0,k));
  video.currentTime=(k+.1)/fps;
  display(k);
}
function select(t,autoplay=false){
  if(!t)return;
  pause();current=t;
  if(location.hash!=='#'+t.id)location.replace('#'+t.id);
  el('name').textContent=pad(t.id)+'　'+t.title;
  el('key').textContent=t.key;
  el('badge').className=t.success?'ok':'bad';
  el('badge').textContent=badge(t)+' · '+t.score+' 分';
  el('warn').textContent='';
  el('links').replaceChildren();
  views.forEach(c=>c.getContext('2d').clearRect(0,0,640,480));
  video.src=t.videos[0];video.load();
  const a=document.createElement('a');
  a.download='';a.href=t.videos[0];a.textContent='↓ 三视角 MP4';
  el('links').append(a);
  const secs=Math.round(t.seconds);
  el('info').innerHTML=[['回合耗时',Math.floor(secs/60)+' 分 '+secs%60+' 秒'],['仿真步数',t.steps],['模型请求',t.requests+' 次'],['估算费用','$'+Number(t.usd).toFixed(2)]].map(([a,b])=>'<span>'+a+'<b>'+b+'</b></span>').join('');
  el('timeline').replaceChildren();
  t.timeline.forEach(([step,goal],k)=>{
    const b=document.createElement('button');
    b.textContent='第 '+step+' 步　'+goal;
    b.onclick=()=>seek(k);
    el('timeline').append(b);
  });
  el('seek').max=t.timeline.length-1;display(0);updateList();
  if(autoplay)toggle();
}
function toggle(){
  if(playing){pause();return}
  if(+el('seek').value===current.timeline.length-1)seek(0);
  const id=++generation;
  playing=true;el('play').textContent='Ⅱ';el('play').ariaLabel='暂停';
  video.playbackRate=+el('speed').value;
  video.play().then(()=>{
    function tick(){
      if(!playing||id!==generation)return;
      const pos=video.currentTime, k=Math.min(current.timeline.length-1,Math.floor(pos*fps));
      if(+el('seek').value!==k)display(k);
      paint();
      requestAnimationFrame(tick);
    }
    tick();
  }).catch(()=>{if(id===generation){pause();el('warn').textContent='播放未开始。请重试，或下载视频查看。'}});
}
video.onended=()=>{
  if(!playing)return;
  const next=visible[visible.indexOf(current)+1];
  seek(current.timeline.length-1);
  if(el('auto').checked&&next)select(next,true);
};
el('play').onclick=toggle;
el('back').onclick=()=>seek(+el('seek').value-1);
el('forward').onclick=()=>seek(+el('seek').value+1);
el('seek').oninput=e=>seek(+e.target.value);
el('speed').onchange=e=>video.playbackRate=+e.target.value;
el('prev').onclick=()=>select(visible[visible.indexOf(current)-1]);
el('next').onclick=()=>select(visible[visible.indexOf(current)+1]);
el('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():el('stage').requestFullscreen();
for(const id of ['query','group','status'])el(id).oninput=filter;
for(const group of new Set(all.map(t=>t.group))){
  const ts=all.filter(t=>t.group===group),n=ts.filter(t=>t.success).length,percent=+(100*n/ts.length).toFixed(2);
  el('bars').innerHTML+='<span>'+group+'<b>'+percent+'%　<small>'+n+' / '+ts.length+'</small></b><i style="--rate:'+percent+'%"></i></span>';
}
focusCamera(0);
current=all.find(t=>t.id===Number(location.hash.slice(1)))||all[0];
filter();select(current);
window.onhashchange=()=>{
  const t=all.find(x=>x.id===Number(location.hash.slice(1)));
  if(!t||t===current)return;
  if(!visible.includes(t)){for(const id of ['query','group','status'])el(id).value='';filter()}
  select(t);
};
