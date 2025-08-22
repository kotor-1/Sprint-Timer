/* eslint-env browser */
/* global Konva */
import { makeLogger, setStatus } from "/static/lib/ui_debug.js";
import { wireVideoError, loadFileToVideo, makePosterFromVideo } from "/static/lib/video_loader.js";
const log=makeLogger(); const status=setStatus();

const file=document.getElementById('file');
const btnCal=document.getElementById('btn-calib');
const btnRun=document.getElementById('btn-run');
const vid=document.getElementById('vid');
wireVideoError(vid, (s)=>log(s));
const wrap=document.getElementById('stage-wrap');
const poster=document.getElementById('poster');
const konvaDiv=document.getElementById('konva');
const hit=document.getElementById('hit');
const zoomRow=document.getElementById('zoomRow');
const zoom=document.getElementById('zoom');
const zoomLabel=document.getElementById('zoomLabel');
const selLabel=document.getElementById('selLabel');
const pad=document.getElementById('nudge');

let stage=null, layerUI=null;
let imgW=0, imgH=0;
let A0=null, Gx=null, selected=null, pickStep=0;
let axis={x:1,y:0}, Lpx=1;

function fitLayersVisible(show){
  poster.style.display  = show ? 'block' : 'none';
  hit.style.display     = show ? 'block' : 'none';
  konvaDiv.style.display= show ? 'block' : 'none';
}

function ensureStage(){
  if(!stage){
    stage=new Konva.Stage({container:'konva', width:imgW, height:imgH});
    layerUI=new Konva.Layer(); stage.add(layerUI);
  }else{
    stage.size({width:imgW, height:imgH});
  }
}

function put(kind,x,y){
  const color=(kind==='A0')?'#00e0ff':'#ff4da6';
  let node=(kind==='A0')?A0:Gx;
  if(!node){
    node=new Konva.Circle({x,y,radius:12,fill:color,stroke:'#fff',strokeWidth:2});
    layerUI.add(node);
    if(kind==='A0') A0=node; else Gx=node;
  }else node.position({x,y});
  selected=node; selLabel.textContent='選択: '+(node===A0?'0m':'ゲート'); layerUI.draw(); pad.style.display='block';
}

function finalizeCalib(){
  const vx=Gx.x()-A0.x(), vy=Gx.y()-A0.y();
  Lpx=Math.hypot(vx,vy)||1; axis={x:vx/Lpx,y:vy/Lpx};
  pickStep=2; btnRun.disabled=false; status('キャリブ完了。解析を押してください');
}

// ---- ファイル読み込み → poster作成 & 縦横比をCSSに反映
file.addEventListener('change', async ()=>{
  const f=file.files?.[0]; if(!f) return;
  try{
    status('動画を読み込み中…');
    const meta = await loadFileToVideo(f, vid, (s)=>log(s));
    imgW=meta.width; imgH=meta.height;
    wrap.style.setProperty('--ar', `${imgW}/${imgH}`);
    poster.src = makePosterFromVideo(vid, .85);
    btnCal.disabled=false;
    status('キャリブ開始を押してください');
  }catch(e){
    status('読み込み失敗'); log(e);
  }
});

// ---- キャリブ開始：表示順の修正（見せる→サイズ確定→ログ）
btnCal.addEventListener('click', ()=>{
  if(!file.__url){ alert('先に動画を選択してください'); return; }

  // 念のため poster が未生成なら再生成
  if(!poster.src){
    poster.src = makePosterFromVideo(vid, .85);
  }

  // video退避（前面干渉を防ぐ）
  try{ vid.pause(); }catch(_){}
  vid.removeAttribute('src'); vid.load(); vid.style.display='none';

  // 見せる → 2フレーム後にサイズ確定
  zoomRow.style.display='flex'; fitLayersVisible(true);
  ensureStage(); layerUI.destroyChildren(); A0=Gx=selected=null; pickStep=0; selLabel.textContent='選択: ―';

  const sizeHit=()=>{
    const r=wrap.getBoundingClientRect();
    if(r.width<30||r.height<30){ requestAnimationFrame(sizeHit); return; }
    hit.width=Math.round(r.width); hit.height=Math.round(r.height);
    log(`calib UI ready: wrap=${r.width.toFixed(0)}x${r.height.toFixed(0)}, hit=${hit.width}x${hit.height}`);
    status('0m地点をタップしてください');
  };
  requestAnimationFrame(()=>requestAnimationFrame(sizeHit));
});

