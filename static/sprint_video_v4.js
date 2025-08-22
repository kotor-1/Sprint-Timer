/* eslint-env browser */
/* global Konva */
import { makeLogger, setStatus } from "/static/lib/ui_debug.js";
import { wireVideoError, loadFileToVideo, makePosterFromVideo } from "/static/lib/video_loader.js";
const log=makeLogger(); const status=setStatus();
log('SV4 build 2025-08-24c');

const file=document.getElementById('file');
const modeSel=document.getElementById('mode');
const btnCal=document.getElementById('btn-calib');
const btnRun=document.getElementById('btn-run');
const vid=document.getElementById('vid');
const wrap=document.getElementById('stage-wrap');
const poster=document.getElementById('poster');
const konvaDiv=document.getElementById('konva');
const hit=document.getElementById('hit');
const zoomRow=document.getElementById('zoomRow');
const selLabel=document.getElementById('selLabel');
const nudgeBar=document.getElementById('nudgeBar');
const metrics=document.getElementById('metrics');

let stage=null, layerGuide=null, layerUI=null;
let imgW=0, imgH=0;
let A0=null, Gx=null, selected=null, pickStep=0, measureM=10;
let axis={x:1,y:0}, Lpx=1;
let ready=false;

wireVideoError(vid, (s)=>log(s));

function fitLayersVisible(show){
  poster.style.display  = show ? 'block' : 'none';
  hit.style.display     = show ? 'block' : 'none';
  konvaDiv.style.display= show ? 'block' : 'none';
}
function ensureStage(){
  if(!stage){
    stage = new Konva.Stage({ container:'konva', width: imgW, height: imgH });
    layerGuide = new Konva.Layer(); layerUI = new Konva.Layer();
    stage.add(layerGuide); stage.add(layerUI);
    log('Konva stage created');
  }else{
    stage.size({width:imgW, height:imgH});
  }
}
function drawGuideLines(){
  layerGuide.destroyChildren();
  if(!A0 && !Gx){ layerGuide.draw(); return; }
  const dir = (A0 && Gx) ? axis : {x:1,y:0};
  const big=4000;
  const mk = (pt,color)=> new Konva.Line({
    points:[pt.x()-dir.x*big, pt.y()-dir.y*big, pt.x()+dir.x*big, pt.y()+dir.y*big],
    stroke:color, strokeWidth:10, lineCap:'round',
    shadowColor:color, shadowBlur:20, shadowOpacity:.85, opacity:.95
  });
  if(A0) layerGuide.add( mk(A0,'#00e0ff') );
  if(Gx) layerGuide.add( mk(Gx,'#ff4da6') );
  layerGuide.draw();
}
function put(kind, x, y){
  let g=(kind==='A0')?A0:Gx; const isA0=(kind==='A0');
  if(!g){
    g=new Konva.Group({x,y,listening:false});
    const ring=new Konva.Circle({ x:0,y:0,radius:28,
      fill:isA0?'rgba(0,224,255,.95)':'rgba(255,77,166,.95)', stroke:'#fff', strokeWidth:4,
      shadowColor:'#000', shadowBlur:10, shadowOpacity:.35 });
    const crossH=new Konva.Line({ points:[-30,0,30,0], stroke:'#02142c', strokeWidth:3, opacity:.55 });
    const crossV=new Konva.Line({ points:[0,-30,0,30], stroke:'#02142c', strokeWidth:3, opacity:.55 });
    const label=new Konva.Text({ x:34,y:-32, text:isA0?'0m':'ゲート', fontSize:26, fill:'#fff', stroke:'#000', strokeWidth:6 });
    g.add(ring,crossH,crossV,label); layerUI.add(g);
    if(isA0) A0=g; else Gx=g;
  }else{ g.position({x,y}); }
  selected=g; selLabel.textContent='選択: '+(g===A0?'0m':'ゲート');
  layerUI.draw(); drawGuideLines(); nudgeBar.style.display='flex';
  log(`put ${kind} at (${x.toFixed(1)},${y.toFixed(1)})`);
}
function finalizeCalib(){
  const vx=Gx.x()-A0.x(), vy=Gx.y()-A0.y();
  Lpx=Math.hypot(vx,vy)||1; axis={x:vx/Lpx,y:vy/Lpx};
  pickStep=2; btnRun.disabled=false; status('キャリブ完了。解析を押してください'); log('calib done');
}

// video load
file.addEventListener('change', async ()=>{
  const f=file.files?.[0]; if(!f) return;
  try{
    status('動画を読み込み中...');
    const meta=await loadFileToVideo(f, vid, (s)=>log(s));
    imgW=meta.width; imgH=meta.height; ready=true; vid.__metaReady=true;
    if(vid.__url) file.__url=vid.__url;
    wrap.style.setProperty('--ar', `${imgW}/${imgH}`);
    poster.src = makePosterFromVideo(vid,.85);
    btnCal.disabled=false; btnRun.disabled=true; fitLayersVisible(false);
    status('キャリブ開始を押してください');
    log(`video ready ${imgW}x${imgH} dur=${meta.duration.toFixed(2)}`);
  }catch(e){ status('動画を読み込めません'); log(e?.message||e); }
});

// calib start
btnCal.addEventListener('click', ()=>{
  if(!vid.__metaReady && !ready){ alert('先に動画を選択してください'); return; }
  measureM=parseInt(modeSel?.value||'10',10);
  vid.pause?.(); vid.style.display='none';
  fitLayersVisible(true); ensureStage();
  layerUI.destroyChildren(); layerGuide.destroyChildren();
  A0=Gx=selected=null; pickStep=0; selLabel.textContent='選択: -'; nudgeBar.style.display='none';

  const sizeHit=()=>{
    const r=wrap.getBoundingClientRect();
    if(r.width<30||r.height<30){ requestAnimationFrame(sizeHit); return; }
    hit.width=Math.round(r.width); hit.height=Math.round(r.height);
    log(`hit sized ${hit.width}x${hit.height}`); status('0m地点をタップしてください');
  };
  requestAnimationFrame(()=>requestAnimationFrame(sizeHit));
});

