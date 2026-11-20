/* Loading screen scene (three.js r160, vendor/three.min.js). Fetched by PELoad in index.html only while sprites are
   still loading, never at startup, and torn down completely (geometries, textures, renderer, WebGL context) when the
   match begins.

   What it shows: you stand behind a war drum at dusk, beating it. Past the drum a banner flies between two cressets,
   and the army waits on the skyline with its pikes up.
   - The sticks are driven by the same beat clock as the synthesized drums (api.p0/step/pat): each one falls under a
     constant angular acceleration so that it lands exactly on its beat, rebounds off the skin with a restitution of
     0.5, and is drawn back up by a damped spring (it overshoots a little, as a wrist does).
   - The skin rings: a damped fundamental plus a short local dent where it was struck.
   - The banner is a verlet cloth (structural and shear links, pinned along the hoist) in a gusting wind that pushes
     on each node along the cloth's own normal.
   - Embers rise on buoyancy that dies with their heat, with drag, gravity and the same wind.
   No image files: file:// taints WebGL textures in the app's web view, so every texture is drawn on a canvas here. */
(function(){
'use strict';
function start(host,api){
 const T=window.THREE;
 const cv=document.createElement('canvas');host.insertBefore(cv,host.firstChild);
 let R;
 try{R=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:false,stencil:false})}catch(e){cv.remove();throw e}
 window.PE_L3D=1;                                  /* the error reporter names the scene when it was up (a file:// script's errors arrive without a message) */
 R.setPixelRatio(Math.min(2,window.devicePixelRatio||1));
 R.toneMapping=T.ACESFilmicToneMapping;R.toneMappingExposure=1.15;
 const scene=new T.Scene();scene.background=new T.Color(0x06080a);scene.fog=new T.FogExp2(0x07090a,0.085);
 const cam=new T.PerspectiveCamera(40,2,0.05,120);
 const CAM=new T.Vector3(0,1.8,1.62),LOOK=new T.Vector3(0.1,1.5,-3);
 const trash=[];                                   /* textures, to dispose */
 const canvasTex=(w,h,draw)=>{const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h);
  const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;trash.push(t);return t};
 const rnd=(a,b)=>a+Math.random()*(b-a);

 /* ---- sky: the last light on the horizon ---- */
 {const tex=canvasTex(4,256,(g,w,h)=>{const gr=g.createLinearGradient(0,h,0,0);
   gr.addColorStop(0,'#3b2a18');gr.addColorStop(0.07,'#4a3420');gr.addColorStop(0.16,'#27282a');gr.addColorStop(0.4,'#0f151b');gr.addColorStop(1,'#04060a');
   g.fillStyle=gr;g.fillRect(0,0,w,h)});
  const m=new T.Mesh(new T.PlaneGeometry(240,60),new T.MeshBasicMaterial({map:tex,fog:false,toneMapped:false,depthWrite:false}));
  m.position.set(0,26,-60);scene.add(m)}
 /* ---- ground ---- */
 {const tex=canvasTex(128,128,(g,w,h)=>{g.fillStyle='#6b5d44';g.fillRect(0,0,w,h);
   for(let i=0;i<1400;i++){const v=Math.random();g.fillStyle=v<0.5?'rgba(30,24,14,.35)':'rgba(150,132,96,.22)';g.fillRect(Math.random()*w,Math.random()*h,1+Math.random()*2,1+Math.random()*2)}});
  tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.repeat.set(30,30);
  const m=new T.Mesh(new T.PlaneGeometry(120,120),new T.MeshLambertMaterial({map:tex,color:0x8a7a5c}));
  m.rotation.x=-Math.PI/2;scene.add(m)}
 /* ---- the army on the skyline: men and pikes, black against the dusk ---- */
 {const N=96,black=new T.MeshBasicMaterial({color:0x040504,fog:false});
  const pike=new T.CylinderGeometry(0.012,0.02,1,5);pike.translate(0,0.5,0);
  const body=new T.CylinderGeometry(0.18,0.11,1.5,7);body.translate(0,0.75,0);          /* shoulders down to the feet */
  const head=new T.SphereGeometry(0.115,8,6);head.translate(0,1.66,0);
  const brim=new T.CylinderGeometry(0.2,0.2,0.035,10);brim.translate(0,1.71,0);          /* a kettle hat */
  const mk=g=>new T.InstancedMesh(g,black,N),P=mk(pike),B=mk(body),H=mk(head),K=mk(brim),o=new T.Object3D();
  for(let i=0;i<N;i++){const row=i%2,x=-21+42*(i+rnd(-0.4,0.4))/N,z=row?rnd(-19.5,-18):rnd(-17,-15.5),s=rnd(0.93,1.07);
   o.position.set(x,0,z);o.rotation.set(0,rnd(0,3),0);o.scale.set(s,s,s);o.updateMatrix();B.setMatrixAt(i,o.matrix);H.setMatrixAt(i,o.matrix);K.setMatrixAt(i,o.matrix);
   o.position.set(x+0.24,0,z);o.rotation.set(rnd(-0.03,0.03),0,rnd(-0.06,0.04));o.scale.set(1,rnd(3.7,4.6),1);o.updateMatrix();P.setMatrixAt(i,o.matrix)}
  scene.add(P,B,H,K)}

 /* ---- fire: two cressets on poles, and one behind the drummer that lights the skin ---- */
 const glow=canvasTex(64,64,(g,w,h)=>{const gr=g.createRadialGradient(32,32,0,32,32,32);
  gr.addColorStop(0,'rgba(255,255,255,1)');gr.addColorStop(0.25,'rgba(255,226,170,.85)');gr.addColorStop(0.6,'rgba(255,150,60,.28)');gr.addColorStop(1,'rgba(255,120,40,0)');
  g.fillStyle=gr;g.fillRect(0,0,w,h)});
 const iron=new T.MeshLambertMaterial({color:0x1a1613}),wood=new T.MeshLambertMaterial({color:0x4a3520});
 const fires=[];
 function cresset(x,z,ht){
  const pole=new T.Mesh(new T.CylinderGeometry(0.035,0.05,ht,7),wood);pole.position.set(x,ht/2,z);
  const cup=new T.Mesh(new T.CylinderGeometry(0.17,0.1,0.22,9,1,true),iron);cup.material.side=T.DoubleSide;cup.position.set(x,ht+0.08,z);
  scene.add(pole,cup);
  const f={p:new T.Vector3(x,ht+0.2,z),sp:[],light:new T.PointLight(0xffa862,0,24,2),base:46,ph:rnd(0,9)};
  for(let k=0;k<5;k++){const s=new T.Sprite(new T.SpriteMaterial({map:glow,color:k<2?0xffd9a0:0xff8a3a,blending:T.AdditiveBlending,depthWrite:false,fog:false,transparent:true}));
   scene.add(s);f.sp.push(s)}
  f.light.position.copy(f.p).add(new T.Vector3(0,0.15,0));scene.add(f.light);fires.push(f);return f}
 cresset(-2.75,-3.5,2.0);cresset(3.75,-3.9,2.0);
 const back=new T.PointLight(0xffa25c,0,9,2);back.position.set(-0.9,2.7,1.5);scene.add(back);
 scene.add(new T.HemisphereLight(0x46586e,0x120d08,0.9));
 {const moon=new T.DirectionalLight(0x9db4dc,0.85);moon.position.set(-3,6,5);scene.add(moon)}   /* cool fill, so the banner keeps its colours beside the fire */

 /* ---- embers ---- */
 const EN=110,ePos=new Float32Array(EN*3),eCol=new Float32Array(EN*3),eV=new Float32Array(EN*3),eLife=new Float32Array(EN),eMax=new Float32Array(EN);
 const eGeo=new T.BufferGeometry();eGeo.setAttribute('position',new T.BufferAttribute(ePos,3));eGeo.setAttribute('color',new T.BufferAttribute(eCol,3));
 const embers=new T.Points(eGeo,new T.PointsMaterial({size:0.07,map:glow,vertexColors:true,blending:T.AdditiveBlending,depthWrite:false,transparent:true,fog:false,sizeAttenuation:true}));
 embers.frustumCulled=false;scene.add(embers);
 function eSpawn(i,warm){const f=fires[i%fires.length];
  ePos[i*3]=f.p.x+rnd(-0.08,0.08);ePos[i*3+1]=f.p.y+rnd(0,0.15);ePos[i*3+2]=f.p.z+rnd(-0.08,0.08);
  eV[i*3]=rnd(-0.35,0.35);eV[i*3+1]=rnd(0.9,2.2);eV[i*3+2]=rnd(-0.35,0.35);
  eMax[i]=rnd(1.4,3.6);eLife[i]=warm?rnd(0,eMax[i]):0}
 for(let i=0;i<EN;i++)eSpawn(i,true);

 /* ---- wind ---- */
 const wind=(t,x,y,o)=>{o.x=-(4.6+2.3*Math.sin(0.61*t)+1.3*Math.sin(1.73*t+y*1.3));o.y=0.5*Math.sin(2.3*t+x*0.9);o.z=1.7*Math.sin(1.07*t+x*1.6+y*0.8)+0.6*Math.sin(3.1*t+x*2.7);return o};

 /* ---- banner: the player's arms on a verlet cloth ---- */
 const fleur=(g,x,y,s)=>{g.save();g.translate(x,y);g.scale(s,s);g.beginPath();
  g.moveTo(0,-1);g.bezierCurveTo(0.34,-0.55,0.3,-0.05,0.07,0.2);g.lineTo(-0.07,0.2);g.bezierCurveTo(-0.3,-0.05,-0.34,-0.55,0,-1);
  for(const k of[-1,1]){g.moveTo(k*0.1,0.2);g.bezierCurveTo(k*0.2,-0.3,k*0.75,-0.62,k*0.82,-0.12);g.bezierCurveTo(k*0.84,0.12,k*0.62,0.2,k*0.5,0.06);g.bezierCurveTo(k*0.52,-0.2,k*0.3,-0.12,k*0.22,0.2)}
  g.rect(-0.36,0.2,0.72,0.14);
  g.moveTo(-0.07,0.34);g.lineTo(0.07,0.34);g.lineTo(0.2,0.74);g.lineTo(0,0.62);g.lineTo(-0.2,0.74);g.closePath();
  g.fill();g.restore()};
 const armsTex=canvasTex(384,256,(g,w,h)=>{const a=api.arms;
  if(a==='eng'){g.fillStyle='#e9e2cf';g.fillRect(0,0,w,h);g.fillStyle='#b2222b';g.fillRect(0,h*0.5-h*0.1,w,h*0.2);g.fillRect(w*0.5-h*0.1,0,h*0.2,h)}
  else if(a==='fra'){g.fillStyle='#1d3f93';g.fillRect(0,0,w,h);g.fillStyle='#e2b53c';
   for(let r=0;r<4;r++)for(let c=0;c<6;c++)fleur(g,(c+(r%2?0.5:0))*w/5.5+8,r*h/3.4+34,25)}
  else{g.fillStyle='#1f55a6';g.fillRect(0,0,w,h);g.strokeStyle='#ece7da';g.lineWidth=h*0.17;g.beginPath();g.moveTo(0,0);g.lineTo(w,h);g.moveTo(w,0);g.lineTo(0,h);g.stroke()}
  /* weave and wear */
  g.globalAlpha=0.07;g.fillStyle='#000';for(let y=0;y<h;y+=3)g.fillRect(0,y,w,1);for(let x=0;x<w;x+=3)g.fillRect(x,0,1,h);g.globalAlpha=1;
  const e=g.createLinearGradient(0,0,w,0);e.addColorStop(0,'rgba(0,0,0,.25)');e.addColorStop(0.08,'rgba(0,0,0,0)');e.addColorStop(0.9,'rgba(0,0,0,0)');e.addColorStop(1,'rgba(0,0,0,.3)');g.fillStyle=e;g.fillRect(0,0,w,h)});
 const NX=16,NY=10,BW=2.05,BH=1.3,POLE=new T.Vector3(2.05,0,-4.3),TOP=3.0;
 const cGeo=new T.PlaneGeometry(BW,BH,NX,NY),cPos=cGeo.attributes.position,NN=(NX+1)*(NY+1);
 const cp=new Float32Array(NN*3),cq=new Float32Array(NN*3),dx=BW/NX,dy=BH/NY;
 for(let j=0;j<=NY;j++)for(let i=0;i<=NX;i++){const n=(j*(NX+1)+i)*3;
  cp[n]=cq[n]=POLE.x-0.03-i*dx*0.92;cp[n+1]=cq[n+1]=TOP-j*dy-i*0.03;cp[n+2]=cq[n+2]=POLE.z+Math.sin(i*0.7)*0.05}
 cPos.array.set(cp);cGeo.computeVertexNormals();
 const cloth=new T.Mesh(cGeo,new T.MeshLambertMaterial({map:armsTex,side:T.DoubleSide}));cloth.frustumCulled=false;scene.add(cloth);
 {const p=new T.Mesh(new T.CylinderGeometry(0.035,0.05,TOP+0.25,7),wood);p.position.set(POLE.x,(TOP+0.25)/2,POLE.z);
  const k=new T.Mesh(new T.SphereGeometry(0.07,10,8),new T.MeshLambertMaterial({color:0xb8923c}));k.position.set(POLE.x,TOP+0.3,POLE.z);scene.add(p,k)}
 const links=[];
 for(let j=0;j<=NY;j++)for(let i=0;i<=NX;i++){const a=j*(NX+1)+i;
  if(i<NX)links.push(a,a+1,dx);if(j<NY)links.push(a,a+NX+1,dy);
  if(i<NX&&j<NY){const d=Math.hypot(dx,dy);links.push(a,a+NX+2,d,a+1,a+NX+1,d)}}
 const wv=new T.Vector3();
 function clothStep(h,t){
  const nrm=cGeo.attributes.normal.array;
  for(let j=0;j<=NY;j++)for(let i=1;i<=NX;i++){const n=(j*(NX+1)+i)*3;
   const vx=(cp[n]-cq[n])/h,vy=(cp[n+1]-cq[n+1])/h,vz=(cp[n+2]-cq[n+2])/h;
   wind(t,cp[n],cp[n+1],wv);
   const nx=nrm[n],ny=nrm[n+1],nz=nrm[n+2],press=((wv.x-vx)*nx+(wv.y-vy)*ny+(wv.z-vz)*nz)*2.6;   /* the air pushes along the cloth's normal */
   const ax=press*nx+(wv.x-vx)*0.25,ay=press*ny-9.81*0.55,az=press*nz;
   const px=cp[n],py=cp[n+1],pz=cp[n+2];
   cp[n]+=(px-cq[n])*0.992+ax*h*h;cp[n+1]+=(py-cq[n+1])*0.992+ay*h*h;cp[n+2]+=(pz-cq[n+2])*0.992+az*h*h;
   cq[n]=px;cq[n+1]=py;cq[n+2]=pz}
  for(let it=0;it<5;it++)for(let k=0;k<links.length;k+=3){const a=links[k]*3,b=links[k+1]*3,L=links[k+2];
   const ex=cp[b]-cp[a],ey=cp[b+1]-cp[a+1],ez=cp[b+2]-cp[a+2],d=Math.hypot(ex,ey,ez)||1e-6,s=(d-L)/d;
   const pa=links[k]%(NX+1)===0,pb=links[k+1]%(NX+1)===0,wa=pa?0:pb?1:0.5,wb=pb?0:pa?1:0.5;
   cp[a]+=ex*s*wa;cp[a+1]+=ey*s*wa;cp[a+2]+=ez*s*wa;cp[b]-=ex*s*wb;cp[b+1]-=ey*s*wb;cp[b+2]-=ez*s*wb}}

 /* ---- the drum ---- */
 const drum=new T.Group();drum.position.set(0,1.2,-0.3);drum.rotation.x=0.3;scene.add(drum);
 const DR_R=0.62;
 {const tex=canvasTex(512,128,(g,w,h)=>{g.fillStyle='#5a3d22';g.fillRect(0,0,w,h);
   for(let x=0;x<w;x+=32){g.fillStyle='rgba(0,0,0,.35)';g.fillRect(x,0,2,h);g.fillStyle='rgba(255,220,160,.05)';g.fillRect(x+3,0,10,h)}
   g.strokeStyle='#c9b48a';g.lineWidth=3;g.beginPath();for(let x=0;x<=w;x+=64){g.moveTo(x,6);g.lineTo(x+32,h-10);g.lineTo(x+64,6)}g.stroke();
   g.fillStyle='#2a1c10';g.fillRect(0,h-12,w,12);g.fillRect(0,0,w,7)});
  tex.wrapS=T.RepeatWrapping;
  const body=new T.Mesh(new T.CylinderGeometry(DR_R,DR_R*0.9,0.78,44,1,true),new T.MeshLambertMaterial({map:tex}));body.position.y=-0.39;
  const hoop=new T.Mesh(new T.TorusGeometry(DR_R+0.005,0.03,8,56),new T.MeshLambertMaterial({color:0x2e1d10}));hoop.rotation.x=Math.PI/2;
  drum.add(body,hoop)}
 /* the skin: a polar grid, so it can ring */
 const RINGS=12,SEG=44,HR=DR_R-0.012,hN=1+RINGS*SEG,hp=new Float32Array(hN*3),hu=new Float32Array(hN*2),hi=[];
 hu[0]=0.5;hu[1]=0.5;
 for(let r=1;r<=RINGS;r++)for(let s=0;s<SEG;s++){const n=1+(r-1)*SEG+s,a=s/SEG*Math.PI*2,rr=HR*r/RINGS;
  hp[n*3]=Math.cos(a)*rr;hp[n*3+2]=Math.sin(a)*rr;hu[n*2]=0.5+Math.cos(a)*0.5*r/RINGS;hu[n*2+1]=0.5+Math.sin(a)*0.5*r/RINGS}
 for(let s=0;s<SEG;s++){hi.push(0,1+(s+1)%SEG,1+s);
  for(let r=1;r<RINGS;r++){const a=1+(r-1)*SEG+s,b=1+(r-1)*SEG+(s+1)%SEG,c=a+SEG,d=b+SEG;hi.push(a,b,c,b,d,c)}}
 const hGeo=new T.BufferGeometry();hGeo.setAttribute('position',new T.BufferAttribute(hp,3));hGeo.setAttribute('uv',new T.BufferAttribute(hu,2));hGeo.setIndex(hi);hGeo.computeVertexNormals();
 const skinTex=canvasTex(256,256,(g,w,h)=>{g.fillStyle='#d9c9a2';g.fillRect(0,0,w,h);
  const gr=g.createRadialGradient(128,128,10,128,128,128);gr.addColorStop(0,'rgba(120,92,56,.38)');gr.addColorStop(0.3,'rgba(150,120,80,.14)');gr.addColorStop(0.8,'rgba(0,0,0,0)');gr.addColorStop(1,'rgba(60,40,20,.5)');
  g.fillStyle=gr;g.fillRect(0,0,w,h);
  for(let i=0;i<260;i++){g.fillStyle='rgba(90,66,40,'+(0.03+Math.random()*0.06)+')';g.beginPath();g.arc(Math.random()*w,Math.random()*h,2+Math.random()*9,0,7);g.fill()}});
 const skin=new T.Mesh(hGeo,new T.MeshLambertMaterial({map:skinTex}));drum.add(skin);
 const dents=[];let ringing=false;
 function skinStep(now){
  for(let k=dents.length-1;k>=0;k--)if(now-dents[k].t>1600)dents.splice(k,1);
  if(!dents.length){if(!ringing)return;ringing=false}else ringing=true;
  for(let n=0;n<hN;n++){const x=hp[n*3],z=hp[n*3+2],q=1-(x*x+z*z)/(HR*HR);let y=0;
   for(const d of dents){const age=(now-d.t)/1000,dd=(x-d.x)*(x-d.x)+(z-d.z)*(z-d.z);
    y-=d.f*(0.016*Math.exp(-age/0.3)*Math.cos(age*2*Math.PI*8.5)*q+0.02*Math.exp(-age/0.06)*Math.exp(-dd/0.018)*Math.min(1,q*6))}
   hp[n*3+1]=y}
  hGeo.attributes.position.needsUpdate=true;hGeo.computeVertexNormals()}

 /* ---- the sticks ---- */
 drum.updateMatrixWorld(true);
 const headN=new T.Vector3(0,1,0).transformDirection(drum.matrixWorld);
 const stickMat=new T.MeshLambertMaterial({color:0x8d7350}),padMat=new T.MeshLambertMaterial({color:0xb09a78});
 const sticks=[0,1].map(k=>{const sg=k?1:-1,g=new T.Group();
  const s={k,g,pivot:new T.Vector3(sg*0.6,1.36,0.72),hl:new T.Vector3(sg*0.17,0,0.08),hw:new T.Vector3(),th:0.5,om:0,next:null,stroke:false,thS:0.5,len:1};
  s.hw.copy(s.hl).applyMatrix4(drum.matrixWorld);s.len=s.hw.distanceTo(s.pivot)-0.045;
  const rod=new T.Mesh(new T.CylinderGeometry(0.013,0.021,s.len+0.5,8),stickMat);rod.position.y=(s.len-0.5)/2;      /* the grip end runs back out of frame, into your hands */
  const pad=new T.Mesh(new T.SphereGeometry(0.052,12,10),padMat);pad.position.y=s.len;pad.scale.set(1,1.3,1);
  g.add(rod,pad);g.position.copy(s.pivot);scene.add(g);return s});
 function nextHit(k,now){const p0=api.p0(),bar=16*api.step,b0=Math.max(0,Math.floor((now-p0)/bar));let best=null;
  for(let b=b0;b<b0+2;b++)for(const e of api.pat){if(e[1]!==k)continue;const t=p0+(b*16+e[0])*api.step;if(t>now&&(!best||t<best.t))best={t,f:e[2],rim:e[3]}}
  return best}
 const UP=new T.Vector3(0,1,0),v1=new T.Vector3(),v2=new T.Vector3(),v3=new T.Vector3();
 let kick=0;
 function stickStep(s,now,dt){
  if(!s.next)s.next=nextHit(s.k,now);
  const TW=0.15,rem=(s.next.t-now)/1000;
  if(rem<=TW){
   if(!s.stroke){s.stroke=true;s.thS=Math.max(s.th,0.16)}
   if(rem>0){const u=rem/TW;s.th=s.thS*u*u;s.om=-2*s.thS*u/TW}       /* constant angular acceleration, timed to land on the beat */
   else{const f=s.next.f;s.th=0;s.om=0.5*2*s.thS/TW;s.stroke=false;                /* restitution 0.5 off the skin */
    dents.push({t:now,x:s.hl.x,z:s.hl.z,f});kick=Math.max(kick,f*f);s.next=nextHit(s.k,now+1)}}
  else{const A=0.2+0.33*s.next.f;
   s.om+=(-150*(s.th-A)-13*s.om)*dt;s.th+=s.om*dt;
   if(s.th<0){s.th=0;s.om=-s.om*0.4}
   /* where the next blow falls: the lighter strokes land nearer the rim */
   const sg=s.k?1:-1,tx=sg*(s.next.rim?0.36:0.17),tz=s.next.rim?0.2:0.08;s.hl.x+=(tx-s.hl.x)*Math.min(1,dt*7);s.hl.z+=(tz-s.hl.z)*Math.min(1,dt*7)}
  s.hw.copy(s.hl).applyMatrix4(drum.matrixWorld);
  v1.copy(s.hw).sub(s.pivot).normalize();v2.crossVectors(v1,headN).normalize();v3.copy(v1).applyAxisAngle(v2,s.th);
  s.g.quaternion.setFromUnitVectors(UP,v3)}

 /* ---- frame ---- */
 function size(){const w=host.clientWidth||innerWidth,h=host.clientHeight||innerHeight;R.setSize(w,h,false);
  cam.aspect=w/h;cam.fov=Math.max(40,Math.min(72,2*Math.atan(Math.tan(0.665)/cam.aspect)*180/Math.PI));cam.updateProjectionMatrix()}
 addEventListener('resize',size);size();
 let raf=0,last=0,tAcc=0,t=0,frames=0,dead=false,lost=false;
 /* a lost WebGL context (the system took the GPU back) or a throw in a frame: stop drawing and let the plain CSS card show; stop() still tears everything down */
 const giveUp=e=>{if(lost)return;lost=true;cancelAnimationFrame(raf);cv.classList.remove('on');if(e&&api&&api.fail)try{api.fail(e)}catch(_){}};
 cv.addEventListener('webglcontextlost',ev=>{ev.preventDefault();giveUp(0)});
 const ev=new T.Vector3();
 function frame(ts){
  if(dead||lost)return;raf=requestAnimationFrame(frame);
  try{
  const now=performance.now(),dt=Math.min(0.05,last?(ts-last)/1000:0.016);last=ts;t+=dt;
  for(const s of sticks)stickStep(s,now,dt);
  skinStep(now);
  tAcc+=dt;let n=0;while(tAcc>=1/60&&n++<3){tAcc-=1/60;clothStep(1/60,t)}if(tAcc>0.1)tAcc=0;
  cPos.array.set(cp);cPos.needsUpdate=true;cGeo.computeVertexNormals();
  /* fire */
  for(const f of fires){const fl=0.78+0.2*Math.sin(t*11+f.ph)+0.14*Math.sin(t*23.7+f.ph*2)+0.1*Math.sin(t*5.3+f.ph*3);
   f.light.intensity=f.base*fl;
   f.sp.forEach((s,k)=>{const u=k/4,w=Math.sin(t*(7+k*1.7)+f.ph+k)*0.035*(1+k),sc=(0.62-u*0.36)*(0.9+0.2*Math.sin(t*(13+k*3)+k*2+f.ph));
    s.position.set(f.p.x+w-u*0.1,f.p.y+u*0.42+0.03*Math.sin(t*17+k),f.p.z);s.scale.set(sc*0.8,sc*1.25,1);s.material.opacity=0.95-u*0.55})}
  back.intensity=5.5*(0.85+0.15*Math.sin(t*9.1)+0.08*Math.sin(t*19.3));
  /* embers: buoyancy that dies with the heat, gravity, drag, wind */
  for(let i=0;i<EN;i++){const a=i*3;eLife[i]+=dt;if(eLife[i]>eMax[i]||ePos[a+1]<0){eSpawn(i,false);continue}
   const heat=1-eLife[i]/eMax[i];wind(t,ePos[a],ePos[a+1],ev);
   eV[a]+=((ev.x*0.22-eV[a])*1.4+Math.sin(t*5+i)*0.6)*dt;eV[a+1]+=(7*heat*heat-1.6-eV[a+1]*1.2)*dt;eV[a+2]+=((ev.z*0.22-eV[a+2])*1.4+Math.cos(t*4.3+i*1.7)*0.6)*dt;
   ePos[a]+=eV[a]*dt;ePos[a+1]+=eV[a+1]*dt;ePos[a+2]+=eV[a+2]*dt;
   const b=heat*(0.75+0.25*Math.sin(t*30+i*7));eCol[a]=b;eCol[a+1]=b*(0.25+0.5*heat);eCol[a+2]=b*0.1*heat}
  eGeo.attributes.position.needsUpdate=true;eGeo.attributes.color.needsUpdate=true;
  /* the drummer's head: a slow sway, and a small jolt on the heavy beats */
  kick*=Math.exp(-dt*9);
  cam.position.set(CAM.x+Math.sin(t*0.5)*0.012,CAM.y+Math.sin(t*0.83)*0.008-kick*0.012,CAM.z);cam.lookAt(LOOK.x,LOOK.y+kick*0.01,LOOK.z);
  R.render(scene,cam);
  if(++frames===2)cv.classList.add('on')
  }catch(e){giveUp(e)}}
 /* compile the shaders off the main thread where the browser can (KHR_parallel_shader_compile), then start drawing */
 const run=()=>{if(!dead&&!lost)raf=requestAnimationFrame(frame)};
 try{R.compileAsync(scene,cam).then(run,run)}catch(_){run()}
 return{stop(){if(dead)return;dead=true;window.PE_L3D=0;cancelAnimationFrame(raf);removeEventListener('resize',size);
  scene.traverse(o=>{if(o.geometry)o.geometry.dispose();if(o.material){const m=Array.isArray(o.material)?o.material:[o.material];m.forEach(x=>x.dispose())}if(o.dispose&&o.isInstancedMesh)o.dispose()});
  trash.forEach(x=>x.dispose());
  try{R.dispose();R.forceContextLoss()}catch(_){}
  cv.remove()},
  frames:()=>frames}}
window.PE_LOAD3D={start};
})();