// ---- タップ受付（透明キャンバス）
['pointerdown','touchstart','mousedown','click'].forEach(evt=>{
  hit.addEventListener(evt,(e)=>{
    if(e.cancelable) e.preventDefault();
    const t=e.touches?e.touches[0]:e;
    const r=wrap.getBoundingClientRect(); if(r.width<1||r.height<1) return;
    const cx=t.clientX-r.left, cy=t.clientY-r.top;
    const x=cx*(imgW/r.width), y=cy*(imgH/r.height);

    // タップ可視化（確認用）
    const hctx=hit.getContext('2d'); hctx.clearRect(0,0,hit.width,hit.height);
    hctx.beginPath(); hctx.arc(cx,cy,10,0,Math.PI*2); hctx.fillStyle='rgba(255,80,160,.35)'; hctx.fill();
    setTimeout(()=>hctx.clearRect(0,0,hit.width,hit.height),250);

    if(pickStep===0){ put('A0',x,y); pickStep=1; status('スケール地点をタップ'); }
    else if(pickStep===1){ put('Gx',x,y); finalizeCalib(); }
    else{
      const dA=Math.hypot(x-A0.x(),y-A0.y()), dG=Math.hypot(x-Gx.x(),y-Gx.y());
      selected=(dA<=dG)?A0:Gx; selLabel.textContent='選択: '+(node===A0?'0m':'スケール');
    }
  },{passive:false});
});

// ---- 解析（差分法・変更なしなら既存のままでOK）
btnRun.addEventListener('click', async ()=>{
  if(!A0||!Gx) return alert('0mとスケールをタップしてください');
  status('解析中…'); btnRun.disabled=true;

  const w=640, h=Math.round(640*imgH/imgW);
  const c=document.createElement('canvas'); c.width=w; c.height=h;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  const thick=Math.max(6, Math.round(12*(w/imgW)));

  function rectAround(px,py,ax,ay){ // px,py を通る方向ベクトル (ax,ay) の短い帯
    const p0={x:px, y:py}, p1={x:px+ax*48, y:py+ay*48};
    const minx=Math.floor(Math.min(p0.x,p1.x)*(w/imgW))-thick, maxx=Math.ceil(Math.max(p0.x,p1.x)*(w/imgW))+thick;
    const miny=Math.floor(Math.min(p0.y,p1.y)*(h/imgH))-thick, maxy=Math.ceil(Math.max(p0.y,p1.y)*(h/imgH))+thick;
    return {x:Math.max(0,minx), y:Math.max(0,miny), w:Math.min(w,maxx)-Math.max(0,minx), h:Math.min(h,maxy)-Math.max(0,miny)};
  }
  const r0=rectAround(A0.x(),A0.y(), axis.x,axis.y);
  const rX=rectAround(Gx.x(),Gx.y(), axis.x,axis.y);

  let prev=null, base0=0, baseX=0, tStart=null, tGate=null, done=false;

  function sumRect(img,r){ let s=0; const data=img.data,stride=img.width*4;
    for(let y=r.y;y<r.y+r.h;y++){ for(let x=r.x;x<r.x+r.w;x++){ const i=y*stride+x*4; s+=data[i]+data[i+1]+data[i+2]; } }
    return s;
  }
  function proc(t){
    ctx.drawImage(vid,0,0,w,h);
    const cur=ctx.getImageData(0,0,w,h);
    if(prev){
      const d0=Math.abs(sumRect(cur,r0)-sumRect(prev,r0));
      const dX=Math.abs(sumRect(cur,rX)-sumRect(prev,rX));
      base0=base0? base0*.95 + d0*.05 : d0;
      baseX=baseX? baseX*.95 + dX*.05 : dX;
      const th0=base0*1.8, thX=baseX*1.8;
      if(tStart==null && d0>th0) tStart=t;
      if(tStart!=null && tGate==null && dX>thX && t>tStart+.05) tGate=t; // 50msデバウンス
      if(tGate!=null) done=true;
    }
    prev=cur;
  }

  try{ await vid.play(); }catch(_){}
  if('requestVideoFrameCallback' in HTMLVideoElement.prototype){
    const step=(_n,meta)=>{ if(done||vid.ended) return finish(); proc(meta.mediaTime); vid.requestVideoFrameCallback(step); };
    vid.requestVideoFrameCallback(step);
  }else{
    const loop=()=>{ if(done||vid.ended) return finish(); proc(vid.currentTime||0); requestAnimationFrame(loop); };
    loop();
  }

  function finish(){
    vid.pause?.();
    if(tStart==null || tGate==null || tGate<=tStart){
      status('検出失敗：映像の動き/キャリブを見直してください'); btnRun.disabled=false; return;
    }
    const dt=tGate - tStart;
    status(`記録: 立ち幅跳び = ${dt.toFixed(3)} s`);
    btnRun.disabled=false;
  }
});

// 3px微調整とズーム制御
pad.addEventListener('pointerdown',(e)=>{
  const b=e.target.closest('button'); if(!b||!selected) return;
  const dx=+b.dataset.dx, dy=+b.dataset.dy;
  const p=selected.position(); selected.position({x:p.x+dx, y:p.y+dy}); layerUI.batchDraw();
});

zoom.addEventListener('input', ()=>{ zoomLabel.textContent = zoom.value+'%'; });

