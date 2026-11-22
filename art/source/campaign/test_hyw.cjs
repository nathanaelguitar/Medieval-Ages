#!/usr/bin/env node
/* Acceptance checks for the Hundred Years' War campaign, run against the real page in Chromium
   (file://, the way the app loads it).

     node art/source/campaign/test_hyw.cjs

   Covers: all six variants load and start; briefings carry objectives and optional objectives;
   the campaign menu, unlocking and persistence; commander capture (and that a captured commander
   cannot be killed or targeted); the terrain, morale, fatigue, ammunition and stakes mechanics;
   mission restart; and that the Scottish campaign and the skirmish still work. */
const path = require('path');
const { chromium } = require(process.env.PW || '/Users/nathanaelguitar/repos/qwen-code/node_modules/playwright');

const ROOT = path.resolve(__dirname, '../../..');
const URL = 'file://' + ROOT + '/ios/WebGame/index.html';
const EXE = process.env.CHROME || '/Users/nathanaelguitar/Library/Caches/ms-playwright/chromium-1248/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const STUB = `window.OE_NATIVE_INTRO=true;window.webkit={messageHandlers:{oelog:{postMessage(){}},openURL:{postMessage(){}},requestReview:{postMessage(){}}}};`;

let pass = 0, fail = 0;
const ok = (name, cond, extra) => {
  if (cond) { pass++; console.log('  ok   ' + name); }
  else { fail++; console.log('  FAIL ' + name + (extra !== undefined ? ' — ' + JSON.stringify(extra) : '')); }
};

async function open(browser, hash, storage) {
  const ctx = await browser.newContext({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
  await ctx.route(/^https?:\/\/[^/]*(\.workers\.dev|medieval-ages-(stats|play))/i, r => r.abort());   // never reach the production Workers (tests/pw_common.py)
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', e => errs.push('pageerror: ' + e.message));
  p.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text()); });
  await p.addInitScript(STUB);
  if (storage) await p.addInitScript('try{' + Object.entries(storage).map(([k, v]) => `localStorage.setItem(${JSON.stringify(k)},${JSON.stringify(v)})`).join(';') + '}catch(e){}');
  await p.goto(URL + (hash || ''));
  await p.waitForTimeout(1200);
  return { ctx, p, errs };
}

