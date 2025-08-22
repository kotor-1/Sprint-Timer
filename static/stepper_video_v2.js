/* eslint-env browser */
/* global Konva */
import { makeLogger, setStatus } from "/static/lib/ui_debug.js";
import { wireVideoError, loadFileToVideo, makePosterFromVideo } from "/static/lib/video_loader.js";
const log=makeLogger(); const status=setStatus();

const file=document.getElementById('file');
const btnAnalyze=document.getElementById('btn-analyze');
const vid=document.getElementById('vid');
wireVideoError(vid, (s)=>log(s));
const wrap=document.getElementById('stage-wrap');
const poster=document.getElementById('poster');

let imgW=0, imgH=0;

// ---- ファイル読み込み → poster作成 & 縦横比をCSSに反映
file.addEventListener('change', async ()=>{
  const f=file.files?.[0]; if(!f) return;
  try{
    status('動画を読み込み中…');
    const meta = await loadFileToVideo(f, vid, (s)=>log(s));
    imgW=meta.width; imgH=meta.height;
    wrap.style.setProperty('--ar', `${imgW}/${imgH}`);
    poster.src = makePosterFromVideo(vid, .85);
    btnAnalyze.disabled=false;
    status('解析を押してください');
  }catch(e){
    status('読み込み失敗'); log(e);
  }
});

// ---- 解析（差分法・変更なしなら既存のままでOK）
btnAnalyze.addEventListener('click', async ()=>{
  if(!vid.src) return alert('先に動画を選択してください');
  status('解析中…'); btnAnalyze.disabled=true;

  const w=640, h=Math.round(640*imgH/imgW);
  const c=document.createElement('canvas'); c.width=w; c.height=h;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  const thick=Math.max(6, Math.round(12*(w/imgW)));

  // 中央の足元エリアを監視
  const mid=w>>1, y0=(H*0.6)|0;
  const r0={x:0, y:y0, w:mid, h:h-y0};
  const rX={x:mid, y:y0, w:w-mid, h:h-y0};

  let prev=null, base0=0, baseX=0, count=0, lastSide=null, cooldown=0;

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
      
      if(cooldown<=0){
        if(d0>th0 && lastSide!=='L'){ count++; lastSide='L'; cooldown=3; status(`回数 ${count}`); }
        else if(dX>thX && lastSide!=='R'){ count++; lastSide='R'; cooldown=3; status(`回数 ${count}`); }
      } else cooldown--;
    }
    prev=cur;
  }

  try{ await vid.play(); }catch(_){}
  if('requestVideoFrameCallback' in HTMLVideoElement.prototype){
    const step=(_n,meta)=>{ if(vid.ended) return finish(); proc(meta.mediaTime); vid.requestVideoFrameCallback(step); };
    vid.requestVideoFrameCallback(step);
  }else{
    const loop=()=>{ if(vid.ended) return finish(); proc(vid.currentTime||0); requestAnimationFrame(loop); };
    loop();
  }

  function finish(){
    vid.pause?.();
    status(`合計 ${count} 回`);
    btnAnalyze.disabled=false;
  }
});

