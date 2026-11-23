import re,sys,os
ROOT=sys.argv[1]
def sub(path, old, new, count=1):
    path=os.path.join(ROOT,path)
    s=open(path).read()
    n=s.count(old)
    if n!=count: sys.exit("FAIL %s: %d matches for %r"%(path,n,old[:70]))
    open(path,'w').write(s.replace(old,new))
H='ios/WebGame/index.html'
sub(H,"<script src=\"monk.js\"></script>","<script src=\"monk.js\"></script>\n<script src=\"king.js\"></script>   <!-- the king (docs/KING_SYSTEM.md): dormant unless the king_system flag or ?king is on -->")
sub(H," age:{name:'Castle Age',t:100,cost:{f:800,g:200}},"," king:{name:'King',hp:130,atk:3,rng:1.1,cdr:1.4,spd:2.73,cost:{},t:0,king:true,noAutoFight:true},   /* king.js (docs/KING_SYSTEM.md): never trained, spawned by PE_KING; stats are rebuilt from his loadout */\n age:{name:'Castle Age',t:100,cost:{f:800,g:200}},")
sub(H,"const DIR_UNIT={swords:'man_at_arms',","const DIR_UNIT={king:'man_at_arms',swords:'man_at_arms',")
sub(H,"function dirSet(u){const s=DIR_UNIT[u.type];","function dirSet(u){if(u.king&&window.PE_KING)return PE_KING.set(u);   /* the king's set follows his loadout (king.js) */\n const s=DIR_UNIT[u.type];")
sub(H,"function uatk(u){return(u.atk||DEFS[u.type].atk+(ARCH[u.type]?civ(u.team,'archerAtk',0):u.type==='swords'?swLine(u.team,'swordsAtk',0):0))+(window.PE_IMP?PE_IMP.dAtk(u):0)}",
 "function uatk(u){const a=(u.atk||DEFS[u.type].atk+(ARCH[u.type]?civ(u.team,'archerAtk',0):u.type==='swords'?swLine(u.team,'swordsAtk',0):0))+(window.PE_IMP?PE_IMP.dAtk(u):0);return u._kA?PE_KING.atk(u,a):a}   /* _kA: the king's leadership aura (king.js) */")
