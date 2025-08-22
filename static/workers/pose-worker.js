// Worker: 受け取った ImageBitmap を tfjs/pose-detection で処理し、
// 片足接地の近似・ステップ周波数を返す（低信頼なら後段で棄却）
let detector=null, lastT=0, lastAL=null, lastAR=null, emaHz=0;

self.onmessage = async (ev)=>{
  const m=ev.data;
  if(m?.type==='frame'){ if(!detector){ await init(); postMessage({type:'ready'}); } await onFrame(m.t, m.bitmap); return; }
  if(m?.type==='end'){ postMessage({type:'end'}); return; }
};

async function init(){
  importScripts(
    'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs-core@4.20.0/dist/tf.min.js',
    'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs-backend-webgl@4.20.0/dist/tf-backend-webgl.min.js',
    'https://cdn.jsdelivr.net/npm/@tensorflow-models/pose-detection@2.0.2/dist/pose-detection.min.js'
  );
  // @ts-ignore
  await tf.setBackend('webgl'); // iOS SafariでもOK
  // @ts-ignore
  const pd = poseDetection;
  detector = await pd.createDetector(pd.SupportedModels.BlazePose, {
    runtime:'tfjs', modelType:'lite', enableSmoothing:true
  });
}

async function onFrame(t, bmp){
  // 推論
  // @ts-ignore
  const poses = await detector.estimatePoses(bmp, {flipHorizontal:false});
  bmp.close?.();

  let ankleL=null, ankleR=null, scoreL=0, scoreR=0;
  if(poses && poses[0] && poses[0].keypoints){
    const k=poses[0].keypoints;
    const L=k.find(p=>p.name==='left_ankle')||k.find(p=>p.part==='left_ankle');
    const R=k.find(p=>p.name==='right_ankle')||k.find(p=>p.part==='right_ankle');
    if(L){ ankleL=L.y; scoreL=L.score??L.confidence??0 }
    if(R){ ankleR=R.y; scoreR=R.score??R.confidence??0 }
  }

  // 接地近似：足首の上下動が最小＆速度ゼロ近傍
  let contactS=0, stepHz=0;
  if(lastT>0 && (scoreL>0.4 || scoreR>0.4) && (ankleL!=null || ankleR!=null)){
    const dt = Math.max(1e-3, t-lastT);
    const vyL = (ankleL!=null && lastAL!=null) ? (ankleL-lastAL)/dt : null;
    const vyR = (ankleR!=null && lastAR!=null) ? (ankleR-lastAR)/dt : null;

    // 単純な零交差検出でピッチ近似（左右の高い方を採用）
    const vy = (Math.abs(vyL||0) > Math.abs(vyR||0)) ? vyL : vyR;
    if(vy!=null){
      // 周期短すぎ/長すぎを排除
      const hz = Math.min(6, Math.max(0, Math.abs(vy)/200)); // ラフスケール
      emaHz = emaHz ? emaHz*0.8 + hz*0.2 : hz;
      stepHz = emaHz;
    }

    // 接地時間近似：|vy| < 閾値の滞在
    const still = (Math.abs(vyL||999) < 12) || (Math.abs(vyR||999) < 12);
    if(still){ contactS = Math.min(.4, contactS + dt); } else { contactS = Math.max(0, contactS - dt*0.5); }
  }

  lastT=t; lastAL=ankleL; lastAR=ankleR;

  postMessage({type:'feat', feat:{ t, ankleL, ankleR, scoreL, scoreR, contactS, stepHz }});
}
