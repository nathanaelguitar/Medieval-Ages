#!/usr/bin/env node
/* Headless balance harness for the Hundred Years' War campaign.

   Runs each mission and side in Chromium against the real page (file://), stepping update()
   directly so a 20-minute battle takes a few seconds. The "player" is a crude scripted
   commander: it holds its line, commits its reserve when a sector is threatened, and (for
   France) attacks in waves. It is not a good player; it exists to show that a mission is
   winnable, losable, and that its phases fire.

     node art/source/campaign/sim_hyw.cjs [1eng 2fra ...] [--idle|--attack] [--wait=N] [--diff=3]

   The player's doctrine defaults to the side's natural one, so the bare command is meaningful:
   England defends (does nothing, which is the real defensive test) and France attacks (waits for
   its echelons, then attack-moves everything). Override with --idle or --attack.

   Requires playwright (the repo's qwen-code checkout has it) and the Chromium build in
   ~/Library/Caches/ms-playwright. */
const path = require('path');
const { chromium } = require(process.env.PW || '/Users/nathanaelguitar/repos/qwen-code/node_modules/playwright');

const ROOT = path.resolve(__dirname, '../../..');
const URL = 'file://' + ROOT + '/ios/WebGame/index.html';
const EXE = process.env.CHROME || '/Users/nathanaelguitar/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';

const args = process.argv.slice(2);
const idleArg = args.includes('--idle');
const attackArg = args.includes('--attack');
const defendArg = args.includes('--defend');
const flankArg = args.includes('--flank');
const captureArg = args.includes('--capture');
const wave = args.includes('--wave');
const waitArg = args.find(a => a.startsWith('--wait='));
/* France waits for its echelons by default; England never attacks. */
const waitT = waitArg ? +waitArg.split('=')[1] : 600;   /* past Agincourt's last echelon (540 s) */
const seedArg = args.find(a => a.startsWith('--seed='));
const seed = seedArg ? +seedArg.split('=')[1] : 20261020;
const diffArg = args.find(a => a.startsWith('--diff='));
const diff = diffArg ? +diffArg.split('=')[1] : 3;
const only = args.filter(a => /^[1-9](eng|fra)$/.test(a));
const cases = only.length ? only : ['1eng', '1fra', '2eng', '2fra', '3eng', '3fra', '4eng', '4fra'];