// tap (透明ヒット面)
['pointerdown','touchstart','mousedown'].forEach(evt=>{
  hit.addEventListener(evt,(e)=>{
    if(e.cancelable) e.preventDefault();
    const t=e.touches?e.touches[0]:e;
    const r=wrap.getBoundingClientRect(); if(r.width<1||r.height<1) return;
    const x=(t.clientX-r.left)*(imgW/r.width), y=(t.clientY-r.top)*(imgH/r.height);
    if(pickStep===0){ put('A0',x,y); pickStep=1; status(`${measureM}m地点をタップ`); }
    else if(pickStep===1){ put('Gx',x,y); finalizeCalib(); }
    else{
      const dA=Math.hypot(x-A0.x(),y-A0.y()), dG=Math.hypot(x-Gx.x(),y-Gx.y());
      selected=(dA<=dG)?A0:Gx; selLabel.textContent='選択: '+(selected===A0?'0m':'ゲート');
    }
  },{passive:false});
});

// 3px nudge
nudgeBar.addEventListener('click',(e)=>{
  const b=e.target.closest('button'); if(!b||!selected) return;
  const dx=+b.dataset.dx, dy=+b.dataset.dy;
  const p=selected.position(); selected.position({x:p.x+dx,y:p.y+dy});
  layerUI.batchDraw(); drawGuideLines();
});

// 解析 (タイムのみ: まず確実に)
btnRun.addEventListener('click', async ()=>{
  if(!A0||!Gx) return alert('0mとゲートをタップしてください');
  btnRun.disabled=true; status('解析中...');
  const w=640, h=Math.round(640*imgH/imgW);
  const c=document.createElement('canvas'); c.width=w; c.height=h;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  const thick=Math.max(6, Math.round(12*(w/imgW)));
  const proj=(px,py,ax,ay)=>{
    const p1={x:px,y:py}, p2={x:px+ax*48,y:py+ay*48};
    const minx=Math.floor(Math.min(p1.x,p2.x)*(w/imgW))-thick, maxx=Math.ceil(Math.max(p1.x,p2.x)*(w/imgW))+thick;
    const miny=Math.floor(Math.min(p1.y,p2.y)*(h/imgH))-thick, maxy=Math.ceil(Math.max(p1.y,p2.y)*(h/imgH))+thick;
    return {x:Math.max(0,minx), y:Math.max(0,miny), w:Math.min(w,maxx)-Math.max(0,minx), h:Math.min(h,maxy)-Math.max(0,miny)};
  };
  const r0=proj(A0.x(),A0.y(),axis.x,axis.y);
  const rX=proj(Gx.x(),Gx.y(),axis.x,axis.y);
  let prev=null, base0=0, baseX=0, tStart=null, tGate=null, done=false;

  const sum=(img,r)=>{ let s=0, data=img.data, stride=img.width*4;
    for(let y=r.y;y<r.y+r.h;y++) for(let x=r.x;x<r.x+r.w;x++){ const i=y*stride+x*4; s+=data[i]+data[i+1]+data[i+2]; }
    return s;
  };
  const step=(t)=>{
    ctx.drawImage(vid,0,0,w,h);
    const cur=ctx.getImageData(0,0,w,h);
    if(prev){
      const d0=Math.abs(sum(cur,r0)-sum(prev,r0));
      const dX=Math.abs(sum(cur,rX)-sum(prev,rX));
      base0=base0? base0*.95 + d0*.05 : d0;
      baseX=baseX? baseX*.95 + dX*.05 : dX;
      if(tStart==null && d0>base0*1.8) tStart=t;
      if(tStart!=null && tGate==null && dX>baseX*1.8 && t>tStart+.05) tGate=t;
      if(tGate!=null) done=true;
    }
    prev=cur;
  };

  try{ await vid.play(); }catch(_){}
  await new Promise(res=>{
    const finish=()=>res();
    if('requestVideoFrameCallback' in HTMLVideoElement.prototype){
      const loop=(_n,meta)=>{ if(done||vid.ended) return finish(); step(meta.mediaTime); vid.requestVideoFrameCallback(loop); };
      vid.requestVideoFrameCallback(loop);
    }else{
      const loop=()=>{ if(done||vid.ended) return finish(); step(vid.currentTime||0); requestAnimationFrame(loop); };
      loop();
    }
  });
  vid.pause?.();

  if(tStart!=null && tGate!=null && tGate>tStart){
    const dt=tGate-tStart, v=measureM/dt;
    status(`記録: ${measureM}m = ${dt.toFixed(3)} s (${v.toFixed(2)} m/s)`);
    renderMetrics([
      ['距離', `${measureM} m`, 'ok'],
      ['タイム', `${dt.toFixed(3)} s`, 'ok'],
      ['平均速度', `${v.toFixed(2)} m/s`, 'ok'],
    ]);
  }else{
    status('検出失敗: ライン位置/映像を見直してください');
  }
  btnRun.disabled=false;
});

function renderMetrics(rows){
  metrics.innerHTML='';
  for(const [k,v,cls] of rows){
    const tr=document.createElement('tr');
    const td1=document.createElement('td'); td1.textContent=k;
    const td2=document.createElement('td'); td2.textContent=v; if(cls) td2.classList.add(cls);
    tr.append(td1,td2); metrics.append(tr);
  }
}