async function run(browser) {
  console.log('\nSix variants');
  for (const m of [1, 2, 3, 4]) for (const s of ['eng', 'fra']) {
    const { ctx, p, errs } = await open(browser, `#camp=hyw${m}${s}`);
    const b = await p.evaluate(`({name:bfName.textContent,date:bfDate.textContent,num:bfNum.textContent,
      obj:[...bfObj.children].map(l=>l.textContent),opt:[...bfOpt.children].map(l=>l.textContent),
      camp:CAMP.camp,side:CAMP.side,startN:CAMP.startN,heroes:Object.keys(CAMP.heroes)})`);
    ok(`M${m} ${s} briefing`, b.name.length > 2 && b.obj.length >= 3 && b.opt.length >= 3 && b.camp === 'hyw' && b.side === s, b);
    ok(`M${m} ${s} date`, /13\d\d|14\d\d/.test(b.date), b.date);
    await p.evaluate('PE_CAMP.begin()');
    await p.waitForTimeout(300);
    const st = await p.evaluate('PE_CAMP.state()');
    ok(`M${m} ${s} starts`, st.started && st.mine > 20 && st.theirs > 20, { mine: st.mine, theirs: st.theirs });
    ok(`M${m} ${s} no page errors`, errs.length === 0, errs.slice(0, 3));
    await ctx.close();
  }

  console.log('\nMenu and progress');
  {
    const { ctx, p, errs } = await open(browser, '');
    await p.evaluate("window.dispatchEvent(new Event('oe-intro-done'))");
    await p.waitForTimeout(200);
    await p.tap('#campBtn'); await p.waitForTimeout(300);
    const card = await p.evaluate('cmWrap.innerText');
    ok('campaign card lists both wars', /Scottish Independence/.test(card) && /Hundred Years/.test(card), card.slice(0, 80));
    await p.tap('.cmCamp[data-c="hyw"]'); await p.waitForTimeout(250);
    const sides = await p.evaluate('cmWrap.innerText');
    ok('HYW offers England and France', /Play as England/.test(sides) && /Play as France/.test(sides));
    await p.tap('.cmSide[data-s="fra"]'); await p.waitForTimeout(250);
    const list = await p.evaluate("[...document.querySelectorAll('.cmRow')].map(r=>r.className+'|'+r.innerText.replace(/\\n/g,' '))");
    /* the list is the mission data's length: the HYW gained a fourth battle (Formigny, 1450) */
    ok('every mission is listed with its date',
      list.length === 4 && /1346/.test(list[0]) && /1356/.test(list[1]) && /1415/.test(list[2]) && /1450/.test(list[3]), list);
    ok('mission 2 locked on a fresh save', /lock/.test(list[1]), list[1]);
    await p.tap('.cmRow[data-m="2"]'); await p.waitForTimeout(300);
    ok('locked mission does not open', await p.evaluate("campOv.style.display") === 'flex');
    ok('menu has no page errors', errs.length === 0, errs.slice(0, 3));
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#campmenu=hyw:eng', { pe_camp_hyw_eng: '2' });
    const rows = await p.evaluate("[...document.querySelectorAll('.cmRow')].map(r=>r.className)");
    ok('England progress 2: mission 1 done, 2 open, 3 locked', !/lock/.test(rows[0]) && !/lock/.test(rows[1]) && /lock/.test(rows[2]), rows);
    const fra = await p.evaluate("campUnlocked('hyw','fra')");
    ok('France progress is independent', fra === 1, fra);
    await ctx.close();
  }
  {
    /* the menu totals are derived from the mission table too: a finished HYW campaign used to
       read "4/3 won" and "8/6 won" because only the unlock cap had been widened */
    const { ctx, p } = await open(browser, '#campmenu=hyw', { pe_camp_hyw_eng: '5' });
    const sides = await p.evaluate('cmWrap.innerText');
    ok('the HYW side card counts four missions', /\/4 won/.test(sides), sides.slice(0, 160));
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#campmenu=card');
    const card = await p.evaluate('cmWrap.innerText');
    ok('the campaign card counts eight HYW battles', /\/8 won/.test(card), card.slice(0, 200));
    ok('the campaign card lists Formigny', /Formigny/.test(card), card.slice(0, 200));
    ok('the campaign card counts six Scottish battles', /\/6 won/.test(card), card.slice(0, 200));
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    await p.evaluate('PE_CAMP.win()'); await p.waitForTimeout(1200);
    const un = await p.evaluate("PE_CAMP.state().unlocked.hyw.eng");
    ok('win unlocks the next mission', un === 2, un);
    const stats = await p.evaluate('endStats.innerText');
    ok('debrief shows casualties, survivors and time', /casualties/i.test(stats) && /soldiers left/i.test(stats) && /Time/i.test(stats), stats);
    const epi = await p.evaluate('endEpi.innerText');
    ok('debrief distinguishes history from the player outcome', /AFTERWARDS|HISTORY RECORDS/.test(epi), epi.slice(0, 60));
    await p.tap('#nextBtn'); await p.waitForTimeout(1800);
    const nx = await p.evaluate('CAMP&&CAMP.camp+CAMP.m+CAMP.side');
    ok('Next Mission opens mission 2 as England', nx === 'hyw2eng', nx);
    await ctx.close();
  }

  console.log('\nMission count and the last mission');
  {
    /* the briefing counts the missions in the data, not a hard-coded three */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    const num = await p.evaluate('bfNum.textContent');
    ok('the HYW briefing says "of 4"', /of 4\b/.test(num), num);
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=1sco');
    const num = await p.evaluate('bfNum.textContent');
    ok('the Scottish briefing still says "of 3"', /of 3\b/.test(num), num);
    await ctx.close();
  }
  {
    /* Agincourt is mission 3 of 4, so Next must be offered and must open Formigny */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    await p.evaluate('PE_CAMP.win()'); await p.waitForTimeout(1200);
    const shown = await p.evaluate("getComputedStyle(nextBtn).display!=='none'");
    ok('Next Mission is offered after Agincourt', shown);
    await p.tap('#nextBtn'); await p.waitForTimeout(1800);
    const nx = await p.evaluate('CAMP&&CAMP.camp+CAMP.m+CAMP.side');
    ok('Next Mission opens Formigny', nx === 'hyw4eng', nx);
    await ctx.close();
  }
  {
    /* winning the last mission must read as "campaign complete", not "mission 4 unlocked" */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    await p.evaluate('PE_CAMP.win()'); await p.waitForTimeout(1200);
    const un = await p.evaluate('PE_CAMP.state().unlocked.hyw.eng');
    ok('winning Formigny marks the campaign complete', un === 5, un);
    const shown = await p.evaluate("getComputedStyle(nextBtn).display!=='none'");
    ok('Next Mission is hidden after the last mission', !shown);
    const sub = await p.evaluate('endSub.textContent');
    ok('the debrief says the campaign is won', /campaign is won/i.test(sub), sub);
    await ctx.close();
  }

  console.log('\nCommander capture');
  {
    const { ctx, p, errs } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const king=heroOf('fra');
      /* take the King away from his household, then close the net with three Englishmen */
      king.x=20;king.y=20;king.path=null;king.order={type:'idle'};
      for(const u of units)if(u!==king&&u.team===king.team&&dist2(u.x,u.y,20,20)<36){u.x+=8;u.y+=8}
      const mine=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill').slice(0,3);
      mine.forEach((u,i)=>{u.x=20+0.6*(i-1);u.y=20.4;u.path=null;u.order={type:'idle'}});
      king.hp=king.maxhp*0.4;
      const can=campCapture(king);
      campDoCapture(king);
      const after={captured:!!king.captured,hp:king.hp,dead:!!king.dead,name:king.name};
      damage(king,9999,0,mine[0]);
      const stillAlive=!king.dead&&king.hp>0;
      const targeted=units.some(u=>u.team===0&&u.order.target===king);
      return {can,after,stillAlive,targeted,over,sub:endSub.textContent}})()`);
    ok('capture condition is met by 3 soldiers and half strength', r.can === true, r);
    ok('capture marks the commander, not a corpse', r.after.captured && !r.after.dead && r.after.hp > 0, r.after);
    ok('a captured commander cannot be killed', r.stillAlive, r);
    ok('a captured commander is not targeted', !r.targeted, r);
    ok('capturing John II wins the battle', r.over === true, r.sub);
    ok('capture run has no page errors', errs.length === 0, errs.slice(0, 3));
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const k=heroOf('fra');
      const strong=campCapture(k);
      k.hp=k.maxhp*0.3;
      const unguarded=campCapture(k);
      return {strong,unguarded}})()`);
    ok('no capture at full strength', r.strong === false, r);
    ok('no capture without a net round him', r.unguarded === false, r);
    await ctx.close();
  }
  {
    /* The capture must fire from a real lethal blow in combat, not only from a direct call:
       damage() checks the net before it applies the killing damage. */
    const { ctx, p, errs } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const king=heroOf('fra');
      king.x=20;king.y=20;king.path=null;king.order={type:'idle'};
      for(const u of units)if(u!==king&&u.team===king.team&&dist2(u.x,u.y,20,20)<36){u.x+=8;u.y+=8}
      const mine=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill').slice(0,3);
      mine.forEach((u,i)=>{u.x=20+0.6*(i-1);u.y=20.4;u.path=null;u.order={type:'idle'}});
      king.hp=king.maxhp*0.4;
      /* a blow that would otherwise be fatal */
      damage(king,9999,0,mine[0]);
      return {captured:!!king.captured,dead:!!king.dead,hp:king.hp,over,title:endTitle.textContent}})()`);
    ok('a lethal blow takes the commander instead of killing him',
      r.captured === true && r.dead === false && r.hp > 0, r);
    ok('the capture-by-combat path wins the battle', r.over === true && r.title === 'Victory', r);
    ok('capture-by-combat has no page errors', errs.length === 0, errs.slice(0, 3));
    await ctx.close();
  }
  {
    /* The second branch of the capture rule: his guard is still around him, but the army has
       lost the will to fight. Both branches must be reachable, and neither alone is enough. */
    const { ctx, p } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const king=heroOf('fra');
      const mine=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill').slice(0,3);
      mine.forEach((u,i)=>{u.x=king.x+0.6*(i-1);u.y=king.y+0.4;u.path=null;u.order={type:'idle'}});
      king.hp=king.maxhp*0.4;
      const friends=units.filter(u=>u!==king&&u.team===king.team&&!u.dead&&dist2(u.x,u.y,king.x,king.y)<=9).length;
      const steady=campCapture(king);
      for(const u of units)if(u.team===king.team&&!u.dead)u.mor=0.3;
      const shaken=campCapture(king);
      return {friends,steady,shaken}})()`);
    ok('a commander with a guard and a steady army is not taken', r.friends > 1 && r.steady === false, r);
    ok('a broken army lets the net close even with a guard', r.shaken === true, r);
    await ctx.close();
  }

  console.log('\nTerrain, morale, fatigue, ammunition, stakes');
  {
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const mud=[];for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)if(tiles[y*MAP+x]===6)mud.push([x,y]);
      const [mx,my]=mud[Math.floor(mud.length/2)];
      const mudSlow=slowAt(mx+0.5,my+0.5,'swords'), mudLight=slowAt(mx+0.5,my+0.5,'archer');
      const firmSlow=slowAt(2.5,2.5,'swords');
      const g=campGround({x:mx+0.5,y:my+0.5,type:'swords'});
      const arch=units.filter(u=>u.team===0&&u.type==='archer');
      const ammo0=arch[0].ammo;
      const stakes0=CAMP.stakes;
      selection=arch.slice(0,2);campStakes();
      const stakes1=CAMP.stakes;
      const stakeB=buildings.filter(b=>b.type==='palisade'&&b.team===0).length;
      return {mudTiles:mud.length,mudSlow,mudLight,firmSlow,g,ammo0,stakes0,stakes1,stakeB,
        fatigue:!!CAMP.M.fatigue,morale:!!CAMP.M.morale,ammo:!!CAMP.M.ammo}})()`);
    ok('the field has mud', r.mudTiles > 100, r.mudTiles);
    ok('mud slows heavy foot more than light', r.mudSlow < r.mudLight && r.mudSlow < 0.6, r);
    ok('firm ground is not slowed', r.firmSlow === 1, r.firmSlow);
    ok('mud disorders the men in it', r.g && r.g.taken > 1, r.g);
    ok('archers carry limited arrows', r.ammo0 > 0 && r.ammo === true, r.ammo0);
    ok('stakes can be planted and are spent', r.stakes1 < r.stakes0 && r.stakeB > 0, r);
    ok('fatigue and morale are on for Agincourt', r.fatigue && r.morale, r);
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const u=units.find(x=>x.team===0&&x.type==='swords');
      const f0=u.fat||0;
      /* fighting tires a man: keep him engaged for ten seconds of game time */
      for(let i=0;i<200;i++){u.engaged=time;time+=0.05;update(0.05)}
      const f1=u.fat||0;
      u.engaged=-99;
      for(let i=0;i<200;i++){time+=0.05;update(0.05)}
      const f2=u.fat||0;
      const m0=u.mor??1;
      const mate=units.find(x=>x.team===0&&x!==u&&x.type==='swords');
      mate.x=u.x+1;mate.y=u.y+1;kill(mate);
      const m1=u.mor??1;
      return {f0,f1,f2,m0,m1}})()`);
    ok('fatigue builds while marching', r.f1 > r.f0, r);
    ok('fatigue recovers at rest', r.f2 < r.f1, r);
    ok('a nearby death lowers morale', r.m1 < r.m0, r);
    await ctx.close();
  }

  console.log('\nRestart and defeat');
  {
    const { ctx, p } = await open(browser, '#camp=hyw1fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    await p.evaluate('PE_CAMP.lose()'); await p.waitForTimeout(1200);
    ok('defeat card shows', await p.evaluate("endTitle.textContent") === 'Defeat');
    ok('defeat does not unlock', await p.evaluate("PE_CAMP.state().unlocked.hyw.fra") === 1);
    await p.tap('#againBtn'); await p.waitForTimeout(1800);
    const st = await p.evaluate('PE_CAMP.state()');
    ok('Try Again restarts the same mission', st.m === 1 && st.side === 'fra' && !st.over, { m: st.m, side: st.side, over: st.over });
    await ctx.close();
  }

  console.log('\nSide-specific tools and state-machine fixes');
  {
    /* Agincourt as France must not inherit England's stakes, quiver or baggage */
    const { ctx, p } = await open(browser, '#camp=hyw3fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const st=buildings.filter(b=>b.type==='palisade');
      const fra=units.filter(u=>u.nat==='fra'&&u.type==='archer');
      const eng=units.filter(u=>u.nat==='eng'&&u.type==='archer');
      return {stakeTeams:[...new Set(st.map(b=>b.team))],stakes:CAMP.stakes,
        fraAmmo:fra[0]&&fra[0].ammo,engAmmo:eng[0]&&eng[0].ammo,
        bagTeam:buildings.find(b=>b.name==='Baggage Train').team}})()`);
    ok('stakes belong to England, not the player', r.stakeTeams.length === 1 && r.stakeTeams[0] === 1, r.stakeTeams);
    ok('France cannot deploy stakes', r.stakes === 0, r.stakes);
    ok('only the English archers carry a quiver', r.engAmmo > 0 && r.fraAmmo === undefined, r);
    ok('the baggage train is English', r.bagTeam === 1, r.bagTeam);
    await ctx.close();
  }
  {
    /* hold timers advance once a second, not once per caller */
    const { ctx, p } = await open(browser, '#camp=hyw1fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const z=CAMP.M.wind;CAMP.hold={};
      const fr=units.filter(u=>u.team===0&&u.type==='swords').slice(0,8);
      fr.forEach((u,i)=>{u.x=z[0]+(i%3)*0.4;u.y=z[1]+Math.floor(i/3)*0.4});
      for(let i=0;i<10;i++){campHoldTick();campStatus(true);campCheck()}
      return {after10:CAMP.hold.wind}})()`);
    ok('a 10-second hold counts 10, not 20+', r.after10 === 10, r);
    await ctx.close();
  }
  {
    /* the Prince's contingent must not share his tag, or his death never registers */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const pr=tagged('prince'),g=tagged('princeG');
      return {princeN:pr.length,princeIsHero:!!(pr[0]&&pr[0].hero),guardN:g.length}})()`);
    ok('the Prince is the only unit tagged prince', r.princeN === 1 && r.princeIsHero, r);
    ok('his contingent has its own tag', r.guardN >= 6, r.guardN);
    await ctx.close();
  }
  {
    /* a rallied company rejoins the battle; commanders never rout */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const u=units.find(x=>x.team===1&&x.type==='swords'&&!x.hero);
      u.rout=time-1;u.mor=0.5;campMorale();
      const hero=heroOf('eng');hero.mor=0.01;hero.rout=0;campMorale();
      return {ralliedHold:u.hold,ralliedRout:u.rout,heroRout:hero.rout||0}})()`);
    ok('a rallied company is not left holding', r.ralliedHold === false, r);
    ok('a commander never routs', r.heroRout === 0, r);
    await ctx.close();
  }
  {
    /* difficulty must change timing and morale, not only health */
    const seen = [];
    for (const d of [1, 3, 6]) {
      const { ctx, p } = await open(browser, '#camp=hyw1eng', { pe_camp_diff_hyw: d + '/10' });
      seen.push(await p.evaluate(`({d:CAMP.diff,react:+CAMP.D.react.toFixed(2),mor:+CAMP.D.mor.toFixed(2),aiT90:aiT(90)})`));
      await ctx.close();
    }
    ok('difficulty scales the AI attack timing', seen[0].aiT90 > seen[1].aiT90 && seen[1].aiT90 > seen[2].aiT90, seen);
    ok('difficulty scales morale resilience', seen[0].mor > seen[1].mor && seen[1].mor > seen[2].mor, seen);
  }
  {
    /* The HYW profile must not lean on raw health: its battles are already lopsided, and size +
       HP + attack all climbing together made five of six variants unwinnable at Hard. */
    const { ctx, p } = await open(browser, '#camp=hyw1eng', { pe_camp_diff_hyw: '6/10' });
    const hyw = await p.evaluate(`({hp:+CAMP.D.hp.toFixed(3),atk:+CAMP.D.atk.toFixed(3),
      size:+CAMP.D.size.toFixed(3),react:+CAMP.D.react.toFixed(3)})`);
    await ctx.close();
    ok('the HYW Hard profile barely touches HP and attack',
      hyw.hp <= 1.1 && hyw.atk <= 1.1, hyw);
    ok('the HYW Hard profile still scales aggression', hyw.react < 0.9, hyw);
    /* a defending AI does not get a bigger garrison: more men is pressure, not defence */
    const atk = await open(browser, '#camp=hyw1eng', { pe_camp_diff_hyw: '6/10' });
    const a = await atk.p.evaluate('+CAMP.D.size.toFixed(3)');
    await atk.ctx.close();
    const def = await open(browser, '#camp=hyw1fra', { pe_camp_diff_hyw: '6/10' });
    const d = await def.p.evaluate('+CAMP.D.size.toFixed(3)');
    await def.ctx.close();
    ok('an attacking AI gets more men than a defending one', a > d && d === 1, { attacker: a, defender: d });
    /* Scotland keeps the original curve: no soft profile, no role split */
    /* the Scottish difficulty is capped by the skirmish level the player has unlocked */
    const scot = await open(browser, '#camp=1sco', { pe_camp_diff: '6/6', pe_level_unlocked: '6' });
    const s = await scot.p.evaluate(`({hp:+CAMP.D.hp.toFixed(3),size:+CAMP.D.size.toFixed(3)})`);
    await scot.ctx.close();
    ok('the Scottish campaign keeps its original difficulty curve', s.hp > 1.1, s);
  }
  {
    /* the withdrawal routes must not overlap the English start */
    const { ctx, p } = await open(browser, '#camp=hyw2fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const M=CAMP.M;
      return {n:campCount('eng',...M.exitN),s:campCount('eng',...M.exitS),over:over}})()`);
    ok('the English do not start inside the withdrawal routes', r.n < 8 && r.s < 8 && !r.over, r);
    await ctx.close();
  }

  console.log('\nObjective rows must agree with the battle-end rules');
  {
    /* losing your OWN commander is a defeat at once, whatever the army's losses */
    const { ctx, p } = await open(browser, '#camp=hyw2fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const k=heroOf('fra');k.hp=1;
      const lossBefore=+campLossPct('fra').toFixed(3);
      damage(k,9999,1,null);campCheck();
      return {lossBefore,dead:!!k.dead,over,sub:endSub.textContent}})()`);
    ok('losing King John II ends the battle even at low losses', r.over === true && r.lossBefore < 0.35, r);
    await ctx.close();
  }
  {
    /* Crécy as France: the briefing offers "kill King Edward III once his host is shaken" as a
       real route. It must win, and it must NOT win while the English line is still intact. */
    const { ctx, p } = await open(browser, '#camp=hyw1fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      /* past the last echelon (570 s) but before nightfall (900 s) */
      CAMP.t=600;campEchelons();
      const ed=heroOf('eng');
      /* a lucky raid on an intact army must not end the battle */
      ed.hp=1;damage(ed,9999,0,null);
      const early=CAMP.M.check(CAMP.t);
      const ed2=heroOf('eng');
      if(ed2&&!ed2.dead){ed2.hp=1;damage(ed2,9999,0,null)}
      /* now shake the host: 40% of the English are down, but the army is not broken */
      /* team 0 is the player (France here), so select the English by nation */
      const eng=units.filter(u=>u.nat==='eng'&&!u.dead&&u.type!=='vill'&&!u.hero);
      eng.slice(0,Math.round(eng.length*0.4)).forEach(u=>{u.dead=true});
      units=units.filter(u=>!u.dead);
      const loss=+campLossPct('eng').toFixed(3), broken=campBroken('eng');
      const late=CAMP.M.check(CAMP.t);
      const row=CAMP.M.status(CAMP.t).find(x=>/kill King Edward III/i.test(x.s));
      return {early,loss,broken,late,row:row&&{s:row.s,ok:row.ok}}})()`);
    ok('killing Edward III alone does not win while his host stands', r.early === null, r);
    ok('a shaken English host plus the King’s death wins Crécy for France',
      r.loss >= 0.35 && r.broken === false && Array.isArray(r.late) && r.late[0] === true, r);
    ok('the commander-death objective row agrees with the win', !!r.row && r.row.ok === true, r.row);
    await ctx.close();
  }
  {
    /* A green objective row must mean the battle is actually won. Drive each case to a REAL win
       state (every echelon arrived, the enemy host destroyed) and assert the row and check() agree.
       The earlier version only reached 40% losses, where both the row and check() were false, so
       it never verified a win at all. */
    const cases = [
      ['#camp=hyw1eng', /Break the French army/],
      ['#camp=hyw2eng', /Repulse the French/],
      ['#camp=hyw3eng', /Rout the French/],
      ['#camp=hyw3fra', /surrender or withdraw/],
    ];
    for (const [hash, re] of cases) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      const r = await p.evaluate(`(()=>{
        CAMP.t=2000;campEchelons();
        const foe=units.filter(u=>u.team===1&&!u.dead&&u.type!=='vill');
        foe.forEach(u=>{u.dead=true});
        units=units.filter(u=>!u.dead);
        const rows=CAMP.M.status(CAMP.t);
        return {rows:rows.map(r=>({s:r.s,ok:r.ok})),check:CAMP.M.check(CAMP.t),
          pending:campPending('fra')}})()`);
      const row = r.rows.find(x => re.test(x.s));
      const won = Array.isArray(r.check) && r.check[0] === true;
      ok(`${hash} reaches a real win and its row agrees`, won && !!row && row.ok === true, { row, check: r.check });
      await ctx.close();
    }
  }
  {
    /* a commander's death must NOT end the battle while his echelons are still marching */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const alb=heroOf('fra');
      const pendingBefore=campPending('fra');
      alb.hp=1;damage(alb,9999,0,null);
      const early=CAMP.M.check(CAMP.t);
      CAMP.t=2000;campEchelons();
      const pendingAfter=campPending('fra');
      const alb2=heroOf('fra');
      if(alb2&&!alb2.dead){alb2.hp=1;damage(alb2,9999,0,null)}
      const late=CAMP.M.check(CAMP.t);
      return {pendingBefore,pendingAfter,early,late}})()`);
    ok('a commander death does not end the battle while echelons are pending',
      r.pendingBefore > 0 && r.early === null, r);
    ok('once the echelons have arrived, his death does end it',
      r.pendingAfter === 0 && Array.isArray(r.late) && r.late[0] === true, r);
    await ctx.close();
  }
  {
    /* echelons: they arrive, add to startN, never spawn on impassable ground, and spawn once */
    const { ctx, p } = await open(browser, '#camp=hyw1fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const before={n:units.filter(u=>u.team===0&&!u.dead).length,startN:CAMP.startN.fra,pending:campPending('fra')};
      CAMP.t=2000;campEchelons();
      const after={n:units.filter(u=>u.team===0&&!u.dead).length,startN:CAMP.startN.fra,pending:campPending('fra')};
      const bad=units.filter(u=>!u.dead&&!passable(Math.floor(u.x),Math.floor(u.y),u.team)).length;
      const n2=units.filter(u=>u.team===0&&!u.dead).length;campEchelons();
      const n3=units.filter(u=>u.team===0&&!u.dead).length;
      return {before,after,bad,n2,n3}})()`);
    ok('echelons arrive and add to the starting strength',
      r.after.n > r.before.n && r.after.startN > r.before.startN && r.after.pending === 0, r);
    ok('no echelon spawns on impassable ground', r.bad === 0, r.bad);
    ok('echelons spawn only once', r.n2 === r.n3, r);
    await ctx.close();
  }
  {
    /* Poitiers as France: the designed win is the CAPTURE, not the attrition grind. Verify the
       French player can take the Black Prince and that doing so wins the battle. */
    const { ctx, p } = await open(browser, '#camp=hyw2fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const pr=heroOf('eng');
      pr.x=20;pr.y=20;pr.path=null;pr.order={type:'idle'};
      for(const u of units)if(u!==pr&&u.team===pr.team&&dist2(u.x,u.y,20,20)<36){u.x+=10;u.y+=10}
      const mine=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill').slice(0,3);
      mine.forEach((u,i)=>{u.x=20+0.6*(i-1);u.y=20.4;u.path=null;u.order={type:'idle'}});
      pr.hp=pr.maxhp*0.4;
      const can=campCapture(pr);
      campDoCapture(pr);
      campCheck();
      return {can,captured:!!pr.captured,dead:!!pr.dead,over,title:endTitle.textContent}})()`);
    ok('France can capture the Black Prince at Poitiers', r.can === true && r.captured === true && !r.dead, r);
    ok('capturing the Black Prince wins Poitiers for France', r.over === true && r.title === 'Victory', r);
    await ctx.close();
  }
  {
    /* the nightfall row must follow the actual outcome, not just the clock: green on a nightfall
       win, and NOT green when an earlier defeat condition is the one that fires */
    for (const hash of ['#camp=hyw1eng', '#camp=hyw2eng']) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      const win = await p.evaluate(`(()=>{CAMP.t=holdFor(900);
        const row=CAMP.M.status(CAMP.t).find(x=>/nightfall/i.test(x.s));
        return {ok:row&&row.ok,check:CAMP.M.check(CAMP.t)}})()`);
      ok(`${hash} nightfall row is green on a nightfall win`, win.ok === true && win.check[0] === true, win);
      const lose = await p.evaluate(`(()=>{
        const eng=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill'&&!u.hero);
        eng.slice(0,Math.round(eng.length*0.9)).forEach(u=>{u.dead=true});
        units=units.filter(u=>!u.dead);
        for(const u of units)if(u.team===0&&!u.hero)u.mor=0.05;
        const row=CAMP.M.status(CAMP.t).find(x=>/nightfall/i.test(x.s));
        return {ok:row&&row.ok,check:CAMP.M.check(CAMP.t)}})()`);
      ok(`${hash} nightfall row is NOT green when the army is broken`, lose.ok === false, lose);
      await ctx.close();
    }
  }
  {
    /* the Crécy ridge trigger must match what the briefing promises */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    const r = await p.evaluate(`({brief:CAMP.M.eng.obj[0],need:CAMP.M.zones.ridge.need,
      zone:CAMP.M.ridge})`);
    ok('the Crécy briefing states the real ridge trigger',
      /12 soldiers/.test(r.brief) && /30 seconds/.test(r.brief) && r.need === 12, r);
    await ctx.close();
  }
  {
    /* heroDead must be a real boolean, not undefined, or rows render with no state */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`({alive:heroDead('eng'),aliveType:typeof heroDead('eng'),
      foeAlive:heroDead('fra'),foeType:typeof heroDead('fra')})`);
    ok('heroDead returns a boolean for a living commander', r.alive === false && r.aliveType === 'boolean', r);
    ok('heroDead returns a boolean for the enemy commander', r.foeAlive === false && r.foeType === 'boolean', r);
    await ctx.close();
  }

  console.log('\nAnnihilation and line of sight');
  {
    /* Killing every enemy on the field must win at once, even with echelons still marching.
       The pending-echelon rule exists so a repulsed vanguard does not end a battle the main body
       has not joined; it must not keep a battle alive after the player has wiped the host. The
       owner hit this on the phone: every Frenchman dead, and the battle ran on to the timer. */
    for (const hash of ['#camp=hyw1eng', '#camp=hyw2eng', '#camp=hyw3eng', '#camp=hyw4eng']) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      const r = await p.evaluate(`(()=>{
        units.filter(u=>u.team===1&&!u.dead).forEach(u=>{u.dead=true});
        units=units.filter(u=>!u.dead);
        const check=CAMP.M.check(CAMP.t);
        const rows=CAMP.M.status(CAMP.t);
        return {left:soldiersOf('fra').length,pending:campPending('fra'),broken:campBroken('fra'),
          check,green:rows.filter(x=>x.ok).map(x=>x.s)}})()`);
      ok(`${hash} annihilation wins with echelons still pending`,
        r.left === 0 && r.pending > 0 && r.broken === true &&
        Array.isArray(r.check) && r.check[0] === true && /destroyed to the last man/.test(r.check[1]), r);
      ok(`${hash} a wipe turns a terminal row green`, r.green.length > 0, r.green);
      await ctx.close();
    }
  }
  {
    /* A stale hold counter must not outrank a wipe. campKill() schedules an immediate campCheck()
       when a hero dies, and the hold counters are only cleared on the next campHoldTick(), so
       killing the last enemy could read a hold that was true a moment ago and lose a won battle.
       Every mission's check() must test the wipe before any hold-zone or timer defeat. */
    for (const hash of ['#camp=hyw1eng', '#camp=hyw2eng', '#camp=hyw3eng', '#camp=hyw4eng']) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      const r = await p.evaluate(`(()=>{
        /* every hold the mission knows about, set as if the enemy had just satisfied it */
        CAMP.hold=CAMP.hold||{};
        for(const k of Object.keys(CAMP.M.zones||{}))CAMP.hold[k]=999;
        /* and the player's own army mauled enough that a loss-gated hold defeat is eligible:
           without this the defeat branch is unreachable and the test proves nothing */
        const mine=units.filter(u=>u.team===0&&!u.dead&&!u.hero);
        mine.slice(0,Math.ceil(mine.length*0.6)).forEach(u=>{u.dead=true});
        units.filter(u=>u.team===1&&!u.dead).forEach(u=>{u.dead=true});
        units=units.filter(u=>!u.dead);
        const check=CAMP.M.check(CAMP.t);
        return {left:soldiersOf('fra').length,holds:Object.keys(CAMP.hold).length,
          myLoss:+campLossPct('eng').toFixed(2),check}})()`);
      ok(`${hash} a stale hold does not beat annihilation`,
        r.left === 0 && r.myLoss >= 0.4 && Array.isArray(r.check) && r.check[0] === true, r);
      await ctx.close();
    }
  }
  {
    /* A unit must see at least as far as it can shoot, or archers loose arrows into the dark.
       The fixed SIGHT table (archer 6) was shorter than a Castle Age longbow's reach, and the
       siege engines were skipped outright: the bombard's table entry is 7 against a range of 11,
       so it shelled men standing in fog (user, 2026-10-21). Formigny is the mission with guns. */
    for (const hash of ['#camp=hyw1eng', '#camp=hyw3eng', '#camp=hyw4fra']) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      const r = await p.evaluate(`(()=>{
        const out=[];
        for(const u of units){if(u.dead||u.team!==0)continue;
          const D=DEFS[u.type];if(!D.ranged)continue;
          out.push({type:u.type,rng:+urng(u).toFixed(2),sight:+sightOf(u).toFixed(2)})}
        return {n:out.length,bad:out.filter(x=>x.sight<x.rng),guns:out.filter(x=>x.type==='cannon')}})()`);
      ok(`${hash} every ranged unit sees as far as it shoots`, r.n > 0 && r.bad.length === 0, r);
      if (hash.endsWith('fra')) ok(`${hash} the bombards see their own range`, r.guns.length === 2 && r.guns.every(g => g.sight >= g.rng), r.guns);
      await ctx.close();
    }
  }
  {
    /* The scouting hint used to fire for every mission, so an English player at Crecy was told
       to send out hobelars he had never been given. Missions 1 and 2 now field light horse on
       both sides; the hint must appear only where the player actually has them. */
    for (const [m, s] of [[1, 'eng'], [1, 'fra'], [2, 'eng'], [2, 'fra'], [3, 'eng'], [3, 'fra']]) {
      const { ctx, p } = await open(browser, `#camp=hyw${m}${s}`);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{
        const mine=units.filter(u=>u.team===0&&!u.dead&&u.type==='hob').length;
        const hinted=H.list.some(h=>/hobelars/i.test(h.t));
        return {mine,hinted}})()`);
      ok(`M${m} ${s}: the hobelar hint appears only when the player has hobelars`,
        r.hinted === (r.mine > 0), r);
      await ctx.close();
    }
  }
  {
    /* Only commanders get a name drawn on the map. Crecy names its eighteen Genoese crossbowmen
       (for the panel and the rout toast), and labelling every one of them buried the field under
       the same words. */
    for (const hash of ['#camp=hyw1eng', '#camp=hyw2eng', '#camp=hyw3eng', '#camp=1sco']) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
      /* Capture what the renderer actually draws. Comparing campLabeled() against itself proves
         nothing: labelled and plain partition the same list, so the old assertion was a tautology
         and would have passed even if drawCampLabels() labelled every unit. */
      const r = await p.evaluate(`(()=>{
        const named=units.filter(u=>!u.dead&&u.name);
        const drawn=[];
        const of=ctx.fillText.bind(ctx);
        ctx.fillText=(s,x,y)=>{drawn.push(String(s));return of(s,x,y)};
        try{drawCampLabels()}finally{ctx.fillText=of}
        const uniq=[...new Set(drawn)];
        /* the renderer also names buildings and culls off-screen units, so the property to test is
           not "drawn === labelled" but "nothing unlabelled is ever drawn" */
        const plainNames=[...new Set(named.filter(u=>!campLabeled(u)).map(u=>u.name))];
        const leaked=uniq.filter(n=>plainNames.includes(n));
        const commanders=[...new Set(named.filter(campLabeled).map(u=>u.name))];
        return {named:named.length,labelled:commanders.length,plain:plainNames.length,
          drawn:uniq.length,drawnNames:uniq.slice(0,10),leaked,
          drewCommander:uniq.some(n=>commanders.includes(n))}})()`);
      ok(`${hash} draws a label only for commanders`,
        r.labelled > 0 && r.leaked.length === 0 && r.drewCommander === true, r);
      /* Crecy is the case that was wrong: 18 Genoese are named but must not be labelled */
      if (hash === '#camp=hyw1eng') {
        ok('Crecy does not label its Genoese crossbowmen',
          r.plain === 1 && !r.drawnNames.some(n => /Genoese/i.test(n)), r);
      }
      await ctx.close();
    }
  }

  console.log('\nCommander recovery');
  {
    /* Named commanders recover slowly between fights; ordinary soldiers never do. A hero is a
       defeat condition, so this is what lets a player pull him out of the line and bring him
       back. It must stop while he is fighting, and it must not run past his maximum. */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const out={};
      const hero=heroOf('eng'), foeHero=heroOf('fra');
      const leader=units.find(u=>u.leader&&u.team===0);
      const plain=units.find(u=>u.team===0&&u.type==='swords'&&!u.hero&&!u.leader);
      const run=n=>{for(let k=0;k<n;k++){time+=0.05;update(0.05)}};
      hero.hp=hero.maxhp*0.5; hero.engaged=time;
      const a0=hero.hp; for(let k=0;k<200;k++){time+=0.05;hero.engaged=time;update(0.05)}
      out.inCombat=hero.hp>a0;
      hero.hp=hero.maxhp*0.5; hero.engaged=time-30;
      const b0=hero.hp; run(200);
      out.hero=hero.hp>b0;
      leader.hp=leader.maxhp*0.5; leader.engaged=time-30;
      const c0=leader.hp; run(200);
      out.leader=leader.hp>c0;
      foeHero.hp=foeHero.maxhp*0.5; foeHero.engaged=time-30;
      const d0=foeHero.hp; run(200);
      out.aiHero=foeHero.hp>d0;
      plain.hp=plain.maxhp*0.5; plain.engaged=time-30;
      const e0=plain.hp; run(200);
      out.plain=plain.hp>e0;
      hero.hp=hero.maxhp-1; hero.engaged=time-30; run(200);
      out.capped=hero.hp<=hero.maxhp;
      hero.hp=hero.maxhp*0.5; hero.engaged=time-30; selection=[hero]; refreshPanel(true);
      out.marked=!!document.querySelector('.preg');
      hero.engaged=time; refreshPanel(true);
      out.markedInCombat=!!document.querySelector('.preg');
      return out})()`);
    ok('a commander recovers out of combat', r.hero === true, r);
    ok('a sub-commander recovers too', r.leader === true, r);
    ok('the enemy commander recovers too', r.aiHero === true, r);
    ok('recovery stops while fighting', r.inCombat === false, r);
    ok('ordinary soldiers never recover', r.plain === false, r);
    ok('recovery never passes the maximum', r.capped === true, r);
    ok('the panel marks a recovering commander', r.marked === true && r.markedInCombat === false, r);
    await ctx.close();
  }

  console.log('\nUnit voices');
  {
    /* The player's own civ must speak its own language. campBegin() loaded only the English and
       Scots banks, so a French campaign player heard Middle English: voice() tries
       <base>_<voice>_<set> and falls back to the English clip when the bank was never loaded.
       The bank is named for the civ's VOICE key (France is civ 'fra' but speaks 'fr'). */
    for (const [hash, label, want] of [
      ['#camp=hyw1fra', 'France', 'soldier_fr_select'],
      ['#camp=hyw1eng', 'England', 'soldier_select'],
      ['#camp=1sco', 'Scotland', 'soldier_sco_select'],
    ]) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()');
      await p.waitForTimeout(3000);   /* the bank is a script tag: it has to load and decode */
      const r = await p.evaluate(`(()=>{
        const played=[];const orig=window.playS;
        window.playS=function(k,...a){played.push(k);return orig.call(this,k,...a)};
        const u=units.find(x=>x.team===0&&x.type==='swords');
        voiceT=0;voice('select',u);
        window.playS=orig;
        return {vk:civ(0,'voice'),played,loaded:!!BANK[played[0]]}})()`);
      ok(`${label} speaks its own language`, r.played[0] === want && r.loaded === true, r);
      await ctx.close();
    }
  }

  console.log('\nFormigny and the bombard');
  {
    /* The fourth battle: both sides load, both bombards are on the field, and the guns are the
       French win condition. The guns must be able to reach the English line, or the mission
       quietly becomes a plain melee (they started 21 tiles off with range 8 and never fired). */
    for (const s of ['eng', 'fra']) {
      const { ctx, p, errs } = await open(browser, `#camp=hyw4${s}`);
      const b = await p.evaluate(`({name:bfName.textContent,date:bfDate.textContent,
        obj:[...bfObj.children].length,opt:[...bfOpt.children].length})`);
      ok(`Formigny ${s} briefing`, b.name === 'Formigny' && /1450/.test(b.date) && b.obj >= 4 && b.opt >= 3, b);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{
        const guns=CAMP.guns||[];
        const line=units.filter(u=>u.nat==='eng'&&u.type==='swords');
        const near=Math.min(...line.map(u=>Math.hypot(u.x-guns[0].x,u.y-guns[0].y)));
        return {n:guns.length,type:guns[0]&&guns[0].type,rng:guns[0]&&urng(guns[0]),
          nearest:+near.toFixed(1),started,mine:units.filter(u=>u.team===0&&!u.dead).length}})()`);
      ok(`Formigny ${s} fields two bombards`, r.n === 2 && r.type === 'cannon', r);
      ok(`Formigny ${s} starts`, r.started === true && r.mine > 40, r);
      ok(`Formigny ${s} has no page errors`, errs.length === 0, errs.slice(0, 3));
      await ctx.close();
    }
    /* the guns outrange a longbow, and can reach the ridge once they come up */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const g=CAMP.guns[0];
      const line=units.filter(u=>u.nat==='eng'&&u.type==='swords');
      const at=u=>Math.min(...line.map(x=>Math.hypot(x.x-P(u,39)[0],x.y-P(u,39)[1])));
      return {rng:urng(g),bow:urng(units.find(u=>u.nat==='eng'&&u.type==='archer')),
        atStart:+at(20).toFixed(1),atStop:+at(2).toFixed(1)}})()`);
    ok('the bombard outranges the longbow', r.rng > r.bow, r);
    ok('the bombard can reach the ridge from where it unlimbers', r.atStop <= r.rng, r);
    await ctx.close();
  }
  {
    /* a bombard is a siege engine: it is not a villager, it does not brace, and it dies with its crew */
    const { ctx, p } = await open(browser, '#camp=hyw4fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const g=CAMP.guns[0];
      return {engine:isEngine(g),ranged:!!DEFS.cannon.ranged,siege:!!DEFS.cannon.siege,
        minRng:DEFS.cannon.minRng,spd:DEFS.cannon.spd}})()`);
    ok('the bombard is a siege engine with a minimum range', r.engine && r.ranged && r.siege && r.minRng > 0, r);
    await ctx.close();
  }
  {
    /* the bombard's ball is not stopped by the first man: it ploughs down the lane of the shot and
       bursts at the end, so a gun firing into a formed body hurts several men, not one */
    const { ctx, p } = await open(browser, '#camp=hyw4fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const g=CAMP.guns[0],line=[];
      for(let i=0;i<5;i++){const u=mkUnit(1,'swords',g.x+2+i*1.2,g.y);u.hp=u.maxhp=400;line.push(u)}
      const before=line.map(u=>u.hp);
      spawnCannon(g,g.x+9,g.y);
      const a=arrows[arrows.length-1];
      for(let i=0;i<200&&!a.dead;i++)updCannon(a,1/30);
      return {n:line.filter((u,i)=>u.hp<before[i]).length,hp:line.map((u,i)=>+(before[i]-u.hp).toFixed(1)),
        kind:a.kind,R:a.R,lane:a.lane}})()`);
    ok('the bombard ball passes through a line of men', r.n >= 3, r);
    ok('the bombard has a wide burst', r.R >= 1.5, r);
    await ctx.close();
  }

  console.log('\nFormigny: the brook meadow and the missing stakes');
  {
    /* The English were taken on the march and had no time to plant stakes, so the mission must
       not offer them. The mud is the brook meadow at their back, not the French approach. */
    for (const s of ['eng', 'fra']) {
      const { ctx, p } = await open(browser, `#camp=hyw4${s}`);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{
        const mud=[];for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)if(tiles[y*MAP+x]===6)mud.push([x,y]);
        const inMud=units.filter(u=>!u.dead&&tiles[Math.floor(u.y)*MAP+Math.floor(u.x)]===6).length;
        const palisades=buildings.filter(b=>b.type==='palisade').length;
        return {mud:mud.length,allRear:mud.every(([x,y])=>x-y<-37),inMud,palisades,
          flagMud:!!CAMP.M.mud,flagFatigue:!!CAMP.M.fatigue,flagStakes:!!CAMP.M.stakes,
          stakes:CAMP.stakes,safeMud:tiles[Math.floor(CAMP.M.safe.eng[1])*MAP+Math.floor(CAMP.M.safe.eng[0])]===6,
          rearMud:tiles[Math.floor(CAMP.M.rear.eng[1])*MAP+Math.floor(CAMP.M.rear.eng[0])]===6}})()`);
      ok(`Formigny ${s} has mud in the brook meadow`, r.mud > 50 && r.allRear, r);
      ok(`Formigny ${s} starts nobody in the mud`, r.inMud === 0, r);
      ok(`Formigny ${s} turns on the mud mechanic but not fatigue`, r.flagMud && !r.flagFatigue, r);
      ok(`Formigny ${s} offers no stakes`, !r.flagStakes && r.stakes === 0 && r.palisades === 0, r);
      ok(`Formigny ${s} keeps the AI's safe and rear points on firm ground`, !r.safeMud && !r.rearMud, r);
      await ctx.close();
    }
    /* the mud costs speed and order, and the ridge is unchanged */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const mud=[];for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)if(tiles[y*MAP+x]===6)mud.push([x,y]);
      const [mx,my]=mud[Math.floor(mud.length/2)];
      const g=CAMP.M.ground(mx+0.5,my+0.5);
      const ridge=CAMP.M.ground(...P(-14,50));
      const body=units.filter(u=>u.team===0&&u.type==='swords').slice(0,3);
      body.forEach((u,i)=>{u.x=mx+0.5+(i%2)*0.4;u.y=my+0.5+Math.floor(i/2)*0.4});
      campCongestion();
      const cong=body.map(u=>u.cong);
      /* the lone man is measured on his own: the three above are moved well clear first, or he
         would have them inside the two-tile congestion radius and the check would prove nothing */
      body.forEach(u=>{u.x=1.5;u.y=1.5});
      const lone=units.filter(u=>u.team===0&&u.type==='swords')[3];
      lone.x=mx+0.5;lone.y=my+0.5;campCongestion();
      return {taken:g&&g.taken,heavy:slowAt(mx+0.5,my+0.5,'swords'),light:slowAt(mx+0.5,my+0.5,'archer'),
        ridgeRng:ridge&&ridge.rng,ridgeTaken:ridge&&ridge.taken,cong,loneCong:lone.cong}})()`);
    ok('mud costs heavy foot 45% of its speed', Math.abs(r.heavy - 0.55) < 1e-9, r.heavy);
    ok('mud costs light foot 28% of its speed', Math.abs(r.light - 0.72) < 1e-9, r.light);
    ok('mud disorders the men standing in it', r.taken === 1.1, r.taken);
    ok('a formed body in the mud is congested', r.cong.every(c => c === 1), r.cong);
    ok('a lone man in the mud is not congested', r.loneCong === 0, r.loneCong);
    ok('the ridge still gives the bows their range and cover', r.ridgeRng === 1.5 && r.ridgeTaken === 0.65, r);
    await ctx.close();
  }
  {
    /* formSlots read tiles[j*MAP+i] with i=floor(wy), j=floor(wx) — the axes swapped, so it tested
       the mirrored tile. Agincourt's mud is nearly symmetric about the diagonal and hid it; the
       brook meadow is not, so a block ordered into it must widen here. */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const gap=a=>Math.min(...a.flatMap((q,i)=>a.slice(i+1).map(c=>Math.hypot(q[0]-c[0],q[1]-c[1]))));
      const mud=[];for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)if(tiles[y*MAP+x]===6)mud.push([x,y]);
      const [mx,my]=mud[Math.floor(mud.length/2)];
      formMode='box';
      const body=units.filter(u=>u.team===0&&u.type==='swords').slice(0,9);
      const wet=formSlots(body,mx+0.5,my+0.5), firm=formSlots(body,10,10);
      return {mirrorIsMud:tiles[mx*MAP+my]===6,hereIsMud:onMud(mx+0.5,my+0.5),
        wetGap:+gap(wet).toFixed(2),firmGap:+gap(firm).toFixed(2)}})()`);
    ok('the brook meadow is not symmetric about the diagonal', r.hereIsMud && !r.mirrorIsMud, r);
    ok('a block ordered into the brook mud widens', r.wetGap > r.firmGap, r);
    await ctx.close();
  }
  {
    /* the brief must say the stakes were never planted, and no hint may offer them */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    const brief = await p.evaluate('bfText.innerText');
    ok('the English brief says there was no time to plant stakes', /no time to plant/i.test(brief), brief.slice(0, 120));
    const hints = await p.evaluate(`JSON.stringify((CAMP.M.hints.eng||[]).map(h=>h.t))`);
    ok('no Formigny hint offers stakes', !/stake/i.test(hints), hints);
    await ctx.close();
  }
  {
    /* the spike zone must follow the guns: it used to stay on their starting ground, twelve
       tiles behind where they unlimber, so the English could stand on the guns and never spike */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const g=CAMP.guns[0];
      const before=Math.hypot(CAMP.M.gunZone[0]-g.x,CAMP.M.gunZone[1]-g.y);
      g.x=P(2,39)[0];g.y=P(2,39)[1];
      /* the coach marks pause campTick(), so drive the mission's own tick */
      CAMP.M.tick(200);
      const after=Math.hypot(CAMP.M.gunZone[0]-g.x,CAMP.M.gunZone[1]-g.y);
      return {before:+before.toFixed(1),after:+after.toFixed(1)}})()`);
    ok('the spike zone tracks the guns once they move', r.after < 1, r);
    await ctx.close();
  }
  {
    /* Both guns must be spikeable. CAMP.done.spiked was a single battle-wide flag, so the second
       bombard could only ever be destroyed in combat and "spike both guns" was unreachable. */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const guns=CAMP.guns.slice();
      const eng=units.filter(u=>u.team===0&&!u.dead&&u.type==='swords').slice(0,6);
      const put=g=>eng.forEach((u,i)=>{u.x=g.x+(i%3)*0.3;u.y=g.y+Math.floor(i/3)*0.3});
      put(guns[0]);CAMP.hold.gun=6;CAMP.M.tick(200);
      const first={dead:!!guns[0].dead,spiked:!!guns[0].spiked,hold:CAMP.hold.gun};
      put(guns[1]);CAMP.hold.gun=6;CAMP.M.tick(201);
      const second={dead:!!guns[1].dead,spiked:!!guns[1].spiked};
      return {first,second,alive:guns.filter(g=>!g.dead).length}})()`);
    ok('the first bombard can be spiked', r.first.dead && r.first.spiked, r.first);
    ok('spiking one gun resets the hold for the next', r.first.hold === 0, r.first);
    ok('the second bombard can be spiked too', r.second.dead && r.second.spiked, r.second);
    ok('spiking both guns clears the objective', r.alive === 0, r.alive);
    await ctx.close();
  }
  {
    /* "Spike both guns" is the optional objective for taking the guns intact. Shooting them to
       pieces is the primary objective, so a combat kill must not tick the optional row. */
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const row=()=>CAMP.M.optional(CAMP.t).find(o=>/Spike both guns/.test(o.s));
      const before=row().ok;
      CAMP.guns.forEach(g=>{g.hp=0;kill(g)});
      const shot=row().ok;
      return {before,shot,alive:CAMP.guns.filter(g=>!g.dead).length,
        spiked:CAMP.guns.filter(g=>g.spiked).length}})()`);
    ok('the spike objective starts unmet', r.before === false, r);
    ok('shooting both guns does not satisfy the spike objective', r.shot === false, r);
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=hyw4eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      CAMP.guns.forEach(g=>{g.spiked=true;g.hp=0;kill(g)});
      return {ok:CAMP.M.optional(CAMP.t).find(o=>/Spike both guns/.test(o.s)).ok}})()`);
    ok('spiking both guns does satisfy the spike objective', r.ok === true, r);
    await ctx.close();
  }

  console.log('\nFormations and stances');
  {
    /* AoE-style formations: a square and a line, oriented to the march, melee to the front.
       Mud breaks the formation up rather than letting a tight block walk through it. */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const gap=a=>Math.min(...a.flatMap((q,i)=>a.slice(i+1).map(c=>Math.hypot(q[0]-c[0],q[1]-c[1]))));
      const box=formOffsets(12,'box',1,0,1.5), line=formOffsets(12,'line',1,0,1.5);
      const mud=[];for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)if(tiles[y*MAP+x]===6)mud.push([x,y]);
      const [mx,my]=mud[Math.floor(mud.length/2)];
      formMode='box';
      const body=units.filter(u=>u.team===0&&u.type==='swords').slice(0,9);
      const firm=formSlots(body,10,10), wet=formSlots(body,mx+0.5,my+0.5);
      body.forEach((u,i)=>{u.x=mx+0.5+(i%3)*1.5;u.y=my+0.5+Math.floor(i/3)*1.5});
      campTick();
      return {boxN:box.length,boxCols:new Set(box.map(o=>Math.round(o[1]/1.5))).size,
        boxGap:+gap(box).toFixed(2),lineRows:new Set(line.map(o=>Math.round(o[0]/1.5))).size,
        rankSwords:rank({type:'swords'}),rankArcher:rank({type:'archer'}),
        firmGap:+gap(firm).toFixed(2),mudGap:+gap(wet).toFixed(2),
        congested:body.filter(u=>u.cong).length,n:body.length}})()`);
    ok('a square formation is a square', r.boxN === 12 && r.boxCols === 4 && r.boxGap === 1.5, r);
    ok('a line formation is wider than it is deep', r.lineRows === 2, r);
    ok('melee take the front rank, archers the rear', r.rankSwords < r.rankArcher, r);
    ok('mud breaks the formation up', r.mudGap > r.firmGap, r);
    ok('a formed body in mud is congested', r.congested === r.n, r);
    await ctx.close();
  }
  {
    /* Stances are presets over leash/hold: aggressive chases, defensive holds its post. */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const mk=st=>{
        const u=units.find(x=>x.team===0&&x.type==='swords'&&!x.dead);
        u.x=20;u.y=20;u.order={type:'idle'};u.path=null;
        const e=units.find(x=>x.team===1&&!x.dead&&x.type!=='vill');
        e.x=28;e.y=20;
        setStance([u],st);
        damage(u,1,1,e);
        return {stance:u.stance,leash:u.leash,engaged:u.order.type==='attack'&&!!u.order.auto}};
      return {def:mk('def'),agg:mk('agg'),stand:mk('stand')}})()`);
    ok('defensive holds its post against a distant foe', r.def.stance === 'def' && r.def.engaged === false, r.def);
    ok('aggressive chases a distant foe', r.agg.stance === 'agg' && r.agg.leash === 12 && r.agg.engaged === true, r.agg);
    ok('stand ground never engages a distant foe', r.stand.stance === 'stand' && r.stand.engaged === false, r.stand);
    await ctx.close();
  }
  {
    /* The panel carries all three stances and the formation in its one row, and they work on a
       whole selection. A soldier has no name and no command row, so the whole panel is one line. */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const mil=units.filter(u=>u.team===0&&u.type==='swords').slice(0,10);
      selection=mil;refreshPanel(true);
      const btns=[...document.querySelectorAll('.pseg button')].map(b=>b.dataset.st||'form');
      const panelH=Math.round(document.getElementById('panel').getBoundingClientRect().height);
      const cellH=Math.round(document.querySelector('.pseg button').getBoundingClientRect().height);
      const rowH=Math.round(document.querySelector('.prow').getBoundingClientRect().height);
      const hasCmdRow=!!document.querySelector('.pcmdrow');
      /* a group keeps a name ("10 units"); a single soldier does not */
      const groupName=!!document.querySelector('.pname');
      selection=[mil[0]];refreshPanel(true);
      const oneName=!!document.querySelector('.pname');
      const oneBar=!!document.querySelector('.php.inline');
      const oneH=Math.round(document.getElementById('panel').getBoundingClientRect().height);
      selection=mil;refreshPanel(true);
      document.querySelector('.pseg button[data-st="agg"]').click();
      const agg=stanceOf(mil);
      document.querySelector('.pseg button[data-fm]').click();
      const fm=formMode;
      return {btns,agg,fm,panelH,cellH,rowH,groupName,oneName,oneBar,oneH,hasCmdRow,
        allAgg:mil.every(u=>u.stance==='agg'),
        oldRow:!!document.querySelector('.pstrow')}})()`);
    ok('the panel offers all three stances and a formation',
      r.btns.includes('agg') && r.btns.includes('def') && r.btns.includes('stand') && r.btns.includes('form'), r.btns);
    ok('a stance tap applies to the whole selection', r.agg === 'agg' && r.allAgg === true, r);
    ok('the formation button cycles', r.fm !== 'loose', r.fm);
    ok('the stance controls sit in the panel row', r.oldRow === false && r.rowH <= 24, r);
    /* a soldier carries no name: the icon says what he is (owner, 2026-10-21) */
    ok('a single soldier has no name in the panel', r.oneName === false, r);
    ok('a group still says how many', r.groupName === true, r);
    ok('the health bar is inline, not a row of its own', r.oneBar === true, r);
    ok('a soldier with no commands is a single row', r.hasCmdRow === false && r.panelH <= 36, r);
    ok('one soldier is a single 31px row', r.oneH <= 36, r);
    await ctx.close();
  }
  {
    /* Stakes go between the archer and the enemy, not always east. */
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      const a=units.find(u=>u.team===0&&u.type==='archer');
      const foe=units.find(u=>u.team===1&&!u.dead);
      a.x=30;a.y=30;foe.x=24;foe.y=30;
      const before=buildings.filter(x=>x.type==='palisade'&&x.team===0&&!x.dead).length;
      selection=[a];campStakes();
      const st=buildings.filter(x=>x.type==='palisade'&&x.team===0&&!x.dead);
      const near=st.filter(x=>Math.hypot(x.cx-a.x,x.cy-a.y)<2.5);
      return {planted:st.length-before,west:near.filter(x=>x.cx<a.x).length,east:near.filter(x=>x.cx>a.x).length}})()`);
    ok('stakes are planted toward the enemy, not always east',
      r.planted > 0 && r.west > 0 && r.east === 0, r);
    await ctx.close();
  }

  console.log('\nPhase ordering and scripted orders');
  {
    /* The missions do not call their phases in numeric order, and the old guard dropped any
       block whose number was lower than one that had already fired. Each phase must fire once,
       and its scripted order must actually reach the units. */
    /* France must be the AI (team 1) for its scripted orders to run */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      CAMP.t=600;CAMP.M.tick(600);
      const tgt=P(-12,40),a=tagged('frN');
      const ordered=a.filter(u=>u.order.type==='amove'&&Math.hypot(u.order.x-tgt[0],u.order.y-tgt[1])<3).length;
      return {ph4:!!CAMP.done.ph4,phase:CAMP.phase,ordered,n:a.length}})()`);
    ok('Crécy phase 4 fires at 600 s', r.ph4 === true && r.phase >= 4, r);
    ok('the men-at-arms get their scripted attack order', r.ordered > 0, r);
    await ctx.close();
  }
  {
    const { ctx, p } = await open(browser, '#camp=hyw3eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      /* the centre arrives as an echelon at 240 s, so it must be on the field first */
      CAMP.t=420;campEchelons();CAMP.M.tick(420);
      const t1=P(-4,38),t2=P(-4,62),a=tagged('center');
      const ordered=a.filter(u=>u.order.type==='amove'&&
        (Math.hypot(u.order.x-t1[0],u.order.y-t1[1])<3||Math.hypot(u.order.x-t2[0],u.order.y-t2[1])<3)).length;
      return {ph4:!!CAMP.done.ph4,ordered,n:a.length}})()`);
    ok('Agincourt phase 4 fires at 420 s', r.ph4 === true, r);
    ok('the centre is ordered into the mud', r.ordered > 0, r);
    await ctx.close();
  }
  {
    /* a phase must not re-fire: the waves would spawn forever */
    const { ctx, p } = await open(browser, '#camp=hyw1fra');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{const a=campPhase(1,'x'),b=campPhase(1,'x');
      return {first:a,second:b}})()`);
    ok('a phase fires exactly once', r.first === true && r.second === false, r);
    await ctx.close();
  }
  {
    /* Poitiers: a rout is a legitimate win, so the capture row must not stay red on one */
    const { ctx, p } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      CAMP.t=600;campEchelons();
      const fra=units.filter(u=>u.nat==='fra'&&!u.dead&&u.type!=='vill'&&!u.hero);
      fra.slice(0,Math.round(fra.length*0.85)).forEach(u=>{u.dead=true});
      units=units.filter(u=>!u.dead);
      const check=CAMP.M.check(CAMP.t);
      const row=CAMP.M.status(CAMP.t).find(x=>/King John II/i.test(x.s));
      return {check,row:row&&{s:row.s,ok:row.ok},broken:campBroken('fra')}})()`);
    ok('a rout win turns the Poitiers capture row green',
      Array.isArray(r.check) && r.check[0] === true && r.broken === true && r.row.ok === true, r);
    await ctx.close();
  }
  {
    /* Defeat checks take priority over win checks, so a terminal row must not go green on the
       same frame the player's own army breaks. This is the case the previous pass missed. */
    const { ctx, p } = await open(browser, '#camp=hyw2eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      CAMP.t=600;campEchelons();
      const king=heroOf('fra'),prince=heroOf('eng');
      /* the King is capturable, but the English army is destroyed in the same instant */
      const eng=soldiersOf('eng'),keep=[prince,...eng.filter(u=>!u.hero).slice(0,4)];
      for(const u of eng)if(!keep.includes(u))u.dead=true;
      units=units.filter(u=>!u.dead);
      const attackers=keep.filter(u=>!u.hero).slice(0,3);
      king.hp=king.maxhp*0.4;
      attackers.forEach((u,i)=>{u.x=king.x+(i-1)*0.5;u.y=king.y+0.4});
      for(const u of soldiersOf('fra'))u.mor=0.1;
      const capturable=campCapture(king);
      if(capturable)campDoCapture(king);
      const check=CAMP.M.check(CAMP.t);
      const rows=CAMP.M.status(CAMP.t);
      return {capturable,check,green:rows.filter(x=>x.ok).map(x=>x.s)}})()`);
    ok('a capturable King does not turn a row green when the army breaks',
      r.capturable === true && Array.isArray(r.check) && r.check[0] === false && r.green.length === 0, r);
    await ctx.close();
  }
  {
    /* the same rule for the other two missions' terminal rows */
    for (const [hash, re] of [['#camp=hyw1eng', /Break the French army/], ['#camp=hyw3eng', /Rout the French/]]) {
      /* a win: every echelon has arrived and the enemy host is gone */
      {
        const { ctx, p } = await open(browser, hash);
        await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
        const r = await p.evaluate(`(()=>{
          CAMP.t=2000;campEchelons();
          const foe=units.filter(u=>u.team===1&&!u.dead&&u.type!=='vill');
          foe.forEach(u=>{u.dead=true});
          units=units.filter(u=>!u.dead);
          const won=CAMP.M.check(CAMP.t);
          const row=CAMP.M.status(CAMP.t).find(x=>${re}.test(x.s));
          return {won,row:row&&row.ok}})()`);
        ok(`${hash} terminal row is green on a win`, Array.isArray(r.won) && r.won[0] === true && r.row === true, r);
        await ctx.close();
      }
      /* a defeat: the player's own army breaks while the enemy is still on the field */
      {
        const { ctx, p } = await open(browser, hash);
        await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
        const r = await p.evaluate(`(()=>{
          CAMP.t=2000;campEchelons();
          const mine=soldiersOf('eng').filter(u=>!u.hero);
          mine.slice(0,Math.round(mine.length*0.9)).forEach(u=>{u.dead=true});
          units=units.filter(u=>!u.dead);
          const lost=CAMP.M.check(CAMP.t);
          const row=CAMP.M.status(CAMP.t).find(x=>${re}.test(x.s));
          return {lost,row:row&&row.ok}})()`);
        ok(`${hash} terminal row is NOT green on a defeat`, Array.isArray(r.lost) && r.lost[0] === false && r.row === false, r);
        await ctx.close();
      }
    }
  }
  {
    /* Crécy as England was the only English side without the campBroken defeat rule, so an army
       cut down to a fifth of its men could keep "fighting" while its morale had not ticked down.
       Keep the King and the Prince alive and destroy the army: it must be a defeat. */
    const { ctx, p } = await open(browser, '#camp=hyw1eng');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    const r = await p.evaluate(`(()=>{
      CAMP.t=600;campEchelons();
      const keep=[heroOf('eng'),tagged('prince')[0]].filter(Boolean);
      const mine=soldiersOf('eng').filter(u=>!keep.includes(u));
      mine.slice(0,Math.round(mine.length*0.95)).forEach(u=>{u.dead=true});
      units=units.filter(u=>!u.dead);
      const check=CAMP.M.check(CAMP.t);
      const row=CAMP.M.status(CAMP.t).find(x=>/Break the French army/.test(x.s));
      return {left:soldiersOf('eng').length,heroAlive:!heroDead('eng'),princeAlive:!!(tagged('prince')[0]),
        broken:campBroken('eng'),check,row:row&&row.ok}})()`);
    ok('a destroyed English army is a defeat at Crécy even with both commanders alive',
      r.heroAlive === true && r.princeAlive === true && r.broken === true &&
      Array.isArray(r.check) && r.check[0] === false && r.row === false, r);
    await ctx.close();
  }
  {
    /* the longer held-archer sight is a HYW behaviour; Scotland keeps the range it was tuned with */
    /* Falkirk: the player is England, so the held Scottish archers are the AI's */
    const scot = await open(browser, '#camp=2eng');
    await scot.p.evaluate('PE_CAMP.begin()'); await scot.p.waitForTimeout(200);
    const s = await scot.p.evaluate(`(()=>{const a=units.filter(u=>u.team===1&&u.type==='archer'&&u.hold);
      return {n:a.length,acq:a[0]&&a[0].acq,holdAcq:!!(CAMP.M&&CAMP.M.holdAcq)}})()`);
    ok('the Scottish campaign keeps the flat 5.8 acquisition range',
      s.n > 0 && s.acq === 5.8 && s.holdAcq === false, s);
    await scot.ctx.close();
    const hyw = await open(browser, '#camp=hyw1eng');
    await hyw.p.evaluate('PE_CAMP.begin()'); await hyw.p.waitForTimeout(200);
    const h = await hyw.p.evaluate(`(()=>{const a=units.filter(u=>u.team===1&&u.type==='archer'&&u.hold);
      return {n:a.length,acq:a[0]&&a[0].acq,holdAcq:!!CAMP.M.holdAcq}})()`);
    ok('the HYW missions opt in to the longer held-archer range',
      h.holdAcq === true && h.n > 0 && h.acq > 5.8, h);
    await hyw.ctx.close();
  }
  {
    /* portrait: the coach caption used to collapse to 32 px and swallow map taps */
    /* 390x844 is the common phone; 320x568 is the smallest one still supported, where the
       objective list is tall enough to reach the caption if it is not capped */
    for (const [w, h] of [[390, 844], [320, 568]]) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: true, isMobile: true });
      await ctx.route(/^https?:\/\/[^/]*(\.workers\.dev|medieval-ages-(stats|play))/i, r => r.abort());   // never reach the production Workers (tests/pw_common.py)
      const p = await ctx.newPage();
      await p.addInitScript(STUB);
      await p.goto(URL + '#camp=hyw1eng');
      await p.waitForTimeout(1200);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{const b=hintCap.getBoundingClientRect(),o=objBox.getBoundingClientRect();
        return {w:Math.round(b.width),h:Math.round(b.height),shown:getComputedStyle(hint).display!=='none',
          capTop:Math.round(b.top),objBottom:Math.round(o.bottom),overlap:b.top<o.bottom}})()`);
      ok(`the coach caption is readable at ${w}x${h}`, r.shown && r.w > 200, r);
      ok(`the coach caption clears the objectives at ${w}x${h}`, r.overlap === false, r);
      await ctx.close();
    }
  }

  console.log('\nHills and high ground');
  {
    /* Owner, 2026-10-27: "add hills to my game ... if you have the high ground you inflict more
       damage". Skirmish generates its own drumlins and each mission opts in. These checks are the
       contract: a hill is never a cliff to walk off, never in the water, never under a town
       centre, never a pad a building straddles, and the height is paid for once and not twice. */
    const { ctx, p, errs } = await open(browser, '');
    await p.evaluate("window.dispatchEvent(new Event('oe-intro-done'))");
    await p.tap('#startBtn'); await p.waitForTimeout(1200);
    const r = await p.evaluate(`(()=>{
      let raised=0,top=0,tall=0,step=0,wet=0,tc=0;
      for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++){
        const k=y*MAP+x,e=elevAt(x,y);
        if(e>0)raised++;
        if(e>ELEV_MAX)tall++;
        if(e>1)top++;
        if(e>0&&[2,3,4,5,6].indexOf(tiles[k])>=0)wet++;
        if(e&&((x>=5&&x<=14&&y>=36&&y<=47)||(x>=39&&x<=52&&y>=7&&y<=18)))tc++;
        if(x+1<MAP&&Math.abs(e-elevAt(x+1,y))>1)step++;
        if(y+1<MAP&&Math.abs(e-elevAt(x,y+1))>1)step++}
      return {raised,top,tall,step,wet,tc,max:ELEV_MAX}})()`);
    ok('the skirmish lays hills', r.raised > 60 && r.top > 0, r);
    ok('no hill is taller than two steps', r.tall === 0, r);
    ok('no hill is a cliff: every step is one level', r.step === 0, r);
    ok('water, sand, bog and mud stay level', r.wet === 0, r);
    ok('both town centres stand on flat ground', r.tc === 0, r);
    ok('a hill has no page errors', errs.length === 0, errs.slice(0, 3));

    /* Measure the mechanic the way the player feels it: the same blow struck from three heights.
       Stub source and target keep the bonus table, armour and civ terms out, so the ratio is the
       height term and nothing else. */
    const c = await p.evaluate(`(()=>{
      const dmgAt=(sx,sy,tx,ty,type)=>{
        const src={kind:'unit',type,team:0,x:sx,y:sy,dead:false};
        const t={kind:'unit',type:'swords',team:1,x:tx,y:ty,hp:1e6,maxhp:1e6,dead:false,
          order:{type:'idle'},alertT:1e9};
        damage(t,10,0,src);return +(1e6-t.hp).toFixed(3)};
      let hill=null,flat=null;
      for(let y=1;y<MAP-1&&!hill;y++)for(let x=1;x<MAP-1;x++)
        if(elevAt(x,y)===ELEV_MAX&&tiles[y*MAP+x]===0){hill=[x+0.5,y+0.5];break}
      for(let y=1;y<MAP-1&&!flat;y++)for(let x=1;x<MAP-1;x++){const k=y*MAP+x;
        if(elev[k]||tiles[k]!==0||elev[k+1]||elev[k-1]||elev[k+MAP]||elev[k-MAP])continue;
        flat=[x+0.5,y+0.5];break}
      const spd=pt=>+uspd({type:'swords',team:0,x:pt[0],y:pt[1]}).toFixed(4);
      const out={hill,flat,steps:ELEV_MAX,
        k:{melee:ELEV_DMG_MELEE,ranged:ELEV_DMG_RANGED,slow:ELEV_SLOW}};
      if(!hill||!flat)return out;
      for(const [type,key] of [['swords','melee'],['archer','ranged']])
        out[key]={up:dmgAt(hill[0],hill[1],flat[0],flat[1],type),
          level:dmgAt(flat[0],flat[1],flat[0],flat[1],type),
          down:dmgAt(flat[0],flat[1],hill[0],hill[1],type)};
      out.spd={hill:spd(hill),flat:spd(flat)};
      return out})()`);
    ok('the skirmish has a crest and a level field to compare', !!c.hill && !!c.flat, c);
    ok('a man on the crest hits harder than one on the level, and both beat a man climbing',
      c.melee.up > c.melee.level && c.melee.level > c.melee.down, c.melee);
    ok('the sword term is one step each way at the declared rate',
      Math.abs(c.melee.up / c.melee.level - (1 + c.steps * c.k.melee)) < 0.02 &&
      Math.abs(c.melee.down / c.melee.level - (1 - c.steps * c.k.melee)) < 0.02, c.melee);
    ok('missiles gain more from height than a sword does', c.k.ranged > c.k.melee, c.k);
    ok('the bow term is one step each way at the declared rate',
      Math.abs(c.ranged.up / c.ranged.level - (1 + c.steps * c.k.ranged)) < 0.02 &&
      Math.abs(c.ranged.down / c.ranged.level - (1 - c.steps * c.k.ranged)) < 0.02, c.ranged);
    ok('climbing costs speed',
      c.spd.hill < c.spd.flat &&
      Math.abs(c.spd.hill / c.spd.flat - (1 - c.k.slow * c.steps)) < 0.01, c.spd);
    /* Skirmish has no mission ground, so the assertion above is also the proof that the generic
       cost still applies where nothing else pays for the height. */

    /* A tap on a raised tile must land on that tile. The plain inverse of a lifted diamond answers
       with the row behind it, which is how a hill swallowed its own taps. */
    const tap = await p.evaluate(`(()=>{
      let hill=null;
      for(let y=1;y<MAP-1&&!hill;y++)for(let x=1;x<MAP-1;x++)
        if(elevAt(x,y)===ELEV_MAX){hill=[x,y];break}
      if(!hill)return {none:true};
      const [wx,wy]=w2s(hill[0]+0.5,hill[1]+0.5);
      const at=dy=>{const s=scr2w(cw/2+(wx-camX)*zoom,ch/2+(wy+dy-camY)*zoom);
        return [+s[0].toFixed(2),+s[1].toFixed(2)]};
      return {hill,centre:at(0),low:at(11)}})()`);
    ok('a tap on the crest resolves to the crest tile',
      Math.abs(tap.centre[0] - (tap.hill[0] + 0.5)) < 0.06 &&
      Math.abs(tap.centre[1] - (tap.hill[1] + 0.5)) < 0.06, tap);
    ok('a tap low on a raised diamond still lands on that tile, not one row behind',
      Math.floor(tap.low[0]) === tap.hill[0] && Math.floor(tap.low[1]) === tap.hill[1], tap);

    /* The hill must look like GROUND, not like a stack of platforms. The owner's correction after
       the first build: "looks like a Minecraft hill", with Age of Empires references showing smooth
       grassy slopes and no hard tile steps. Terraces are not a shading problem to be hidden -- they
       are a geometry bug, so these checks are geometric and renderer-agnostic (they read the height
       field the drawing and the units both use, not any particular fill or polygon).

       The property that kills the staircase: the surface is a field over the tile-CORNER grid, each
       corner being the mean of the up-to-four tiles that meet there. Adjacent tiles therefore share
       their edge vertices exactly -- there is one height at a corner, not one per tile -- so no
       seam, no notch, and no shaded cliff band is needed to hide a gap. */
    const smooth = await p.evaluate(`(()=>{
      /* 1. each corner is the mean of its touching tiles: the shared-vertex invariant */
      let badCorner=0,worstCorner=0;
      for(let j=0;j<=MAP;j++)for(let i=0;i<=MAP;i++){
        let s=0,n=0;
        for(let b=j-1;b<=j;b++)for(let a=i-1;a<=i;a++){
          if(a<0||b<0||a>=MAP||b>=MAP)continue;
          s+=elev[b*MAP+a];n++}
        const want=n?s/n:0,got=elevPx(clamp(i,0,MAP),clamp(j,0,MAP))/ELEV_PX;
        worstCorner=Math.max(worstCorner,Math.abs(got-want));
        if(Math.abs(got-want)>0.01)badCorner++}
      /* 2. the surface inside a tile IS the bilinear patch of its four corners. That is what
            "shared corners" buys: two tiles meeting on an edge interpolate between the same two
            corner heights, so the edge agrees along its whole length, not just at its ends. */
      let badCentre=0;
      for(let y=0;y<MAP-1;y++)for(let x=0;x<MAP-1;x++){
        const corner=(i,j)=>{let s=0,n=0;
          for(let b=j-1;b<=j;b++)for(let a=i-1;a<=i;a++){
            if(a<0||b<0||a>=MAP||b>=MAP)continue;s+=elev[b*MAP+a];n++}
          return n?s/n:0};
        const c00=corner(x,y),c10=corner(x+1,y),c11=corner(x+1,y+1),c01=corner(x,y+1);
        for(const[fx,fy]of[[0.5,0.5],[0.25,0.5],[0.5,0.25],[0.75,0.5],[0.5,0.75]]){
          const want=c00+(c10-c00)*fx+(c01-c00)*fy+(c00-c10-c01+c11)*fx*fy;
          const got=elevPx(x+fx,y+fy)/ELEV_PX;
          if(Math.abs(got-want)>0.01)badCentre++}}
      /* 3. crossing a tile boundary must not step the ground: sample either side of every interior
            edge on raised ground and take the worst jump in pixels */
      let worstEdge=0;
      for(let y=1;y<MAP-1;y++)for(let x=1;x<MAP-1;x++){
        if(!elevAt(x,y)&&!elevAt(x+1,y)&&!elevAt(x,y+1))continue;
        worstEdge=Math.max(worstEdge,
          Math.abs(elevPx(x+1,y+0.5)-elevPx(x+0.999,y+0.5)),
          Math.abs(elevPx(x+0.5,y+1)-elevPx(x+0.5,y+0.999)))} 
      /* 4. the surface climbs gradually: 16 px of height over several tiles, never 8 px in one
            tile hop (the old renderer's hard step, which read as a terrace) */
      let worstHop=0;
      for(let y=1;y<MAP-1;y++)for(let x=1;x<MAP-1;x++)
        worstHop=Math.max(worstHop,
          Math.abs(elevPx(x+1.5,y+0.5)-elevPx(x+0.5,y+0.5)),
          Math.abs(elevPx(x+0.5,y+1.5)-elevPx(x+0.5,y+0.5)));
      /* 5. the ground never rises more than ONE STEP's worth of pixels between adjacent grid
            corners. That is a real bound, not the full 0..ELEV_MAX*ELEV_PX range: each corner is
            the mean of two columns of tiles, so on the steepest legal ramp (one level per tile)
            the mean shifts by exactly one level -- ELEV_PX. Anything approaching 2*ELEV_PX is a
            wall, which is what the terraced renderer drew. */
      let worstGrad=0;
      for(let y=0;y<=MAP;y++)for(let x=0;x<=MAP;x++){
        if(x<MAP)worstGrad=Math.max(worstGrad,Math.abs(elevPx(x+1,y)-elevPx(x,y)));
        if(y<MAP)worstGrad=Math.max(worstGrad,Math.abs(elevPx(x,y+1)-elevPx(x,y)))} 
      return {badCorner,worstCorner:+worstCorner.toFixed(3),badCentre,
        worstEdge:+worstEdge.toFixed(3),worstHop:+worstHop.toFixed(2),
        worstGrad:+worstGrad.toFixed(2),px:ELEV_PX,max:ELEV_MAX}})()`);
    ok('every grid corner is one height shared by the tiles that meet there',
      smooth.badCorner === 0, smooth);
    ok('a tile\'s surface is the bilinear patch of its four corners',
      smooth.badCentre === 0, smooth);
    ok('crossing a tile boundary does not step the ground',
      smooth.worstEdge < 0.05, smooth);
    ok('a two-step hill climbs gradually instead of in terraces',
      smooth.worstHop <= smooth.px * 0.75, smooth);
    ok('the ground never rises more than one step per tile: a shoulder, not a wall',
      smooth.worstGrad <= smooth.px + 0.01, smooth);

    /* Two more ways the staircase can sneak back in without any geometry changing.

       First, TEXTURE PHASE. Ground is painted with a repeating pattern, and canvas applies the
       live transform when it paints one. Lifting a tile with its own ctx.translate therefore
       gives two neighbours different pattern phases: the meadow jumps by the height difference
       along the shared edge. Every tile must paint its ground under the same transform.

       Second, TAPS. A tap is inverted through the lifted surface. On the steepest legal ground
       a fixed-point inversion can stall a whole tile out, which floors into the neighbour --
       the tap lands one row behind the crest. Sample the inversion all over the map, including
       the map edges, and require it to come back to where it started. */
    const surf = await p.evaluate(`(()=>{
      /* pattern phase: every ground-pattern fill in one frame uses one and the same transform */
      const seen=new Set();
      const ofFill=ctx.fill;
      ctx.fill=function(){
        if(this.fillStyle&&this.fillStyle.constructor&&this.fillStyle.constructor.name==='CanvasPattern'){
          const m=ctx.getTransform();
          seen.add([m.a,m.b,m.c,m.d,m.e,m.f].map(v=>v.toFixed(4)).join(','))}
        return ofFill.call(this)};
      try{render()}finally{ctx.fill=ofFill}

      /* tap inversion: round-trip world -> screen -> world across crest, shoulder, level and edge */
      let worst=0,worstAt=null,bad=0,n=0;
      const check=(x,y)=>{if(x<0||y<0||x>=MAP||y>=MAP)return;
        const[sx,sy]=w2s(x,y);
        const back=scr2w(cw/2+(sx-camX)*zoom,ch/2+(sy-camY)*zoom);
        const e=Math.max(Math.abs(back[0]-x),Math.abs(back[1]-y));
        n++;if(e>worst){worst=e;worstAt=[+x.toFixed(2),+y.toFixed(2),+e.toFixed(4)]}
        if(e>0.02)bad++};
      for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)check(x+0.5,y+0.5);
      for(const[x,y]of[[0.01,0.01],[MAP-0.01,0.01],[0.01,MAP-0.01],[MAP-0.01,MAP-0.01],
                        [MAP/2,MAP/2],[39.5,32.5],[39.5,33.5],[0.5,MAP/2]])check(x,y);
      return {phases:seen.size,samples:n,worstTap:+worst.toFixed(4),worstAt,badTaps:bad}})()`);
    ok('every tile paints its ground under one transform, so the meadow does not jump at a seam',
      surf.phases === 1, surf);
    ok('a tap inverts back to the point it came from, anywhere on the map',
      surf.badTaps === 0, surf);

    /* The gentle drumlins of the skirmish do not stress the inversion, so build a ramp that gains
       a full level every tile in both axes -- the steepest ground the game's one-step authoring
       rule permits -- and check the fixture really is legal before trusting it. (Asserting the
       legality matters: an earlier version of this fixture jumped two levels and called itself
       legal, which the reviewer caught.)

       The tolerance is a thousandth of a tile, far below anything visible, because a correct
       inversion is exact. A three-pass fixed point leaves ~0.004 tiles here -- small, but the
       whole point of the guard is that it fails if that solver ever comes back. */
    const steep = await p.evaluate(`(()=>{
      elev.fill(0);
      for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)
        elev[y*MAP+x]=clamp(Math.min(x,y,MAP-1-x,MAP-1-y),0,ELEV_MAX);
      rebuildVH();
      /* the fixture's own contract: no cardinal edge may step more than one level */
      let illegal=0,maxStep=0,grad=0;
      for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++)for(const[dx,dy]of[[1,0],[0,1]]){
        const nx=x+dx,ny=y+dy;if(nx>=MAP||ny>=MAP)continue;
        const d=Math.abs(elevAt(x,y)-elevAt(nx,ny));
        maxStep=Math.max(maxStep,d);if(d>1)illegal++}
      for(let j=0;j<=MAP;j++)for(let i=0;i<=MAP;i++){
        if(i<MAP)grad=Math.max(grad,Math.abs(elevPx(i+1,j)-elevPx(i,j)));
        if(j<MAP)grad=Math.max(grad,Math.abs(elevPx(i,j+1)-elevPx(i,j)))}
      let worst=0,at=null,bad=0;
      for(let y=1;y<MAP-1;y++)for(let x=1;x<MAP-1;x++){
        const[sx,sy]=w2s(x+0.5,y+0.5);
        const back=scr2w(cw/2+(sx-camX)*zoom,ch/2+(sy-camY)*zoom);
        const e=Math.max(Math.abs(back[0]-(x+0.5)),Math.abs(back[1]-(y+0.5)));
        if(e>worst){worst=e;at=[x,y,+e.toFixed(5)]}
        if(e>0.001)bad++}
      return {illegalCardinalEdges:illegal,maxCardinalStep:maxStep,
        worstGradPx:+grad.toFixed(2),worstTap:+worst.toFixed(5),at,badTaps:bad}})()`);
    ok('the steepest-map fixture is legal: no tile steps more than one level',
      steep.illegalCardinalEdges === 0 && steep.maxCardinalStep === 1 &&
      steep.worstGradPx > 7.5, steep);
    ok('a tap inverts exactly even on the steepest legal ground',
      steep.badTaps === 0, steep);
    await ctx.close();
  }
  {
    /* Crécy and Poitiers each ship a ridge in ground() with a damage bonus the balance sims were
       tuned against. The hill drawn there is the same ground, and the generic height term must
       defer to the mission's so the slope is paid for once. */
    for (const [hash, label, minRaised, minTop] of [['#camp=hyw1eng', 'Crécy', 150, 30], ['#camp=hyw2eng', 'Poitiers', 100, 50]]) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{
        let raised=0,top=0,step=0;
        for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++){const e=elevAt(x,y);
          if(e){raised++;if(e>1)top++}
          if(x+1<MAP&&Math.abs(e-elevAt(x+1,y))>1)step++;
          if(y+1<MAP&&Math.abs(e-elevAt(x,y+1))>1)step++}
        /* a building may not hang over a bank: every tile of its footprint sits at one height */
        let straddle=0;const bad=[];
        for(const b of buildings){let lo=9,hi=-1;
          for(let j=0;j<b.size;j++)for(let i=0;i<b.size;i++){
            const e=elevAt(b.tx+i,b.ty+j);lo=Math.min(lo,e);hi=Math.max(hi,e)}
          if(hi>lo){straddle++;if(bad.length<3)bad.push(b.type+'@'+b.tx+','+b.ty)}}
        const dmgAt=(sx,sy,tx,ty)=>{
          const src={kind:'unit',type:'archer',team:0,x:sx,y:sy,dead:false};
          const t={kind:'unit',type:'swords',team:1,x:tx,y:ty,hp:1e6,maxhp:1e6,dead:false,
            order:{type:'idle'},alertT:1e9};
          damage(t,10,0,src);return 1e6-t.hp};
        let ridge=null,flat=null;
        for(let y=2;y<MAP-2&&!ridge;y++)for(let x=2;x<MAP-2;x++){
          const g=campGround({x:x+0.5,y:y+0.5});
          if(g&&g.dmg&&elevAt(x,y)){ridge={x:x+0.5,y:y+0.5,dmg:g.dmg,e:elevAt(x,y)};break}}
        for(let y=2;y<MAP-2&&!flat;y++)for(let x=2;x<MAP-2;x++){
          if(elevAt(x,y)||tiles[y*MAP+x]!==0||campGround({x:x+0.5,y:y+0.5}))continue;
          flat={x:x+0.5,y:y+0.5};break}
        if(!ridge||!flat)return {raised,top,step,straddle,bad,missing:true};
        const owned=campOwnsHeight({kind:'unit',x:ridge.x,y:ridge.y},{kind:'unit',x:flat.x,y:flat.y});
        const ratio=+(dmgAt(ridge.x,ridge.y,flat.x,flat.y)/dmgAt(flat.x,flat.y,flat.x,flat.y)).toFixed(3);
        return {raised,top,step,straddle,bad,ridge,flat,owned,ratio,
          want:+(1+ridge.dmg).toFixed(3)}})()`);
      ok(`${label} raises the ground its ground() already describes`,
        r.raised > minRaised && r.top > minTop, {raised: r.raised, top: r.top});
      ok(`${label}'s hill is a slope, not a cliff`, r.step === 0, r.step);
      ok(`${label} keeps every building off a bank`, r.straddle === 0, r.bad);
      ok(`${label} pays its ridge bonus once, not twice`,
        r.owned === true && Math.abs(r.ratio - r.want) < 0.02 && r.ratio > 1.2,
        {owned: r.owned, ratio: r.ratio, want: r.want});
      /* The same rule for speed. uspd() used to charge the generic 6%-a-step climb even where the
         mission's ground() already pays for the height, which billed Crecy's ridge twice and made
         the mission unwinnable for France at Hard. The hazard is each side of the slope, so both
         are measured: the ridge tile itself and the level field below it. */
      const sp = await p.evaluate(`(()=>{
        const s=(x,y)=>+uspd({type:'swords',team:0,x,y}).toFixed(4);
        return {ridge:s(${r.ridge.x},${r.ridge.y}),flat:s(${r.flat.x},${r.flat.y}),
          generic:ELEV_SLOW,e:elevAt(${r.ridge.x},${r.ridge.y})}})()`);
      ok(`${label} does not bill its ridge twice for speed`,
        sp.e > 0 && sp.ridge > 0 && Math.abs(sp.ridge - sp.flat) < 0.0001, sp);
      /* The drawn slope must not reach past the ground() zone that pays for it. An elevated tile
         outside that zone carries height but no mission dmg, so the generic high-ground terms
         start applying there and quietly re-tune a battle the balance sims signed off. Poitiers
         did exactly this: its taper ran to v=28..30 and 70..72 while ground() stops at 30..70,
         and Poitiers as England drifted from a 10:36 win to the 15:00 hold. */
      const cover = await p.evaluate(`(()=>{
        const dry=[];
        for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++){
          if(!elevAt(x,y))continue;
          const g=campGround({x:x+0.5,y:y+0.5});
          if(!g||!g.dmg){const u=x-y,v=x+y+1;if(dry.length<6)dry.push({u,v,e:elevAt(x,y)})}}
        return {dry}})()`);
      ok(`${label} raises only ground its own ground() pays for`,
        cover.dry.length === 0, cover.dry);
      await ctx.close();
    }
  }
  {
    /* The Scottish missions were tuned on a flat board and their ground() does not describe any
       slope: campTerrain must leave them level rather than inherit the skirmish's hills. Falkirk
       and Bannockburn stay the contract for that. Stirling is deliberately NOT asserted flat --
       it is the one Scottish battle with real relief (Abbey Craig above the causeway), and when
       that terrain lands its ground() must pay for the height like any HYW ridge. */
    for (const [hash, label] of [['#camp=2eng', 'Falkirk'], ['#camp=3sco', 'Bannockburn']]) {
      const { ctx, p } = await open(browser, hash);
      await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
      const r = await p.evaluate(`(()=>{let raised=0;
        for(let k=0;k<elev.length;k++)if(elev[k])raised++;
        return {raised,tiles:elev.length}})()`);
      ok(`${label} stays on the level`, r.raised === 0, r);
      await ctx.close();
    }
    const { ctx, p } = await open(browser, '#camp=1sco');
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(300);
    const st = await p.evaluate(`(()=>{let raised=0,dry=0;
      for(let y=0;y<MAP;y++)for(let x=0;x<MAP;x++){
        if(!elevAt(x,y))continue;
        raised++;
        const g=campGround({x:x+0.5,y:y+0.5});
        if(!g||!g.dmg)dry++}
      return {raised,dry}})()`);
    ok('every raised tile at Stirling is ground its own ground() pays for',
      st.dry === 0, st);
    await ctx.close();
  }

  console.log('\nRegressions');
  for (const [m, s] of [[1, 'sco'], [2, 'eng'], [3, 'sco']]) {
    const { ctx, p, errs } = await open(browser, `#camp=${m}${s}`);
    const b = await p.evaluate("({name:bfName.textContent,opt:getComputedStyle(bfOptWrap).display})");
    await p.evaluate('PE_CAMP.begin()'); await p.waitForTimeout(200);
    await p.evaluate('try{hintEnd()}catch(e){}');
    const r = await p.evaluate(`(()=>{for(let k=0;k<600&&!over;k++){time+=0.05;update(0.05)}
      return {t:CAMP.t,mine:units.filter(u=>u.team===0&&!u.dead).length,theirs:units.filter(u=>u.team===1&&!u.dead).length}})()`);
    ok(`Scottish M${m}${s} still runs`, b.name.length > 2 && r.mine > 0 && errs.length === 0, { b, r, errs: errs.slice(0, 2) });
    ok(`Scottish M${m}${s} has no optional block`, b.opt === 'none', b.opt);
    await ctx.close();
  }
  {
    const { ctx, p, errs } = await open(browser, '');
    await p.evaluate("window.dispatchEvent(new Event('oe-intro-done'))");
    await p.tap('#startBtn'); await p.waitForTimeout(1200);
    const r = await p.evaluate("({started,CAMP,units:units.length,bld:buildings.length,level})");
    ok('skirmish still starts', r.started === true && r.CAMP === null && r.units > 0 && r.bld > 0, r);
    ok('skirmish has no page errors', errs.length === 0, errs.slice(0, 3));
    await ctx.close();
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath: EXE });
  try { await run(browser); } finally { await browser.close(); }
  console.log(`\n${pass} passed, ${fail} failed`);
  if (fail) process.exitCode = 1;
})();