/* The scripted player. Runs inside the page every 2 s of game time. */
const PLAYER = `(()=>{
  const mine=units.filter(u=>u.team===0&&!u.dead&&!u.garrisoned&&u.type!=='vill');
  if(!mine.length)return;
  const foe=units.filter(u=>u.team===1&&!u.dead&&!u.garrisoned&&u.type!=='vill');
  if(!foe.length)return;
  const hero=heroOf(CAMP.side);
  /* keep the commander out of the fight, as a player would */
  if(hero&&!hero.dead&&!hero.captured){
    const near=foe.filter(e=>dist2(e.x,e.y,hero.x,hero.y)<64).length;
    if(near>=2&&(!CAMP.done.heroT||time>CAMP.done.heroT)){
      CAMP.done.heroT=time+4;
      const rear=CAMP.M.rear&&CAMP.M.rear[CAMP.side];
      if(rear){hero.order={type:'move'};hero.path=null;hero.nT=0;setPath(hero,rear[0],rear[1])}
    }
  }
  const idle=mine.filter(u=>u.order.type==='idle'&&!u.hold);
  /* A crude commander with two doctrines. DEFEND: shoot what comes, keep the line, commit the
     reserve when the commander is threatened. ATTACK: wait for the battle to open, then send one
     company at a time at the nearest foe, so the mission's own phases still matter. */
  const ATTACK=__ATTACK__;
  const WAVE=__WAVE__;
  const WAIT=__WAIT__;
  const FLANK=__FLANK__;
  const CAPTURE=__CAPTURE__;
  /* a patient attacker waits for its echelons before committing */
  if(WAIT&&CAMP.t<WAIT)return;
  /* a flank attack: send companies at the two lane approaches instead of the centre */
  /* a capture attempt: send the mobile reserve at the enemy commander, everyone else pins the line */
  if(CAPTURE&&CAMP.t>=WAIT&&CAMP.t%20===0){
    const foeHero=heroOf('eng');
    if(foeHero&&!foeHero.dead&&!foeHero.captured){
      const res=mine.filter(u=>!u.hero&&(u.type==='knight'||u.tag==='fres'||u.tag==='royal'));
      if(res.length)campOrder(res,foeHero.x,foeHero.y);
      const rest=mine.filter(u=>!u.hero&&!res.includes(u)&&u.order.type==='idle');
      if(rest.length){const c=centroid(units.filter(u=>u.team===1&&!u.dead))||[28,28];
        campOrder(rest,c[0],c[1])}
    }
  }
  if(FLANK&&CAMP.t>=WAIT&&CAMP.t%30===0){
    const lanes=[P(-10,40),P(-10,60)];
    const grp=mine.filter(u=>!u.hero&&u.order.type==='idle');
    if(grp.length){const half=Math.ceil(grp.length/2);
      campOrder(grp.slice(0,half),lanes[0][0],lanes[0][1]);
      campOrder(grp.slice(half),lanes[1][0],lanes[1][1])}
  }
  /* a coordinated attacker: one contingent at a time, missile troops first */
  if(WAVE&&CAMP.t>=60&&CAMP.t%60===0){
    const order=['genN','genS','north','frN','south','frS','center','frC','royal','fres','frR'];
    const step=Math.floor((CAMP.t-60)/60)%order.length;
    const tag=order[step];
    const grp=mine.filter(u=>u.tag===tag&&!u.hero);
    if(grp.length){const c=centroid(foe);if(c)campOrder(grp,c[0],c[1])}
  }
  if(ATTACK&&CAMP.t>=60){
    for(const u of idle){
      if(u.hero)continue;   /* the commander stays back */
      let best=null,bd=1e9;
      for(const e of foe){const d=dist2(u.x,u.y,e.x,e.y);if(d<bd){bd=d;best=e}}
      if(!best)continue;
      if(u.type==='archer'&&bd<urng(u)*urng(u)*0.8)continue;
      if(ATTACK&&u.tag&&!/^fr|^north|^south|^center|^royal|^fres|^gen/.test(u.tag))continue;
      u.order={type:'amove',x:best.x,y:best.y,tgt:null};u.path=null;u.nT=0;setPath(u,best.x,best.y);
    }
  }
  /* commit the reserve when the enemy is close to the commander */
  if(hero&&!hero.dead&&!CAMP.done.autoRes){
    const near=foe.filter(e=>dist2(e.x,e.y,hero.x,hero.y)<100).length;
    const hurt=mine.length<CAMP.startN[CAMP.side]*0.8;
    if(near>=6||hurt){CAMP.done.autoRes=true;
      const res=mine.filter(u=>u.tag==='res'||u.tag==='fres');
      if(res.length){const c=centroid(foe)||[hero.x,hero.y];campOrder(res,c[0],c[1])}}
  }
  /* shift idle companies to the sector where the fighting is. A defender only slides along its
     own line; an attacker goes for the throat. */
  if(!CAMP.done.shiftT||time>CAMP.done.shiftT){
    CAMP.done.shiftT=time+5;
    /* the threatened sector is where the enemy is near our own line, not the enemy's staging area */
    const own=centroid(mine)||[28,28];
    const engaged=foe.filter(e=>dist2(e.x,e.y,own[0],own[1])<625);
    const hot=engaged.length?centroid(engaged):null;
    if(hot){
      /* only an ATTACKER repositions its archers. A defender that walks its bows toward the
         enemy leaves the ridge or the hill, which is exactly the advantage it is defending. */
      const arch=ATTACK?mine.filter(u=>u.order.type==='idle'&&!u.hold&&u.type==='archer'&&
        dist2(u.x,u.y,hot[0],hot[1])>urng(u)*urng(u)):[];
      if(arch.length>=3){
        const a=centroid(arch)||[hot[0],hot[1]];
        const dx=hot[0]-a[0],dy=hot[1]-a[1],L=Math.hypot(dx,dy)||1;
        const tx=hot[0]-dx/L*7,ty=hot[1]-dy/L*7;
        campOrder(arch,tx,ty,false);
      }
      if(ATTACK&&CAMP.t>=60){
        const quiet=mine.filter(u=>u.order.type==='idle'&&!u.hold&&u.type!=='archer'&&
          dist2(u.x,u.y,hot[0],hot[1])>64);
        if(quiet.length>=3)campOrder(quiet,hot[0],hot[1]);
      } else {
        /* defenders: only the companies the enemy has actually reached step in */
        /* never the commander: he is a defeat condition, and the old filter walked him into
           the melee, which is why Crécy as England "lost" on Hard with the Prince dead */
        const near=mine.filter(u=>u.order.type==='idle'&&!u.hold&&!u.hero&&u.type!=='archer'&&
          dist2(u.x,u.y,hot[0],hot[1])<144);
        if(near.length>=3)campOrder(near,hot[0],hot[1]);
      }
    }
  }
})()`;

