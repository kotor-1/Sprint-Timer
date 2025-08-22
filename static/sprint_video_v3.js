/* eslint-env browser */
/* global Konva */
import { makeLogger, setStatus } from "/static/lib/ui_debug.js";
import { wireVideoError, loadFileToVideo, makePosterFromVideo } from "/static/lib/video_loader.js";
const log=makeLogger(); const status=setStatus();

const file=document.getElementById('file');
const modeSel=document.getElementById('mode');        // 復活したセレクト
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
const nudgeBar = document.getElementById('nudgeBar');

let stage=null, layerGuide=null, layerUI=null;
let imgW=0, imgH=0;
let A0=null, Gx=null, selected=null, pickStep=0, measureM=10;
let axis={x:1,y:0}, Lpx=1;
let ready = false; // 動画メタの取得完了フラグ

function fitLayersVisible(show){
  poster.style.display  = show ? 'block' : 'none';
  hit.style.display     = show ? 'block' : 'none';
  konvaDiv.style.display= show ? 'block' : 'none';
}

function ensureStage(){
  if(!stage){
    stage = new Konva.Stage({ container:'konva', width: imgW, height: imgH });
    layerGuide = new Konva.Layer();   // ← 追加（ライン・矩形など）
    layerUI    = new Konva.Layer();   // ← 既存（リング等）
    stage.add(layerGuide);
    stage.add(layerUI);
  }else{
    stage.size({width:imgW, height:imgH});
  }
}

function put(kind, x, y){
  // kind: 'A0' or 'Gx'
  let g = (kind==='A0') ? A0 : Gx;
  const isA0 = (kind==='A0');

  if(!g){
    g = new Konva.Group({ x, y, listening:false });

    const ring = new Konva.Circle({
      x:0, y:0, radius:26,           // ← 大きめ
      fill: isA0 ? 'rgba(0,224,255,.85)' : 'rgba(255,77,166,.85)',
      stroke:'#ffffff', strokeWidth:4,
      shadowColor:'#000', shadowBlur:10, shadowOpacity:0.35
    });
    const crossH = new Konva.Line({ points:[-28,0,28,0], stroke:'#00122a', strokeWidth:3, opacity:.55 });
    const crossV = new Konva.Line({ points:[0,-28,0,28], stroke:'#00122a', strokeWidth:3, opacity:.55 });
    const label  = new Konva.Text({
      x:30, y:-30, text: isA0 ? '0m' : 'ゲート', fontSize:24,
      fill:'#fff', stroke:'#000', strokeWidth:6
    });

    g.add(ring, crossH, crossV, label);
    layerUI.add(g);
    if(isA0) A0=g; else Gx=g;
  }else{
    g.position({x,y});
  }

  selected = g;
  selLabel.textContent = '選択: ' + (g===A0?'0m':'ゲート');
  layerUI.draw();
  nudgeBar.style.display='flex';

  drawGuideLines();   // ← 置くたびにガイド更新
}

// ネオンのガイドライン（0m・ゲートを全幅に表示）
function drawGuideLines(){
  layerGuide.destroyChildren();
  if(!A0 && !Gx){ layerGuide.draw(); return; }

  // ガイドは「A0/Gx から軸方向へ全幅」へ伸ばす
  // 軸が未確定（1点しかない）ときは横向きに仮表示
  const dir = (A0 && Gx) ? {x:axis.x, y:axis.y} : {x:1, y:0};

  function lineThrough(pt, color){
    // ステージ境界まで伸ばす
    const big=4000;
    const p1={x:pt.x()-dir.x*big, y:pt.y()-dir.y*big};
    const p2={x:pt.x()+dir.x*big, y:pt.y()+dir.y*big};
    return new Konva.Line({
      points:[p1.x,p1.y,p2.x,p2.y],
      stroke:color, strokeWidth:10, lineCap:'round',
      shadowColor:color, shadowBlur:20, shadowOpacity:.8, opacity:.9
    });
  }

  if(A0){ layerGuide.add( lineThrough(A0, '#00e0ff') ); }
  if(Gx){ layerGuide.add( lineThrough(Gx, '#ff4da6') ); }

  layerGuide.draw();
}

function finalizeCalib(){
  const vx=Gx.x()-A0.x(), vy=Gx.y()-A0.y();
  Lpx=Math.hypot(vx,vy)||1; axis={x:vx/Lpx,y:vy/Lpx};
  pickStep=2; btnRun.disabled=false; status('キャリブ完了。解析を押してください');
}