sub(H," if(u.cong)v*=0.85;          /* a dense formation in mud is slower still (campTick sets cong) */\n return v}"," if(u.cong)v*=0.85;          /* a dense formation in mud is slower still (campTick sets cong) */\n if(u._kS)v=PE_KING.spd(u,v);   /* the king's leadership aura (king.js) */\n return v}")
sub(H,"  case 'idle':if(u.type==='monk'){","  case 'idle':if(u.king){if(window.PE_KING)PE_KING.idle(u,dt);break}if(u.type==='monk'){")
sub(H,"t.type!=='vill'&&t.type!=='monk'&&t.type!=='ram'&&!t.ship&&src&&src.kind==='unit'","t.type!=='vill'&&t.type!=='monk'&&!t.king&&t.type!=='ram'&&!t.ship&&src&&src.kind==='unit'")
sub(H," const g=campGround(t);if(g&&g.taken)amt*=g.taken;"," const g=campGround(t);if(g&&g.taken)amt*=g.taken;\n if(t.kdef&&window.PE_KING)amt*=PE_KING.dmgMul(t);   /* a king's armour (capped, king.js) */")
sub(H,"function kill(t){\n if(t.captured)return;","function kill(t){\n if(t.captured)return;\n if(t.king&&window.PE_KING&&PE_KING.fell(t))return;   /* a king is wounded, never dead: he recovers at his castle (king.js) */")
sub(H,"  const d=dist2(u.x,u.y,t.x,t.y);if(d<bd){bd=d;best=t}}\n if(best)return best;","  const d=dist2(u.x,u.y,t.x,t.y)*(t.king?PE_KING.K.targetMul:1);if(d<bd){bd=d;best=t}}   /* a king draws the eye a little (king.js) */\n if(best)return best;")
sub(H,"const canGarrison=u=>u.type==='vill'||u.type==='archer';","const canGarrison=u=>u.type==='vill'||u.type==='archer'||!!u.king;   /* the king garrisons only when the player says so (king.js) */")
sub(H," updAnimals(dt);\n if(shake>0)"," updAnimals(dt);\n if(window.PE_KING)PE_KING.tick(dt);   /* king.js: aura, recovery, spawn (nothing with the flag off) */\n if(shake>0)")
sub(H,"title=first.kind==='unit'?uname(first.type,first.team):","title=first.kind==='unit'?(first.king&&window.PE_KING?PE_KING.title(first):uname(first.type,first.team)):")
sub(H,"function unitStats(u){if(u.ship&&window.PE_SHIPS)","function unitStats(u){if(u.king&&window.PE_KING)return PE_KING.statsHtml(u);if(u.ship&&window.PE_SHIPS)")
sub(H," if(K==='H'){e.preventDefault();goTC();return}"," if(K==='H'){e.preventDefault();goTC();return}\n if(K==='K'&&!mod&&window.PE_KING&&PE_KING.on()){e.preventDefault();if(!e.repeat)PE_KING.selectKing();return}   /* K: the king (king.js) */")
sub(H," if(window.PE_VIKING)try{PE_VIKING.draw(ctx,w2s,time)}catch(_){}"," if(window.PE_KING&&PE_KING.on())try{PE_KING.hud(ctx,w2s)}catch(_){}\n if(window.PE_VIKING)try{PE_VIKING.draw(ctx,w2s,time)}catch(_){}")
sub(H,"  if(!(window.PE_KNIGHTS&&PE_KNIGHTS.unit(KV_G,ctx,ds,sx,sy,u,dirSet(rideSet(u)),u.big||1)))drawDirFrame(ds,sx,sy,u.big||1);",
 "  if(u.king&&window.PE_KING)PE_KING.draw(u,ds,sx,sy,{frame:drawDirFrame,knights:(f,x,y)=>!!(window.PE_KNIGHTS&&PE_KNIGHTS.unit(KV_G,ctx,f,x,y,u,dirSet(u),u.big||1))});   /* the king: reused set + waddle + crown/cape/banner (king.js) */\n  else if(!(window.PE_KNIGHTS&&PE_KNIGHTS.unit(KV_G,ctx,ds,sx,sy,u,dirSet(rideSet(u)),u.big||1)))drawDirFrame(ds,sx,sy,u.big||1);")
S='ios/WebGame/save.js'
sub(S,"'cong fat mor rout sallyT stakeT elevT chargeT spd atk mounted nat tag hero leader captured name route fi enc slot pT sc'","'cong fat mor rout sallyT stakeT elevT chargeT spd atk mounted nat tag hero leader captured name route fi enc slot pT sc king kdef recS recW recT'")
R='ios/WebGame/remoteconfig.js'
sub(R,"    civ_paid: ''   /*","    king_system: false, king_recovery_s: 60,   /* the persistent customizable king (king.js, docs/KING_SYSTEM.md): OFF until the owner turns it on; seconds a fallen king needs to return to his castle */\n    civ_paid: ''   /*")
W='telemetry-worker/src/config.js'
sub(W,"  civ_paid: '',\n};","  king_system: false,          // the persistent customizable king (ios/WebGame/king.js): OFF until the owner turns it on\n  king_recovery_s: 60,         // seconds a fallen king needs to return to his castle (never skippable for silver)\n  civ_paid: '',\n};")
sub(H,'   <button class="pmBtn" id="pmBanner">Banner</button>\n','   <button class="pmBtn" id="pmBanner">Banner</button>\n   <button class="pmBtn" id="pmKing" hidden>Your King</button>\n')
print("hooks ok")