async function run(browser, key) {
  const m = +key[0], side = key.slice(1);
  /* The side's natural doctrine unless overridden. England DEFENDS: the scripted player
     repositions archers, commits its reserve and pulls its commander back, but never charges.
     France ATTACKS: it waits for its echelons, then attack-moves. --idle does nothing at all. */
  const idle = idleArg;
  const attack = attackArg || (!idleArg && !defendArg && side === 'fra');
  const flank = flankArg;
  const CAPTURE = captureArg;
  const ctx = await browser.newContext({ viewport: { width: 844, height: 390 }, has_touch: true });
  await ctx.route(/^https?:\/\/[^/]*(\.workers\.dev|medieval-ages-(stats|play))/i, r => r.abort());   // never reach the production Workers (tests/pw_common.py)
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', e => errs.push('pageerror: ' + e.message));
  p.on('console', msg => { if (msg.type() === 'error') errs.push('console: ' + msg.text()); });
  await p.addInitScript(`try{localStorage.setItem('pe_camp_diff_hyw','${diff}/10')}catch(e){}`);
  /* The map, unit jitter and combat rolls all use Math.random(), so two runs of the same mission
     are not comparable. Seed it: the same seed reproduces the same battle, which is what makes
     these numbers a measurement rather than an anecdote. */
  /* The render loop keeps running while the world is paused and draws particles, which also call
     Math.random(). That made the stream depend on how many frames the browser happened to draw
     between two evaluate() calls, so a full six-mission run and a single-mission run disagreed.
     __seed() lets the harness restart the stream at a known point: once before the map is built,
     and once at the top of every chunk. Each chunk is then a pure function of its start state. */
  await p.addInitScript(`(()=>{let s=${seed >>> 0}||1;
    Math.random=function(){s^=s<<13;s>>>=0;s^=s>>17;s^=s<<5;s>>>=0;return s/4294967296};
    window.__seed=function(n){s=(n>>>0)||1}})()`);
  await p.goto(URL + `#camp=hyw${m}${side}`);
  await p.waitForTimeout(1200);
  const brief = await p.evaluate(`({name:bfName.textContent,date:bfDate.textContent,
    obj:[...bfObj.children].map(l=>l.textContent),opt:[...bfOpt.children].map(l=>l.textContent),
    diff:CAMP.diff,startN:CAMP.startN})`);
  /* pause first, then reseed, so the map and the starting jitter are built from a known stream */
  await p.evaluate(`paused=true;__seed(${seed})`);
  await p.evaluate('PE_CAMP.begin()');
  await p.waitForTimeout(200);
  await p.evaluate('try{hintEnd()}catch(e){}');
  /* The page's requestAnimationFrame loop also calls update(), so a seeded run was still racing
     the live clock. Pause the world: the loop then skips update(), and this harness is the only
     thing advancing time. campTick does not check `paused`, so the mission script still runs. */
  await p.evaluate('paused=true');

  const log = [];
  let last = null;
  for (let chunk = 0; chunk < 140; chunk++) {
    const r = await p.evaluate(`(()=>{
      __seed(${(seed + chunk * 2654435761) >>> 0});
      const t0=performance.now();let n=0,worst=0;
      for(let k=0;k<200&&!over;k++){
        const a=performance.now();time+=0.05;update(0.05);worst=Math.max(worst,performance.now()-a);n++;
        if(k%40===0&&!${idle})${PLAYER.replace('__ATTACK__', String(attack)).replace('__WAVE__', String(wave)).replace('__WAIT__', String(waitT)).replace('__FLANK__', String(flank)).replace('__CAPTURE__', String(captureArg))};
      }
      return {ms:(performance.now()-t0)/Math.max(1,n),worst,
        t:CAMP.t,phase:CAMP.phase,over,
        mine:units.filter(u=>u.team===0&&!u.dead).length,
        theirs:units.filter(u=>u.team===1&&!u.dead).length,
        fallen:CAMP.fallen.slice(),mor:CAMP.mor,
        heroes:Object.fromEntries(Object.entries(CAMP.heroes).map(([k,h])=>[k,h&&{hp:Math.round(h.hp),dead:!!h.dead,captured:!!h.captured}])),
        opt:campOpt()};
    })()`);
    last = r;
    /* the update-time field is a measurement of the machine, not of the battle: it is printed
       separately so the battle log itself is byte-identical between two runs of the same seed */
    if (chunk % 3 === 0 || r.over) log.push(`t${String(r.t).padStart(4)} ph${r.phase} mine ${String(r.mine).padStart(3)} theirs ${String(r.theirs).padStart(3)} fallen ${r.fallen} mor ${Object.entries(r.mor).map(([k,v])=>k+':'+v.toFixed(2)).join(' ')}`);
    if (r.over) break;
  }
  await p.waitForTimeout(1100);
  const end = await p.evaluate(`({title:endTitle.textContent,sub:endSub.textContent,stats:endStats.innerText,
    unlocked:PE_CAMP.state().unlocked})`);
  console.log(`\n=== M${m} ${side} (diff ${brief.diff}) ${brief.name} · ${brief.date}`);
  console.log('  start', JSON.stringify(brief.startN), '| objectives:', brief.obj.length, '| optional:', brief.opt.length);
  for (const l of log) console.log('   ', l);
  console.log('  END:', end.title, '—', end.sub);
  console.log('  stats:', end.stats.replace(/\n/g, ' | '));
  console.log('  heroes:', JSON.stringify(last.heroes));
  if (errs.length) console.log('  ERRORS:', errs.slice(0, 6));
  await ctx.close();
  return { key, end, last, errs };
}

(async () => {
  const browser = await chromium.launch({ executablePath: EXE });
  const out = [];
  for (const k of cases) out.push(await run(browser, k));
  await browser.close();
  const bad = out.filter(o => o.errs.length);
  if (bad.length) { console.log('\nPAGE ERRORS in', bad.map(b => b.key).join(', ')); process.exitCode = 1; }
})();