// ---- ファイル読み込み → poster作成 & 縦横比をCSSに反映
function once(el,ev,ms=8000){ return new Promise((res,rej)=>{ const t=setTimeout(()=>{cleanup();rej(new Error(ev+' timeout'))},ms); function fn(e){cleanup();res(e);} function cleanup(){ el.removeEventListener(ev,fn); clearTimeout(t);} el.addEventListener(ev,fn,{once:true}); }); }
function sleep(ms){ return new Promise(r=>setTimeout(r,ms)); }
async function safeSeek(t){ return new Promise((res)=>{ const fn=()=>{vid.removeEventListener('seeked',fn); res();}; vid.addEventListener('seeked',fn,{once:true}); try{ vid.currentTime=t; }catch(_){ res(); } }); }

file.addEventListener('change', async ()=>{
  const f = file.files?.[0]; if (!f) return;
  try{
    status('動画を読み込み中…');
    const meta = await loadFileToVideo(f, vid, (s)=>log(s));
    imgW = meta.width; imgH = meta.height;

    // ★ 互換のため両方セット
    vid.__metaReady = true;
    ready = true;
    if (vid.__url) file.__url = vid.__url;

    wrap.style.setProperty('--ar', `${imgW}/${imgH}`);
    poster.src = makePosterFromVideo(vid, .85);

    btnCal.disabled = false; btnRun.disabled = true;
    zoomRow.style.display = 'none'; fitLayersVisible(false);
    status('キャリブ開始を押してください');
    log(`[ui] video ready w=${imgW} h=${imgH} dur=${meta.duration}`);
  }catch(e){
    status('動画を読み込めません'); log(`[loader] fail ${e.message}`);
  }
});

// ---- キャリブ開始：表示順の修正（見せる→サイズ確定→ログ）
btnCal.addEventListener('click', ()=>{
  // ★ ここを修正：file.__urlではなくvid.__metaReady/readyを見る
  if (!vid.__metaReady && !ready) {
    alert('先に動画を選択してください');
    status('動画のメタデータが未取得です');
    return;
  }
  // 5m/10m 読み直し
  measureM = parseInt(modeSel?.value || '10', 10);
  log(`[ui] calib start, mode=${measureM}, url=${vid.__url?'yes':'no'}, poster=${poster?.src?'yes':'no'}`);

  // ★ 念のためポスターが空なら作る
  if (!poster.src) {
    try { poster.src = makePosterFromVideo(vid, .85); } catch(_){}
  }

  // videoは前面干渉しないように非表示（srcは消さない）
  try{ vid.pause(); }catch(_){}
  vid.style.display='none';

  // 見せる → 2フレーム後にサイズ確定
  zoomRow.style.display='flex'; fitLayersVisible(true);
  ensureStage(); layerUI.destroyChildren(); layerGuide.destroyChildren(); A0=Gx=selected=null; pickStep=0; selLabel.textContent='選択: ―';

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
['pointerdown','touchstart','mousedown'].forEach(evt=>{
  hit.addEventListener(evt,(e)=>{
    if(e.cancelable) e.preventDefault();
    const t = e.touches ? e.touches[0] : e;
    const r = wrap.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return;
    const x = (t.clientX - r.left) * (imgW / r.width);
    const y = (t.clientY - r.top)  * (imgH / r.height);
    handleTap(x, y);
  }, {passive:false});
});

// ▼ タップ処理を分離
function handleTap(x, y) {
  if(pickStep===0){ put('A0',x,y); pickStep=1; status(`${measureM}m地点をタップ`); }
  else if(pickStep===1){ put('Gx',x,y); finalizeCalib(); }
  else{
    const dA=Math.hypot(x-A0.x(),y-A0.y()), dG=Math.hypot(x-Gx.x(),y-Gx.y());
    selected=(dA<=dG)?A0:Gx; selLabel.textContent='選択: '+(selected===A0?'0m':'ゲート');
  }
}

// ---- 解析（差分法・変更なしなら既存のままでOK）
btnRun.addEventListener('click', async ()=>{
  if(!A0||!Gx) return alert('0mとゲートをタップしてください');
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
    status(`記録: ${measureM}m = ${dt.toFixed(3)} s（${(measureM/dt).toFixed(2)} m/s）`);
    btnRun.disabled=false;
  }
});

// ▼ 3px 微調整（下の横バー）
nudgeBar.addEventListener('click',(e)=>{
  const b=e.target.closest('button'); if(!b || !selected) return;
  const dx=+b.dataset.dx, dy=+b.dataset.dy;
  const p=selected.position();
  selected.position({ x: p.x + dx, y: p.y + dy });
  layerUI.batchDraw();
  drawGuideLines();   // ← 追加
});

zoom.addEventListener('input', ()=>{ zoomLabel.textContent = zoom.value+'%'; });
