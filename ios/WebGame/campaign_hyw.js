/* ============ The Hundred Years' War: four historical battles ============
   Data for the shared campaign controller in index.html. This file is loaded before the game
   script, so it only defines data and functions; every engine call (CAMP, P, campGroup, ...)
   happens later, when campSetup() builds a mission.

   The four battles are independent recreations in chronological order. A French victory at
   Crécy or Poitiers, or an English defeat at Agincourt, is a counterfactual outcome for that
   battle only; the historical background of the later battles is unchanged.

   Assets: the campaign uses the existing blue/red sprites. England's archers are the game's
   Longbowman set (`longbow`); France's are its Crossbowman set (`crossbow`), the Castle Age
   archer line for every civ but England, so the two missile arms are visually distinct and
   historically right. The Genoese at Crécy are those crossbowmen with a longer reload. Mounted
   troops use the existing knight and hobelar sets. No new character art is required. */

const HYW_MISS=[null,

/* 1. Crécy, 26 August 1346 (English victory) */
{name:'Crécy',date:'26 August 1346',place:'Near Crécy-en-Ponthieu, Picardy',winner:'eng',morale:true,holdAcq:true,hpMul:2.2,sideBonus:{eng:1.15},defender:'eng',aiDefBonus:1.0,
 hist:'On 26 August 1346 Edward III’s English army held a low ridge near Crécy. The Genoese crossbowmen were disordered by the longbows, and the French men-at-arms attacked in piecemeal waves. The English line held, and Philip VI withdrew.',
 after:'The English marched on to Calais, which surrendered in 1347. The longbow’s reputation was made, and the French crown faced a long war of attrition.',
 eng:{goal:'Hold the ridge and break the French host',
  brief:['You are King Edward III. Your army stands on a low ridge near Crécy, with the Prince of Wales commanding the threatened southern sector.',
   'The French host is larger, but it must cross open fields and attack uphill into your longbows.',
   'You have a short time to dress your line. Put the archers where their fire overlaps, keep the men-at-arms in support, and hold the reserve.',
   'Break the French morale, or hold until nightfall. The Prince must survive.'],
  obj:['Hold the ridge: the French must not break through and hold the crest (12 soldiers for 30 seconds) once your army has lost 40% of its men.',
   'Protect the Prince of Wales.',
   'Break the French army: its morale collapses, or Philip VI falls.',
   'Or: hold until nightfall (15 minutes).'],
  opt:['Keep 60% of your archers alive.','Keep the French out of the windmill.','Hold the central sector.']},
 fra:{goal:'Break the English line and take the windmill',
  brief:['You are King Philip VI. Your army is larger than Edward’s, but it must attack a prepared ridge.',
   'The Genoese crossbowmen can disrupt the English archers. Your men-at-arms must then attack together, not in piecemeal waves.',
   'Choose two approaches, coordinate the missile fire with the advance, and keep the royal reserve for the decisive moment.',
   'Take the windmill and break the English line. The King must survive.'],
  obj:['Neutralize the English longbowmen.',
   'Break the English line.',
   'Take and hold the windmill with 8 soldiers for 25 seconds.',
   'Or: kill King Edward III once his host is shaken.',
   'Protect King Philip VI.'],
  opt:['Preserve the royal banner (Philip VI).','Keep half of the royal reserve alive.','Keep French losses under 45%.']},
 build(){
  campTerrain((u,v)=>{
   if(u<-30)return{t:0};
   if(u<-8)return{t:1};                       /* the ridge */
   if(u<10&&Math.abs(v-55)<22)return{t:1};    /* the open fields below it */
   return{t:0}});
  /* The ridge is a real slope now, not only a zone in ground(): it rises out of the field in
     front, crests under the archers and falls away behind them, and tapers off at both ends of
     the line so the French can still lap round it. ground() keeps its tuned numbers for this
     ground, so the height here is the height the battle was always fought over. */
  campHills((u,v)=>{
   const along=clamp(Math.min((v-16)/10,(94-v)/10,1),0,1);
   if(u>=-8||u<=-30||!along)return 0;   /* the ground under the windmill stays level: a 2x2 building may not straddle a bank */
   return (u<-13&&u>-25?2:1)*along});
  /* woods close the flanks; two hedgerows channel the approaches and leave a gap in the centre */
  campWood(-38,30,5,8,22);campWood(-38,80,5,8,22);
  campWood(36,28,6,6,18);campWood(36,84,6,6,18);
  campWood(-10,46,7,0.7,10);campWood(8,46,7,0.7,10);
  campWood(-10,64,7,0.7,10);campWood(8,64,7,0.7,10);
  /* the windmill is the English command position: scenery, not a target */
  const[wx,wy]=P(-32,55);
  const wm=mkBuilding(CAMP.team.eng,'mill',Math.floor(wx)-1,Math.floor(wy)-1,true);
  wm.name='Crécy Windmill';wm.scenery=true;
  CAMP.windmill=[wx,wy];
  /* England */
  CAMP.heroes.eng=campHero('eng','Edward III',-42,55,'swords');
  campGroup('eng','swords',14,-40,55,{tag:'guard'});
  /* The Prince commands a contingent, not the army: he is a hero-grade unit (the gold ring and
     the name) because losing him is a defeat condition, but he is not CAMP.heroes.eng. */
  /* the Prince's contingent gets its own tag: sharing 'prince' meant that once he fell,
     tagged('prince')[0] returned one of his soldiers and the defeat never fired */
  const prince=campHero('eng','The Black Prince',-34,70,'swords');prince.tag='prince';
  campLeader('eng','Earl of Northampton',-16,40,{tag:'north'});
  /* the men-at-arms stand in front of the archers, as they did: the bowmen shoot over them */
  campGroup('eng','swords',18,-14,40,{tag:'lineN',brace:true});
  campGroup('eng','swords',18,-14,55,{tag:'lineC',brace:true});
  campGroup('eng','swords',18,-14,70,{tag:'lineS',brace:true});
  campGroup('eng','archer',14,-17,40,{tag:'archN'});
  campGroup('eng','archer',14,-17,55,{tag:'archC'});
  campGroup('eng','archer',14,-17,70,{tag:'archS'});
  campGroup('eng','swords',12,-32,70,{tag:'princeG'});
  campGroup('eng','swords',6,-28,55,{tag:'res'});
  campGroup('eng','archer',4,-30,55,{tag:'res'});
  /* English light horse: the hobelar was an English and Irish troop type, and Edward's army
     scouted and chased with them. They are also what the scouting hint points at. */
  campHobs('eng',-36,48,2);
  /* France */
  CAMP.heroes.fra=campHero('fra','Philip VI',32,55,'knight');
  /* The host arrives in echelons, as it did: the Genoese and the northern battle are up, the
     southern battle, the royal reserve and the rearguard come on later. This is what stops the
     French side from throwing ninety men at the ridge in the first minute. */
  campGroup('fra','archer',9,18,45,{tag:'genN'});
  campGroup('fra','archer',9,18,65,{tag:'genS'});
  campGroup('fra','swords',10,24,40,{tag:'frN'});
  campGroup('fra','swords',12,24,55,{tag:'frC'});
  campGroup('fra','knight',5,30,40,{tag:'knN'});
  campHobs('fra',36,50,2);
  this.echelons=[
   {key:'south',nat:'fra',t:210,units:[['swords',18,38,70,'frS'],['knight',6,38,74,'knS']],
    target:P(-12,70),note:'The southern French battle comes up.'},
   {key:'royal',nat:'fra',t:390,units:[['swords',20,40,55,'fres'],['knight',7,40,60,'fres']],
    target:P(-12,55),note:'The royal reserve enters the field.'},
   {key:'rear',nat:'fra',t:570,units:[['swords',22,44,50,'frR'],['knight',7,44,56,'frR']],
    target:P(-12,55),note:'The last French rearguard comes up.'}];
  if(AI('eng'))campHold([...tagged('lineN'),...tagged('lineC'),...tagged('lineS'),...tagged('archN'),...tagged('archC'),...tagged('archS'),heroOf('eng')]);
  /* the French host waits for its orders: without this, the first arrow loosed at the Genoese
     drags the whole army forward through the alert cascade, and the battle is over in a minute */
  if(AI('fra'))campHold([heroOf('fra'),...tagged('frN'),...tagged('frC'),...tagged('knN'),...tagged('genN'),...tagged('genS')]);
  this.safe={eng:P(-42,55),fra:P(40,55)};
  this.rear={eng:P(-34,55),fra:P(42,55)};
  /* the crest is BEHIND the line: the French have to break through to stand on it */
  this.ridge=hywZone(-26,55,4);
  this.central=hywZone(-18,55,7);
  this.wind=hywZone(-32,55,4);
  this.engArch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  this.fresN=tagged('fres').length;
  /* the zones whose hold timers campHoldTick advances once a second */
  this.zones={ridge:{nat:'fra',zone:this.ridge,need:12},wind:{nat:'fra',zone:this.wind,need:8},
   central:{nat:'fra',zone:this.central,need:5}}},
 /* The Genoese crossbows were slow and their strings had been slackened by the rain; the
    longbow's rate of fire overwhelmed them. Modelled as a longer reload, not as weaker bolts. */
 tune(){
  for(const u of units)if(u.nat==='fra'&&u.type==='archer'){u.cdrMul=1.7;u.name=u.name||'Genoese crossbowman'}
  /* the longbow's rate of fire: the thing the Genoese could not answer */
  for(const u of units)if(u.nat==='eng'&&u.type==='archer')u.cdrMul=0.75;
  /* plate: the men-at-arms on both sides shrug off part of every arrow */
  for(const u of units)if(u.type==='swords'||u.type==='knight')u.armor=0.3},
 keys(){return[[this.wind[0],this.wind[1],8],[P(-18,55)[0],P(-18,55)[1],10]]},
 ground(x,y,u){const su=x-y;
  if(su<-8&&su>-30)return{rng:1.75,taken:0.6,dmg:0.28};   /* the ridge: +1.75 range, cover, and height for the bows */
  if(su>8)return{taken:1.05};                 /* the exposed lower approach */
  return null},
 tick(t){
  const prince=tagged('prince')[0];
  if(t>=aiT(5)&&campPhase(1,'The Genoese crossbowmen advance.')){
   if(AI('fra')){campRelease([...tagged('genN'),...tagged('genS')]);campOrder(tagged('genN'),...P(-2,45));campOrder(tagged('genS'),...P(-2,65))}}
  /* the southern battle, the royal reserve and the rearguard arrive as echelons (this.echelons) */
  if(t>=aiT(330)&&campPhase(2,'A fresh French contingent drives at the Prince’s sector!')){
   if(AI('fra')){const w=campSpawnWave('fra',[['swords',5,36,70,'frP'],['knight',3,36,74,'frP']]);
    const tgt=P(-16,70);campOrder(w,tgt[0],tgt[1])}}
  if(t>=aiT(450)&&campPhase(3,'The French army is spent. It regroups.')){
   if(AI('fra')){const c=P(34,55);campOrder([...tagged('frN'),...tagged('frC'),...tagged('frS'),...tagged('fres')],c[0],c[1],false)}}
  /* The men-at-arms wait for the southern battle to come up, then attack together: the historical
     failure was attacking in piecemeal waves, and the AI should not repeat it by accident. */
  if(t>=aiT(600)&&campPhase(4,'The French men-at-arms attack the ridge!')){
   if(AI('fra')){const a=[...tagged('frN'),...tagged('frC'),...tagged('knN')];
    campRelease(a);campOrder(a,...P(-12,40))}}
  /* after the first repulse the French come on again, at whichever sector looks weakest, until
     their army is broken or night falls */
  if(AI('fra')&&t>=aiT(480)&&t%Math.round(80*(CAMP.D?CAMP.D.react:1))===0&&!campBroken('fra')){
   const sectors=[['lineN',P(-12,40)],['lineC',P(-12,55)],['lineS',P(-12,70)]];
   let best=null,bn=1e9;
   for(const[tag,p]of sectors){const n=campCount('eng',p[0],p[1],7);if(n<bn){bn=n;best=p}}
   if(best){campOrder([...tagged('frN'),...tagged('frC'),...tagged('frS'),...tagged('fres'),
     ...tagged('knN'),...tagged('knS'),...tagged('frP')],best[0],best[1]);
    campNote('The French regroup and attack again.')}}
  /* the French host keeps pressing: any idle company goes for the nearest Englishman */
  if(AI('fra')&&t>=aiT(600)&&!campBroken('fra')){
   const c=centroid(soldiersOf('fra'))||P(30,55);
   campDrive('fra',()=>campNearestFoe('fra',c),4,18)}
  /* the centre follows the first two waves in, so the pressure keeps up */
  if(t>=aiT(270)&&once('centre')){if(AI('fra')){campRelease(tagged('frC'));campOrder(tagged('frC'),...P(-12,55));campNote('The French centre advances.')}}
  if(AI('eng')){
   /* The line holds the ridge. It used to step forward to meet the attack, which walked it off
      the high ground and handed the French the position they were supposed to have to take. */
   /* the English reserve goes where the line is thinnest, not only to the Prince */
   if(!CAMP.done.resP&&t>=aiT(60)){
    const sectors=[['lineN',P(-12,40)],['lineC',P(-12,55)],['lineS',P(-12,70)]];
    let worst=null,bn=1e9;
    for(const[tag,p]of sectors){const n=campCount('eng',p[0],p[1],7);if(n<bn){bn=n;worst=p}}
    if(worst&&bn<8){CAMP.done.resP=true;campRelease(tagged('res'));campOrder(tagged('res'),worst[0],worst[1]);
     campNote('The English reserve moves to the threatened sector.')}}
   if(prince&&!prince.dead&&campCount('fra',prince.x,prince.y,8)>=6&&once('resP2')){
    campRelease(tagged('res'));campOrder(tagged('res'),prince.x,prince.y);campNote('The English reserve moves to the Prince’s sector.')}
   if(t%20===0)for(const g of['frN','frS','frC']){const a=tagged(g);
    if(a.length&&a.every(u=>u.hp<u.maxhp*0.5)){const c=centroid(a);if(c)campOrder([...tagged('lineN'),...tagged('lineC'),...tagged('lineS')],c[0],c[1])}}}
  if(AI('fra')){const k=heroOf('fra');
   if(k&&!k.dead&&campCount('eng',k.x,k.y,8)>=3&&once('kguard')){
    campOrder(tagged('fres'),k.x,k.y);campNote('The French reserve closes on the King.')}}},
 check(t){
  const S=CAMP.side,prince=tagged('prince')[0];
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const engMor=campAvgMor('eng'),fraMor=campAvgMor('fra');
  if(S==='eng'){
   /* annihilation first: a hold-zone or timer defeat must never outrank a wiped enemy. The hold
      counters are only cleared on the next campHoldTick(), so a kill that triggers an immediate
      campCheck() could otherwise read a stale hold and lose a battle the player had just won. */
   if(campWiped('fra'))return[true,'The French army is destroyed to the last man.'];
   if(heroDead('eng'))return[false,'King Edward III has fallen.'];
   if(!prince||prince.dead)return[false,'The Prince of Wales has fallen.'];
   /* the same rout rule the other two missions use: an army down to a fifth of its men is
      broken whatever its morale reads. Crécy was the only English side without it, so a
      destroyed army could keep "fighting" as long as its morale had not ticked down yet. */
   if(campBroken('eng'))return[false,'The English army breaks and routs.'];
   if(engMor<0.25&&engLoss>=0.4)return[false,'The English army breaks and routs.'];
   /* holding the ridge only loses the battle once the line has actually been broken: a raiding
      party standing on the crest while the army is intact is not a defeat */
   if(campZoneHold('ridge','fra',this.ridge,12,30)&&engLoss>=0.4)return[false,'The French have taken the ridge, and the English line breaks.'];
   if(campBroken('fra'))return[true,'The French army’s morale collapses. It withdraws.'];
   if(campHostBroken('fra'))return[true,'King Philip VI has fallen. The French host breaks.'];
   /* surviving until nightfall is the player's own clock, so it must LENGTHEN on Hard, not shorten */
   if(t>=holdFor(900)&&soldiersOf('eng').length>=20)return[true,'Nightfall. The English ridge still holds.']}
  else{
   if(campWiped('eng'))return[true,'The English line breaks. The host is destroyed to the last man.'];
   if(heroDead('fra'))return[false,'King Philip VI has fallen.'];
   if(campBroken('fra'))return[false,'The French army routs.'];
   if(campBroken('eng'))return[true,'The English line breaks.'];
   /* killing the king only ends it once his army is shaken too: a lucky raid on the command
      post should not win the battle while the English line still stands */
   if(campHostBroken('eng')&&engLoss>=0.35)return[true,'King Edward III has fallen, and the English host breaks.'];
   /* "neutralize the longbowmen" gates the windmill win rather than being a second, faster way
      to win: the objective is load-bearing, but it does not shorten the battle */
   if(campZoneHold('wind','fra',this.wind,8,25)&&engLoss>=0.45&&
      soldiersOf('eng').filter(u=>u.type==='archer').length<=Math.ceil(this.engArch*0.4))
    return[true,'The windmill is taken, the longbowmen are broken, and the English line gives way.'];
   if(t>=deadline(900))return[false,'Nightfall. The French army withdraws.']}
  return null},
 status(t){
  const S=CAMP.side,prince=tagged('prince')[0];
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const fraOnRidge=campCount('fra',...this.ridge);
  if(S==='eng')return[
   {s:`Hold the ridge (French on it: ${fraOnRidge}/12)`,bad:fraOnRidge>=7},
   {s:'The Prince of Wales must survive',bad:!prince||prince.dead},
   /* the row must read the same rule the battle ends on, or it goes green while the fight goes on */
   {s:`Break the French army (${Math.round(fraLoss*100)}% lost, morale ${Math.round(campAvgMor('fra')*100)}%)`,ok:campWonRow(/French army|Philip VI/)},
   {s:`Or: hold until nightfall (${mmss(Math.max(0,holdFor(900)-t))} left)`,ok:campWinsBy(/nightfall/i)},
   {s:'Keep 60% of your archers',sub:1,ok:soldiersOf('eng').filter(u=>u.type==='archer').length>=Math.ceil(this.engArch*0.6)},
   {s:'Keep the French out of the windmill',sub:1,ok:campCount('fra',...this.wind)===0}];
  const arch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  return[
   {s:`Neutralize the longbowmen (${this.engArch-arch}/${Math.ceil(this.engArch*0.6)})`,ok:arch<=Math.ceil(this.engArch*0.4)},
   {s:`Break the English line (${Math.round(engLoss*100)}% lost)`,ok:campWonRow(/English line breaks|Edward III/)},
   {s:`Take the windmill (${Math.min(25,CAMP.hold&&CAMP.hold.wind||0)}/25 s)`,ok:campWonRow(/windmill/)},
   {s:'Or: kill King Edward III once his host is shaken',sub:1,ok:campWonRow(/Edward III/)},
   {s:'King Philip VI must survive',hero:'fra'},
   {s:'Keep half the royal reserve',sub:1,ok:tagged('fres').length>=Math.ceil(this.fresN*0.5)}]},
 optional(t){
  if(CAMP.side==='eng'){
   const arch=soldiersOf('eng').filter(u=>u.type==='archer').length;
   return[{s:'Keep 60% of your archers alive',ok:arch>=Math.ceil(this.engArch*0.6)},
    {s:'Keep the French out of the windmill',ok:campCount('fra',...this.wind)===0},
    {s:'Hold the central sector',ok:!campZoneHold('central','fra',this.central,5,10)}]}
  return[{s:'Preserve the royal banner (Philip VI)',ok:!heroDead('fra')},
   {s:'Keep half of the royal reserve alive',ok:tagged('fres').length>=Math.ceil(this.fresN*0.5)},
   {s:'Keep French losses under 45%',ok:campLossPct('fra')<0.45}]},
 hints:{eng:[{t:'The ridge gives your archers +1 range and cover. Do not let the French take it.',tg:m=>({w:P(-18,55)})}],
  fra:[{t:'Do not feed men into the longbows one company at a time. Send the Genoese forward, then attack two sectors at once.',tg:()=>({grp:tagged('genN')})}]}},

/* 2. Poitiers, 19 September 1356 (English victory) */
{name:'Poitiers',date:'19 September 1356',place:'Near Poitiers, Poitou',winner:'eng',morale:true,capture:true,holdAcq:true,hpMul:2.2,sideBonus:{eng:1.15},defender:'eng',aiDefBonus:1.0,
 hist:'On 19 September 1356 the Black Prince’s Anglo-Gascon army, cornered near Poitiers, repulsed the French attacks and counterattacked. King John II was captured, and the French royal army collapsed.',
 after:'John II was taken to England and ransomed. The defeat deepened the crisis of the French crown and led to the Estates-General and the Jacquerie.',
 eng:{goal:'Survive the trap and take King John',
  brief:['You are Edward of Woodstock, the Black Prince. Your Anglo-Gascon army is cornered near Poitiers by a larger French force under King John II.',
   'The hedges and vineyards break up the French attack. Hold the lanes, and do not spend your reserve too early.',
   'If the French overcommit, a controlled withdrawal can draw them into a vulnerable position. Your reserve can then ride through the woods around their flank.',
   'Capture King John II, or rout the French army, to end the battle. The Prince must survive.'],
  obj:['Preserve the English force through the first assaults.',
   'Repulse the French attack.',
   'Capture King John II: 3 of your soldiers within 3 tiles, the King below half strength, and his household broken (his guard down to one man, or his army\u2019s morale collapsed).',
   'Protect the Black Prince.'],
  opt:['Keep the Black Prince alive.','Execute the reserve maneuver.','Capture John II before the French army is routed.']},
 fra:{goal:'Close the net and protect the crown',
  brief:['You are King John II. Your army is larger, and the English are cornered, but their position is strong.',
   'Secure the approaches, block their withdrawal routes, and do not let the Black Prince slip away.',
   'The royal contingent is powerful but vulnerable if it is isolated. Keep the King behind the line, or commit him only to a decisive breakthrough.',
   'Capture the Black Prince or break the English army. The King must survive.'],
  obj:['Contain the Anglo-Gascon army.',
   'Block the English withdrawal routes.',
   'Capture the Black Prince, or break the English army.',
   'Protect King John II.'],
  opt:['Keep the King out of danger (above half strength).','Preserve half of the royal household troops.','Win without heavy losses in the vineyards (under 40%).']},
 build(){
  campTerrain((u,v)=>{
   if(u<-30)return{t:0};
   if(u<-10)return{t:1};                                  /* the English hill */
   if(Math.abs(v-40)<1.6||Math.abs(v-50)<1.6||Math.abs(v-60)<1.6)return{t:1};   /* lanes */
   if(u>-8&&u<10)return{t:1};                             /* vineyards */
   return{t:0}});
  /* The hill the English chose and the French had to climb: the same ground the ground() ridge
     describes, drawn as a slope that crests under the line and runs out at the ends of the
     vineyard lanes. The slope stays inside ground()'s own dmg zone (u<-12 and |v-50|<20). Any
     elevated tile outside it would carry height but no mission dmg, so the generic high-ground
     term would start applying there and quietly re-tune a battle the sims signed off. */
  campHills((u,v)=>{
   const along=clamp(Math.min((70-v)/6,(v-30)/6,1),0,1);
   if(u>=-12||u<=-31||!along)return 0;
   return (u<-15?2:1)*along});
  campWood(-34,50,5,10,24);
  campWood(12,25,6,5,16);campWood(12,75,6,5,16);
  /* the concealed route: woods north and south of a clear corridor at v=24 */
  campWood(-4,18,8,3,12);campWood(-4,30,8,3,12);
  /* hedgerows with a gap at the centre of each lane */
  campWood(-8,40,8,0.7,10);campWood(8,40,6,0.7,8);
  campWood(-8,60,8,0.7,10);campWood(8,60,6,0.7,8);
  /* vineyards: the existing farm sprite, scenery only */
  for(const[u,v]of[[-2,36],[2,44],[-2,56],[2,64]]){
   const[x,y]=P(u,v);const b=mkBuilding(0,'farm',Math.floor(x)-1,Math.floor(y)-1,true);b.name='Vineyard';b.scenery=true}
  /* England */
  /* the Prince stands behind the reserve, not two tiles behind the line: he is a defeat
     condition, and a line that bends once should not expose him */
  CAMP.heroes.eng=campHero('eng','The Black Prince',-22,50,'swords');
  campGroup('eng','swords',4,-19,50,{tag:'guard'});
  CAMP.heroes.eng.capture=true;CAMP.heroes.eng.captureName='the Black Prince';
  campLeader('eng','Earl of Warwick',-18,40,{tag:'north'});
  campLeader('eng','Earl of Salisbury',-18,60,{tag:'south'});
  campGroup('eng','swords',18,-14,40,{tag:'lineN',brace:true});
  campGroup('eng','swords',18,-14,60,{tag:'lineS',brace:true});
  campGroup('eng','swords',16,-14,50,{tag:'lineC',brace:true});
  /* three tiles behind the line, as at Crécy: at five the bows could not reach the fight and
     the men-at-arms were left to be worn down on their own */
  campGroup('eng','archer',12,-17,40,{tag:'archN'});
  campGroup('eng','archer',12,-17,60,{tag:'archS'});
  campGroup('eng','archer',10,-17,50,{tag:'archC'});
  /* the reserve is the mission's decisive weapon (the flanking manoeuvre), so it is a real
     striking force rather than a token — but it is also the English player's only counterweight,
     so it stays small enough that the French can still win by containing the line */
  campGroup('eng','knight',10,-30,50,{tag:'res'});
  campGroup('eng','swords',6,-32,50,{tag:'res'});
  /* the Prince's light horse: the reserve that rides the wood route is mounted, and these are
     the eyes in front of it */
  campHobs('eng',-34,44,2);
  /* France */
  CAMP.heroes.fra=campHero('fra','John II',42,50,'knight');
  CAMP.heroes.fra.capture=true;CAMP.heroes.fra.captureName='King John II';
  campGroup('fra','swords',20,38,50,{tag:'royal'});
  campGroup('fra','knight',9,38,54,{tag:'royal'});
  campLeader('fra','Duke of Normandy',20,35,{tag:'north'});
  campLeader('fra','Duke of Bourbon',20,65,{tag:'south'});
  campGroup('fra','swords',20,20,35,{tag:'north'});
  campGroup('fra','archer',9,16,35,{tag:'north'});
  campGroup('fra','swords',20,20,65,{tag:'south'});
  campGroup('fra','archer',9,16,65,{tag:'south'});
  campHobs('fra',36,45,2);
  /* the royal battle and the household reserve come up in echelons, so the French cannot close
     the net with the whole host in the first minute */
  this.echelons=[
   {key:'royal',nat:'fra',t:240,units:[['swords',26,30,50,'royal'],['knight',9,30,54,'royal']],
    target:P(-8,50),note:'The royal battle comes up.'},
   /* the household reserve comes up well after the royal battle, not on its heels: the two
      waves landing together broke the English line before the player could answer either */
   {key:'fres',nat:'fra',t:600,units:[['swords',26,38,50,'fres'],['knight',9,38,54,'fres']],
    target:P(-8,50),note:'The royal household reserve enters the field.'}];
  if(AI('eng'))campHold([...tagged('lineN'),...tagged('lineS'),...tagged('lineC'),...tagged('archN'),...tagged('archS'),...tagged('archC'),heroOf('eng')]);
  if(AI('fra'))campHold([heroOf('fra'),...tagged('north'),...tagged('south')]);
  this.safe={eng:P(-38,50),fra:P(50,50)};
  this.rear={eng:P(-32,50),fra:P(50,50)};
  this.engZone=hywZone(-18,50,10);
  this.royal=hywZone(32,50,6);
  /* the withdrawal routes sit behind the English, clear of their start line: at -30 the reserve
     was already standing inside the northern zone and the French lost at t=1 */
  this.exitN=hywZone(-36,40,4);
  this.exitS=hywZone(-36,60,4);
  this.woodRoute=[P(-24,24),P(-8,24),P(8,30),P(20,40)];
  this.engArch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  this.royalN=tagged('royal').length;
  this.zones={exitN:{nat:'eng',zone:this.exitN,need:8},exitS:{nat:'eng',zone:this.exitS,need:8}}},
 keys(){return[[P(-18,50)[0],P(-18,50)[1],10],[P(32,50)[0],P(32,50)[1],8]]},
 /* The hill's cover is positional: it protects the central sector, not the whole line.
     That is what gives the French a real choice — batter the centre, or work round the lanes. */
 /* The hill is the whole battle: the English are outnumbered and win by making the French
    come up at them. The cover was 0.5 and the zone only 16 wide, which left the outer
    companies of the line exposed and let a Hard assault break the army in five minutes. */
 ground(x,y,u){const v=x+y;return (x-y<-12&&Math.abs(v-50)<20)?{taken:0.42,dmg:0.25,rng:1.5}:null},
 tick(t){
  const prince=heroOf('eng'),king=heroOf('fra');
  if(t>=aiT(120)&&campPhase(1,'The French attack through the vineyard lanes.')){
   if(AI('fra')){campRelease(tagged('north'));campOrder(tagged('north'),...P(-10,40))}}
  if(t>=aiT(240)&&once('south')){if(AI('fra')){campRelease(tagged('south'));campOrder(tagged('south'),...P(-10,60));campNote('The southern battle joins in.')}}
  if(AI('fra')&&t>60&&!CAMP.done.pursue){
   const c=centroid(tagged('lineC'));
   if(c&&c[0]-c[1]<-24){CAMP.done.pursue=true;campOrder([...tagged('royal'),...tagged('fres')],c[0],c[1]);
    campNote('The English centre gives ground. The French press into the gap.')}}
  if(t>=aiT(330)&&campPhase(2,'The English reserve moves through the woods.')){
   if(AI('eng')){campRelease(tagged('res'));campRoute(tagged('res'),this.woodRoute);
    campNote('The Black Prince’s reserve rides around the French flank.')}}
  if(t>=aiT(390)&&campPhase(3,'The reserve falls on the French royal contingent!')){
   if(AI('eng')&&king&&!king.dead){campOrder([...tagged('res'),...tagged('lineC')],king.x,king.y);
    campNote('The English drive at King John’s standard.')}}
  /* the royal battle and the household reserve arrive as echelons (this.echelons) */
  if(t>=aiT(420)&&campPhase(4,'The French press the centre.')){
   if(AI('fra')){const a=[...tagged('royal'),...tagged('fres')];campRelease(a);campOrder(a,...P(-8,50))}}
  if(AI('eng')&&prince&&!prince.dead&&campCount('fra',prince.x,prince.y,8)>=6&&once('resP')){
   campRelease(tagged('res'));campOrder(tagged('res'),prince.x,prince.y);campNote('The reserve is committed to save the Prince.')}
  if(AI('eng')&&!CAMP.done.rel){
   const lc=centroid([...tagged('lineN'),...tagged('lineS'),...tagged('lineC')]);
   if(lc&&campCount('fra',lc[0],lc[1],10)>=6){CAMP.done.rel=true;
    campRelease([...tagged('lineN'),...tagged('lineS'),...tagged('lineC')])}}
  if(AI('fra')&&king&&!king.dead&&campCount('eng',king.x,king.y,8)>=3&&once('kguard')){
   campOrder([...tagged('royal'),...tagged('fres')],king.x,king.y);campNote('The royal household closes around King John.')}},
 check(t){
  const S=CAMP.side,prince=heroOf('eng'),king=heroOf('fra');
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const engMor=campAvgMor('eng'),fraMor=campAvgMor('fra');
  if(S==='eng'){
   if(campWiped('fra'))return[true,'The French army routs. It is destroyed to the last man.'];
   if(heroDead('eng'))return[false,'The Black Prince has fallen or been taken.'];
   if(campBroken('eng'))return[false,'The Anglo-Gascon army breaks.'];
   if(king&&king.captured)return[true,'King John II is taken. The French host breaks.'];
   if(campBroken('fra'))return[true,'The French army routs.'];
   if(campHostBroken('fra'))return[true,'King John II has fallen.'];
   /* the English player's own survive-until clock: longer on Hard, not shorter */
   if(t>=holdFor(900)&&soldiersOf('eng').length>=20)return[true,'Nightfall. The French attacks have failed, and the English slip away.'];
   /* "preserve the force through the first assaults" is a real objective: a broken first stand
      loses the battle before the reserve can ride */
   if(t<240&&engLoss>=0.7)return[false,'The first assaults break the Anglo-Gascon army before the reserve can move.'];
   if(t>=deadline(1200))return[false,'French reinforcements arrive. The English are overwhelmed.']}
  else{
   if(campWiped('eng'))return[true,'The Anglo-Gascon army breaks. It is destroyed to the last man.'];
   /* the King is the player's own commander here: losing him is a defeat at once. The loss
      threshold belongs to the ENEMY king (Crécy as France), not to your own. */
   if(heroDead('fra'))return[false,'King John II has fallen or been taken. The royal army breaks.'];
   if(campBroken('fra'))return[false,'The French army routs.'];
   if(prince&&prince.captured)return[true,'The Black Prince is taken. The English capitulate.'];
   /* "block the withdrawal routes" is a real objective: let eight Englishmen hold an exit for ten
      seconds and they get away. A hold, not a head count, so a company passing through does not
      end the battle. */
   if(campZoneHold('exitN','eng',this.exitN,8,10)||campZoneHold('exitS','eng',this.exitS,8,10))
    return[false,'The English break out through the withdrawal routes.'];
   if(campBroken('eng'))return[true,'The Anglo-Gascon army breaks.'];
   if(campHostBroken('eng'))return[true,'The Black Prince has fallen.'];
   if(t>=deadline(1200))return[false,'The English slip away before the net closes.']}
  return null},
 status(t){
  const S=CAMP.side,prince=heroOf('eng'),king=heroOf('fra');
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  if(S==='eng')return[
   {s:`Preserve the army (${Math.round(engLoss*100)}% lost)`,bad:engLoss>=0.4},
   {s:`Repulse the French (${Math.round(fraLoss*100)}% lost)`,ok:campWonRow(/French army routs|King John II has fallen/)},
   /* the row must read the same rule the battle ends on: a rout wins without the capture, and
      killing the King is a rout. Capture is the better outcome, and it is the optional objective. */
   {s:king&&king.captured?'King John II is captured':(king&&king.dead?'King John II is slain':'Capture King John II, or rout the French army'),
    ok:campWonRow(/King John II is taken|French army routs|King John II has fallen/)},
   {s:'The Black Prince must survive',hero:'eng'},
   {s:`Or: hold until nightfall (${mmss(Math.max(0,holdFor(900)-t))} left)`,ok:campWinsBy(/nightfall/i)},
   {s:'Reserve through the woods',sub:1,ok:tagged('res').some(u=>king&&!king.dead&&dist2(u.x,u.y,king.x,king.y)<100)}];
  return[
   {s:`Contain the English (${campCount('eng',...this.engZone)} in their position)`,ok:campCount('eng',...this.engZone)>=8},
   /* the exits are a hold, not a head count: the row reads the same timer the defeat uses */
   {s:`Block the withdrawal routes (${Math.min(10,Math.max(CAMP.hold&&CAMP.hold.exitN||0,CAMP.hold&&CAMP.hold.exitS||0))}/10 s clear)`,
    ok:campCount('eng',...this.exitN)===0&&campCount('eng',...this.exitS)===0,
    bad:campZoneHold('exitN','eng',this.exitN,8,10)||campZoneHold('exitS','eng',this.exitS,8,10)},
   {s:prince&&prince.captured?'The Black Prince is captured':(prince&&prince.dead?'The Black Prince is slain':'Capture the Black Prince, or break the English army'),
    ok:campWonRow(/Black Prince is taken|Anglo-Gascon army breaks|Black Prince has fallen/)},
   {s:'King John II must survive',hero:'fra'},
   {s:'Keep the King above half strength',sub:1,ok:!!(king&&!king.dead&&king.hp>king.maxhp*0.5)}]},
 optional(t){
  const prince=heroOf('eng'),king=heroOf('fra');
  if(CAMP.side==='eng')return[
   {s:'Keep the Black Prince alive',ok:!!(prince&&!prince.dead&&!prince.captured)},
   {s:'Execute the reserve maneuver',ok:tagged('res').some(u=>king&&!king.dead&&dist2(u.x,u.y,king.x,king.y)<100)},
   {s:'Capture John II before the French army is routed',ok:!!(king&&king.captured)&&campLossPct('fra')<0.6}];
  return[
   {s:'Keep the King out of danger (above half strength)',ok:!!(king&&!king.dead&&!king.captured&&king.hp>king.maxhp*0.5)},
   {s:'Preserve half of the royal household troops',ok:tagged('royal').length>=Math.ceil(this.royalN*0.5)},
   {s:'Win without heavy losses in the vineyards (under 40%)',ok:campLossPct('fra')<0.4}]},
 hints:{eng:[{t:'The hedges break up the French attack. Hold the lanes, then send your reserve through the woods to the royal standard.',tg:m=>({w:m.woodRoute[1]})}],
  fra:[{t:'The English are cornered but dangerous. Keep the King back, and do not let the reserve reach him.',tg:()=>({grp:tagged('royal')})}]}},

/* 3. Agincourt, 25 October 1415 (English victory) */
{name:'Agincourt',date:'25 October 1415',place:'Near Agincourt, Artois',winner:'eng',morale:true,fatigue:true,ammo:240,mud:true,stakes:3,holdAcq:true,hpMul:2.2,sideBonus:{eng:1.3},defender:'eng',aiDefBonus:1.1,
 hist:'On 25 October 1415 Henry V’s exhausted English army, blocked near Agincourt, used longbows and stakes in a narrow muddy field. The French men-at-arms attacked in dense columns and were broken. The English won a decisive victory.',
 after:'Henry V went on to conquer Normandy and was recognised as heir to the French throne in 1420. He died in 1422, and the war continued for another generation.',
 eng:{goal:'Hold the narrow field against overwhelming odds',
  brief:['You are King Henry V. Your army is exhausted, outnumbered, and blocked near Agincourt.',
   'The field is narrow and the recent rain has turned the ploughed ground to mud. Your archers are the core of the army.',
   'Advance to a defensible position, plant stakes, and let the French come to you. The mud will slow their men-at-arms and break up their formations.',
   'Hold the line, protect the baggage, and counterattack when the French are disordered. Henry V must survive.'],
  obj:['Protect Henry V.',
   'Hold a defensible position with 12 soldiers for 30 seconds.',
   'Rout the French army.',
   'Protect the baggage train.'],
  opt:['Keep Henry V above 60% strength.','Preserve a majority of your archers.','Keep the French out of the baggage train.','Finish with arrows remaining.']},
 fra:{goal:'Break the English position and take Henry V',
  brief:['You are Charles d’Albret, Constable of France. Your army is larger, but the English are entrenched in a narrow muddy field.',
   'Do not send the whole host into one congested column. Attack the flanks in turn, and keep the Constable and the royal standard back.',
   'The English archers can punish a disorderly assault. Use the woods for local positioning, but do not try to march through them.',
   'Break the English position and force Henry V to surrender or withdraw.'],
  obj:['Break the English defensive position.',
   'Disrupt the English archers.',
   'Force Henry V’s army to surrender or withdraw.',
   'Protect Charles d’Albret.'],
  opt:['Preserve half of the French knights.','Keep French losses under 45%.','Win before 10:00.','Protect the Constable’s standard.']},
 build(){
  campTerrain((u,v)=>{
   if(u<-34||u>34)return{t:0};
   if(u>-8&&u<12&&v>30&&v<80)return{t:6};   /* the ploughed mud */
   if(u<-12)return{t:1};                    /* the firm English ground */
   if(u>14)return{t:1};                     /* the French start */
   return{t:0}});
  /* the baggage train: scenery, not a target */
  const[bx,by]=P(-34,50);
  const bag=mkBuilding(CAMP.team.eng,'house',Math.floor(bx)-1,Math.floor(by)-1,true);
  bag.name='Baggage Train';bag.scenery=true;CAMP.baggage=[bx,by];
  /* the archers' stakes, already planted in front of the line */
  for(const v of[40,50,60]){const[x,y]=P(-10,v);
   const b=mkBuilding(CAMP.team.eng,'palisade',Math.floor(x),Math.floor(y),true);b.name='Stakes'}
  /* the woods close both edges of the field (after the buildings, so no tree grows on them) */
  campWood(-30,55,4,30,40);campWood(30,55,4,30,40);
  /* England */
  CAMP.heroes.eng=campHero('eng','Henry V',-30,50,'swords');
  campGroup('eng','swords',12,-32,50,{tag:'guard'});
  campLeader('eng','Duke of Gloucester',-16,40,{tag:'north'});
  campLeader('eng','Earl of Oxford',-16,60,{tag:'south'});
  campGroup('eng','swords',18,-14,40,{tag:'lineN',brace:true});
  campGroup('eng','swords',16,-14,50,{tag:'lineC',brace:true});
  campGroup('eng','swords',18,-14,60,{tag:'lineS',brace:true});
  campGroup('eng','archer',16,-18,40,{tag:'archN'});
  campGroup('eng','archer',16,-18,50,{tag:'archC'});
  campGroup('eng','archer',16,-18,60,{tag:'archS'});
  campGroup('eng','knight',8,-24,50,{tag:'res'});
  campGroup('eng','swords',10,-26,50,{tag:'res'});
  /* France */
  CAMP.heroes.fra=campHero('fra','Charles d’Albret',26,50,'knight');
  campLeader('fra','Duke of Orléans',20,35,{tag:'north'});
  campLeader('fra','Duke of Bourbon',20,65,{tag:'south'});
  campGroup('fra','archer',10,14,35,{tag:'north'});
  campGroup('fra','archer',10,14,65,{tag:'south'});
  campGroup('fra','swords',20,18,35,{tag:'north'});
  campGroup('fra','swords',20,18,65,{tag:'south'});
  campGroup('fra','knight',10,24,35,{tag:'north'});
  campGroup('fra','knight',10,24,65,{tag:'south'});
  /* the centre, the reserve and the rearguard come up in echelons: the French host at Agincourt
     arrived in successive battles, and it is what keeps the field from being decided in a minute */
  this.echelons=[
   {key:'center',nat:'fra',t:240,units:[['swords',22,18,50,'center']],
    target:P(-6,50),note:'The French centre comes up.'},
   {key:'fres',nat:'fra',t:450,units:[['swords',18,30,50,'fres'],['knight',7,30,54,'fres']],
    target:P(-6,50),note:'The French reserve enters the field.'},
   {key:'rear',nat:'fra',t:660,units:[['swords',20,36,50,'frR'],['knight',7,36,56,'frR']],
    target:P(-6,50),note:'The French rearguard comes up.'}];
  if(AI('eng'))campHold([...tagged('lineN'),...tagged('lineC'),...tagged('lineS'),...tagged('archN'),...tagged('archC'),...tagged('archS'),heroOf('eng')]);
  if(AI('fra'))campHold([heroOf('fra'),...tagged('north'),...tagged('south')]);
  this.safe={eng:P(-36,50),fra:P(34,50)};
  this.rear={eng:P(-30,50),fra:P(36,50)};
  this.engZone=hywZone(-14,50,8);
  this.bag=hywZone(-34,50,5);
  this.engArch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  this.fraKnight=[...tagged('north'),...tagged('south')].filter(u=>u.type==='knight').length;
  this.zones={bag:{nat:'fra',zone:this.bag,need:5},line:{nat:'eng',zone:this.engZone,need:12}}},
 keys(){return[[CAMP.baggage[0],CAMP.baggage[1],8],[P(-14,50)[0],P(-14,50)[1],10]]},
 ground(x,y,u){
  if(onMud(x,y))return{taken:1.1};                                      /* disordered in the mud */
  if(x-y<-12)return{taken:0.7,dmg:0.2,rng:1.5};                          /* the firm English ground */
  return null},
 tick(t){
  const henry=heroOf('eng'),alb=heroOf('fra');
  /* the van closes to its staging ground but does not charge alone: at Agincourt the French
     attacks went in one after another and were shot to pieces, and the AI should not repeat it */
  if(t>=aiT(120)&&campPhase(1,'The French van closes on the English line.')){
   if(AI('fra')){campRelease([...tagged('north'),...tagged('south')]);
    campOrder([...tagged('north'),...tagged('south')],...P(4,40),false)}}
  if(t>=aiT(300)&&campPhase(2,'The French press both flanks together.')){
   if(AI('fra')){campOrder(tagged('north'),...P(-4,38));campOrder(tagged('south'),...P(-4,62))}}
  /* the centre closes on the English line once it is up */
  if(t>=aiT(330)&&campPhase(3,'The French centre closes on the English line.')){
   if(AI('fra'))campOrder([...tagged('center'),...tagged('fres')],...P(-10,50))}
  /* the centre, the reserve and the rearguard arrive as echelons (this.echelons) */
  if(t>=aiT(420)&&campPhase(4,'The French men-at-arms wade into the mud.')){
   if(AI('fra')){
    const n=campCount('fra',...P(0,38),4),s=campCount('fra',...P(0,62),4);
    const route=n<=s?P(-4,38):P(-4,62);
    const a=[...tagged('center'),...tagged('fres')];campRelease(a);campOrder(a,route[0],route[1])}}
  /* a French army whose morale has gone pulls back to reform rather than feeding the mud */
  if(AI('fra')&&t>=aiT(480)&&campAvgMor('fra')<0.4&&once('regroup')){
   campOrder([...tagged('north'),...tagged('south'),...tagged('center'),...tagged('fres')],...P(30,50),false);
   campNote('The French regroup.')}
  if(AI('eng')&&t>aiT(120)&&campAvgMor('fra')<0.45&&once('counter')){
   campRelease([...tagged('res'),...tagged('lineC')]);campOrder([...tagged('res'),...tagged('lineC')],...P(0,50));
   campNote('The English counterattack into the disordered French.')}
  if(AI('eng')&&!CAMP.done.rel){
   const lc=centroid([...tagged('lineN'),...tagged('lineC'),...tagged('lineS')]);
   if(lc&&campCount('fra',lc[0],lc[1],10)>=6){CAMP.done.rel=true;
    campRelease([...tagged('lineN'),...tagged('lineC'),...tagged('lineS')])}}
  if(AI('eng')&&campCount('fra',...this.bag)>=3&&once('bag')){
   campOrder(tagged('res'),...this.bag);campNote('The English reserve turns to save the baggage.')}
  if(AI('fra')&&alb&&!alb.dead&&campCount('eng',alb.x,alb.y,8)>=3&&once('kguard')){
   campOrder(tagged('fres'),alb.x,alb.y);campNote('The French reserve closes on the Constable.')}},
 check(t){
  const S=CAMP.side,henry=heroOf('eng'),alb=heroOf('fra');
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const engMor=campAvgMor('eng'),fraMor=campAvgMor('fra');
  if(S==='eng'){
   if(campWiped('fra'))return[true,'The French army is destroyed to the last man.'];
   if(heroDead('eng'))return[false,'King Henry V has fallen.'];
   if(campBroken('eng'))return[false,'The English army breaks.'];
   if(campZoneHold('bag','fra',this.bag,5,25))return[false,'The French have taken the baggage train.'];
   /* "hold a defensible position" is a real objective: pushed off it, the English lose */
   if(campCount('eng',...this.engZone)<6&&engLoss>=0.3)return[false,'The English are driven off their position.'];
   if(campBroken('fra'))return[true,'The French army’s morale collapses. It breaks.'];
   if(campHostBroken('fra'))return[true,'Charles d’Albret has fallen. The French host breaks.'];
   if(t>=deadline(1200))return[false,'The English army is spent. It surrenders.']}
  else{
   if(campWiped('eng'))return[true,'The English army breaks. It is destroyed to the last man.'];
   if(heroDead('fra'))return[false,'Charles d’Albret has fallen.'];
   if(campBroken('fra'))return[false,'The French army routs.'];
   if(campBroken('eng'))return[true,'The English army breaks.'];
   if(campHostBroken('eng'))return[true,'King Henry V has fallen.'];
   /* "disrupt the archers" gates the breakthrough rather than being a faster way to win */
   if(campCount('eng',...this.engZone)<6&&engLoss>=0.3&&
      soldiersOf('eng').filter(u=>u.type==='archer').length<=Math.ceil(this.engArch*0.5))
    return[true,'The English archers are broken, and the position falls.'];
   if(t>=deadline(1200))return[false,'The English slip away before the French can close.']}
  return null},
 status(t){
  const S=CAMP.side,henry=heroOf('eng'),alb=heroOf('fra');
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const arch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  const ammo=soldiersOf('eng').filter(u=>u.type==='archer').reduce((a,u)=>a+(u.ammo||0),0);
  if(S==='eng')return[
   {s:'King Henry V must survive',hero:'eng'},
   {s:`Hold the position (${campCount('eng',...this.engZone)}/12 for 30 s)`,ok:campZoneHold('line','eng',this.engZone,12,30)},
   {s:`Rout the French (${Math.round(fraLoss*100)}% lost, morale ${Math.round(campAvgMor('fra')*100)}%)`,ok:campWonRow(/French army|Charles d’Albret/)},
   {s:`Arrows left: ${ammo}`,bad:ammo<=0},
   {s:'Keep the French out of the baggage',sub:1,ok:campCount('fra',...this.bag)===0}];
  return[
   {s:`Break the position (${campCount('eng',...this.engZone)}/6 English there)`,ok:campCount('eng',...this.engZone)<6},
   {s:`Disrupt the archers (${this.engArch-arch}/${Math.ceil(this.engArch*0.5)})`,ok:arch<=Math.ceil(this.engArch*0.5)},
   {s:'Force Henry V to surrender or withdraw',ok:campWonRow(/English army breaks|Henry V has fallen|archers are broken/)},
   {s:'Charles d’Albret must survive',hero:'fra'},
   {s:'Keep half the knights',sub:1,ok:[...tagged('north'),...tagged('south')].filter(u=>u.type==='knight').length>=Math.ceil(this.fraKnight*0.5)}]},
 optional(t){
  const henry=heroOf('eng'),alb=heroOf('fra');
  const arch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  const ammo=soldiersOf('eng').filter(u=>u.type==='archer').reduce((a,u)=>a+(u.ammo||0),0);
  if(CAMP.side==='eng')return[
   {s:'Keep Henry V above 60% strength',ok:!!(henry&&!henry.dead&&henry.hp>henry.maxhp*0.6)},
   {s:'Preserve a majority of your archers',ok:arch>=Math.ceil(this.engArch*0.5)},
   {s:'Keep the French out of the baggage train',ok:campCount('fra',...this.bag)===0},
   {s:'Finish with arrows remaining',ok:ammo>0}];
  return[
   {s:'Preserve half of the French knights',ok:[...tagged('north'),...tagged('south')].filter(u=>u.type==='knight').length>=Math.ceil(this.fraKnight*0.5)},
   {s:'Keep French losses under 45%',ok:campLossPct('fra')<0.45},
   {s:'Win before 10:00',ok:CAMP.t<600},
   {s:'Protect the Constable’s standard',ok:!!(alb&&!alb.dead)}]},
 hints:{eng:[{t:'The mud slows heavy foot. Keep your archers on the firm ground and let the French come to you.',tg:m=>({w:P(-14,50)})}],
  fra:[{t:'Do not send the whole host into one muddy column. Attack the flanks in turn, and keep the Constable back.',tg:()=>({grp:tagged('center')})}]}},

/* 4. Formigny, 15 April 1450 (French victory) */
{name:'Formigny',date:'15 April 1450',place:'Near Formigny, Normandy',winner:'fra',morale:true,mud:true,holdAcq:true,hpMul:2.2,sideBonus:{fra:1.15},defender:'eng',aiDefBonus:1.0,
 hist:'On 15 April 1450 an English army under Thomas Kyriell, marching to relieve Normandy, was caught near Formigny by a larger French force under the Comte de Clermont. The English were taken on the march and had no time to plant their usual stakes; they formed up with a brook at their backs and beat off the first attacks. Two French culverins were then brought up and broke the English line; the English stormed and captured the guns, but before they could turn them, Arthur de Richemont arrived with a fresh force and broke the disordered English against the brook. Kyriell was taken.',
 after:'The defeat destroyed the last English field army in Normandy. Caen and the remaining strongholds fell within months, and by 1453 England held only Calais.',
 eng:{goal:'Hold the field, then take the French guns',
  brief:['You are Sir Thomas Kyriell. Your army is marching to relieve Normandy and has been caught near Formigny by a larger French force.',
   'Your position is strong: a low ridge behind hedges, with the longbows on the crest and a brook at your back. You were caught on the march — there was no time to plant the archers’ stakes, so the hedges are all the cover you have.',
   'The brook meadows behind you are deep mud. Men driven back into them are slowed and disordered, and that is where Richemont’s horse will try to finish you.',
   'They have brought two bombards. If the guns come into range they will break your line — the answer is to storm them, as your men did in the end.',
   'Hold the ridge, take the guns, and break the French before Richemont brings up his fresh force. No relief is coming for you. Kyriell must live.'],
  obj:['Hold the ridge: the French must not break through and hold the crest (12 soldiers for 30 seconds) once your army has lost 40% of its men.',
   'Take or spike both French bombards.',
   'Break the French army, or hold until nightfall (15 minutes).',
   'Protect Sir Thomas Kyriell.'],
  opt:['Keep 60% of your archers alive.','Spike both guns before the French relief arrives.','Keep your losses under 45%.']},
 fra:{goal:'Break the English with your guns, then hold them',
  brief:['You are the Comte de Clermont. Your army is larger, but the English hold a strong ridge behind hedges and their longbows sweep the approach. They had no time to plant stakes; the hedges are their only cover.',
   'Do not feed your men uphill into the bows. Bring the two bombards into range and let the guns do the work.',
   'The English will come for the guns — they did. Keep a reserve ready to save them, and do not let the bombards be spiked.',
   'Their back is to a brook, and the meadows there are deep mud. Drive them into it and they will not reform.',
   'Break the English line. Arthur de Richemont is marching to join you; his force will arrive in time.'],
  obj:['Bring the bombards into range and bombard the English line.',
   'Break the English position.',
   'Keep both bombards from being spiked.',
   'Protect the Comte de Clermont.'],
  opt:['Preserve both bombards.','Keep half of the royal reserve alive.','Win before Richemont’s relief force arrives.']},
 build(){
  campTerrain((u,v)=>{
   if(u<-37&&u>-48)return{t:6};               /* the brook meadow at the English back: deep mud */
   if(u<-34)return{t:0};
   if(u<-10)return{t:1};                       /* the English ridge */
   if(u>-6&&u<8)return{t:1};                   /* the open slope below it */
   return{t:0}});
  /* hedges across the English front, with two gaps the French must choose between */
  campWood(-12,38,7,0.7,10);campWood(-12,62,7,0.7,10);
  campWood(-12,50,3,0.7,6);
  /* the village of Formigny, scenery, on the French right */
  const[vx,vy]=P(26,72);
  const vil=mkBuilding(CAMP.team.fra,'house',Math.floor(vx)-1,Math.floor(vy)-1,true);
  vil.name='Formigny';vil.scenery=true;
  /* England */
  CAMP.heroes.eng=campHero('eng','Sir Thomas Kyriell',-30,50,'swords');
  campGroup('eng','swords',12,-32,50,{tag:'guard'});
  campLeader('eng','Sir Matthew Gough',-16,40,{tag:'north'});
  campLeader('eng','Sir Henry Norbury',-16,60,{tag:'south'});
  campGroup('eng','swords',16,-14,40,{tag:'lineN',brace:true});
  campGroup('eng','swords',16,-14,50,{tag:'lineC',brace:true});
  campGroup('eng','swords',16,-14,60,{tag:'lineS',brace:true});
  /* billmen in the front rank: the English answer to French men-at-arms, and what let them
     hold the first attacks (pikes are x3 against knights) */
  campGroup('eng','pike',10,-12,40,{tag:'lineN'});
  campGroup('eng','pike',10,-12,50,{tag:'lineC'});
  campGroup('eng','pike',10,-12,60,{tag:'lineS'});
  campGroup('eng','archer',14,-17,40,{tag:'archN'});
  campGroup('eng','archer',14,-17,50,{tag:'archC'});
  campGroup('eng','archer',14,-17,60,{tag:'archS'});
  campGroup('eng','knight',8,-26,50,{tag:'res'});
  campGroup('eng','swords',8,-28,50,{tag:'res'});
  campHobs('eng',-34,44,2);
  /* France: the battle, the two bombards, and the reserve */
  CAMP.heroes.fra=campHero('fra','Comte de Clermont',30,50,'knight');
  campLeader('fra','Comte de Richemont',34,62,{tag:'royal'});
  campGroup('fra','swords',18,22,40,{tag:'north'});
  campGroup('fra','swords',18,22,60,{tag:'south'});
  campGroup('fra','archer',10,18,40,{tag:'north'});
  campGroup('fra','archer',10,18,60,{tag:'south'});
  /* ten knights, not sixteen: sixteen outclassed the English line outright and the first
     assault broke it before the guns could matter */
  campGroup('fra','knight',5,28,40,{tag:'north'});
  campGroup('fra','knight',5,28,60,{tag:'south'});
  /* the two bombards, on the French left, where they can be brought to bear on the ridge */
  const g1=campUnit('fra','cannon',...P(20,34),{tag:'gun1'});
  const g2=campUnit('fra','cannon',...P(20,44),{tag:'gun2'});
  g1.name='Bombard';g2.name='Bombard';
  CAMP.guns=[g1,g2];
  /* Richemont's relief force comes up late, as it did */
  this.echelons=[
   {key:'relief',nat:'fra',t:600,units:[['swords',20,40,50,'relief'],['knight',8,40,54,'relief']],
    target:P(6,50),note:'Richemont’s relief force arrives!'}];
  if(AI('eng'))campHold([...tagged('lineN'),...tagged('lineC'),...tagged('lineS'),...tagged('archN'),...tagged('archC'),...tagged('archS'),heroOf('eng')]);
  if(AI('fra'))campHold([heroOf('fra'),...tagged('north'),...tagged('south'),g1,g2]);
  this.safe={eng:P(-36,50),fra:P(36,50)};
  this.rear={eng:P(-30,50),fra:P(38,50)};
  this.ridge=hywZone(-24,50,4);
  this.engZone=hywZone(-14,50,8);
  this.gunZone=hywZone(20,39,7);
  this.engArch=soldiersOf('eng').filter(u=>u.type==='archer').length;
  this.gunN=2;
  this.royalN=tagged('royal').length;
  this.zones={ridge:{nat:'fra',zone:this.ridge,need:12},gun:{nat:'eng',zone:this.gunZone,need:6}}},
 keys(){return[[P(20,39)[0],P(20,39)[1],9],[P(-14,50)[0],P(-14,50)[1],10]]},
 ground(x,y,u){const su=x-y;
  if(onMud(x,y))return{taken:1.1};                                    /* disordered in the brook mud */
  if(su<-10&&su>-34)return{rng:1.5,taken:0.65,dmg:0.25};   /* the ridge: cover and height for the bows */
  if(su>6)return{taken:1.05};                             /* the open slope the French must cross */
  return null},
 tick(t){
  const guns=CAMP.guns||[],alive=guns.filter(g=>g&&!g.dead);
  /* The spike zone follows the guns. It used to be fixed at their starting ground, but the guns
     are ordered up to P(2,39) at 150 s, which left the zone about twelve tiles behind them: the
     English could stand on the guns and never satisfy it. */
  if(alive.length){this.gunZone[0]=alive[0].x;this.gunZone[1]=alive[0].y}
  /* The guns come up to within range of the ridge and open fire. They have to close to about
     eight tiles: at their starting ground they were twenty-one tiles off and never fired a shot,
     which quietly turned the mission into a plain melee the English lost. */
  if(t>=aiT(150)&&campPhase(1,'The French bombards come up and open fire.')){
   if(AI('fra')){campRelease(alive);campOrder(alive,...P(2,39),false)}}
  /* the French battle advances behind the guns */
  if(t>=aiT(300)&&campPhase(2,'The French battle advances on the ridge.')){
   if(AI('fra')){const a=[...tagged('north'),...tagged('south')];campRelease(a);
    campOrder(tagged('north'),...P(-8,40));campOrder(tagged('south'),...P(-8,60))}}
  /* the English sally at the guns, as they did, once the bombardment has told */
  if(AI('eng')&&t>=aiT(240)&&alive.length&&!CAMP.done.sally){
   const g=alive[0];if(g&&campCount('fra',g.x,g.y,10)<=6){CAMP.done.sally=true;
    campRelease([...tagged('res'),...tagged('lineC')]);
    campOrder([...tagged('res'),...tagged('lineC')],g.x,g.y);
    campNote('The English storm the guns!')}}
  /* A gun the English hold for six seconds is spiked. The flag is per gun, not per battle: a
     single CAMP.done.spiked meant the second bombard could only ever be destroyed in combat, so
     "spike both guns" was unreachable. */
  if(alive.length&&campZoneHold('gun','eng',this.gunZone,6,6)){
   const g=alive.find(x=>!x.spiked);
   if(g){g.spiked=true;g.hp=0;kill(g);CAMP.hold.gun=0;   /* the next gun needs its own six seconds */
    campNote('The English have spiked a bombard!')}}
  /* the French keep a company at the guns */
  if(AI('fra')&&alive.length&&campCount('eng',alive[0].x,alive[0].y,8)>=3&&once('gunsave')){
   campOrder([...tagged('royal'),...tagged('north')],alive[0].x,alive[0].y);
   campNote('The French reserve moves to save the guns.')}
  /* the English reserve goes where the line is thinnest */
  if(AI('eng')&&!CAMP.done.resP&&t>=aiT(60)){
   const sectors=[['lineN',P(-12,40)],['lineC',P(-12,50)],['lineS',P(-12,60)]];
   let worst=null,bn=1e9;
   for(const[tag,p]of sectors){const n=campCount('eng',p[0],p[1],7);if(n<bn){bn=n;worst=p}}
   if(worst&&bn<8){CAMP.done.resP=true;campRelease(tagged('res'));campOrder(tagged('res'),worst[0],worst[1]);
    campNote('The English reserve moves to the threatened sector.')}}
  if(AI('fra')&&t>=aiT(420)&&!campBroken('fra')){
   const c=centroid(soldiersOf('fra'))||P(20,50);
   campDrive('fra',()=>campNearestFoe('fra',c),4,18)}},
 check(t){
  const S=CAMP.side,guns=CAMP.guns||[],alive=guns.filter(g=>g&&!g.dead);
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const engMor=campAvgMor('eng'),fraMor=campAvgMor('fra');
  if(S==='eng'){
   if(campWiped('fra'))return[true,'The French army is destroyed to the last man.'];
   if(heroDead('eng'))return[false,'Sir Thomas Kyriell has fallen.'];
   if(campBroken('eng'))return[false,'The English army breaks.'];
   if(campZoneHold('ridge','fra',this.ridge,12,30)&&engLoss>=0.4)return[false,'The French have taken the ridge, and the English line breaks.'];
   if(campBroken('fra'))return[true,'The French army’s morale collapses. It withdraws.'];
   if(campHostBroken('fra'))return[true,'The Comte de Clermont has fallen. The French host breaks.'];
   if(t>=holdFor(900)&&soldiersOf('eng').length>=20)return[true,'Nightfall. The English still hold the ridge.']}
  else{
   if(campWiped('eng'))return[true,'The English army is destroyed to the last man.'];
   if(heroDead('fra'))return[false,'The Comte de Clermont has fallen.'];
   if(campBroken('fra'))return[false,'The French army routs.'];
   if(campBroken('eng'))return[true,'The English line breaks.'];
   if(campHostBroken('eng')&&engLoss>=0.35)return[true,'Sir Thomas Kyriell has fallen, and the English host breaks.'];
   if(t>=deadline(900))return[false,'Nightfall. The French army withdraws.']}
  return null},
 status(t){
  const S=CAMP.side,guns=CAMP.guns||[],alive=guns.filter(g=>g&&!g.dead);
  const engLoss=campLossPct('eng'),fraLoss=campLossPct('fra');
  const fraOnRidge=campCount('fra',...this.ridge);
  if(S==='eng')return[
   {s:`Hold the ridge (French on it: ${fraOnRidge}/12)`,bad:fraOnRidge>=7},
   {s:`Take or spike the bombards (${this.gunN-alive.length}/${this.gunN})`,ok:alive.length===0},
   {s:`Break the French army (${Math.round(fraLoss*100)}% lost, morale ${Math.round(campAvgMor('fra')*100)}%)`,ok:campWonRow(/French army|Clermont/)},
   {s:`Or: hold until nightfall (${mmss(Math.max(0,holdFor(900)-t))} left)`,ok:campWinsBy(/nightfall/i)},
   {s:'Sir Thomas Kyriell must survive',hero:'eng'},
   {s:'Keep 60% of your archers',sub:1,ok:soldiersOf('eng').filter(u=>u.type==='archer').length>=Math.ceil(this.engArch*0.6)}];
  return[
   {s:`Bombard the line (${this.gunN-alive.length}/${this.gunN} guns lost)`,bad:alive.length<this.gunN},
   {s:`Break the English position (${Math.round(engLoss*100)}% lost)`,ok:campWonRow(/English line breaks|English army is destroyed|Kyriell/)},
   {s:`Keep both bombards (${alive.length}/${this.gunN})`,ok:alive.length===this.gunN},
   {s:'The Comte de Clermont must survive',hero:'fra'},
   {s:'Keep half the royal reserve',sub:1,ok:tagged('royal').length>=Math.ceil(this.royalN*0.5)}]},
 optional(t){
  const guns=CAMP.guns||[],alive=guns.filter(g=>g&&!g.dead);
  if(CAMP.side==='eng')return[
   {s:'Keep 60% of your archers alive',ok:soldiersOf('eng').filter(u=>u.type==='archer').length>=Math.ceil(this.engArch*0.6)},
   /* spiked, not merely destroyed: shooting a bombard to pieces is the primary objective, and
      this optional one is for taking the guns intact and driving the spike in */
   {s:'Spike both guns before the relief arrives',ok:guns.length>0&&guns.every(g=>g&&g.spiked)&&!CAMP.done.ech_relief},
   {s:'Keep your losses under 45%',ok:campLossPct('eng')<0.45}];
  return[
   {s:'Preserve both bombards',ok:alive.length===this.gunN},
   {s:'Keep half of the royal reserve alive',ok:tagged('royal').length>=Math.ceil(this.royalN*0.5)},
   {s:'Win before Richemont’s relief force arrives',ok:campWinsBy(/English line breaks|English army is destroyed|Kyriell/)&&!CAMP.done.ech_relief}]},
 hints:{eng:[{t:'The guns will break your line. Storm them with your reserve before they do.',tg:()=>({w:P(20,39)})},
   {t:'Your back is to the brook. Men pushed into the mud are slow and disordered — keep the line off it.',tg:()=>({w:P(-40,50)})}],
  fra:[{t:'Bring the bombards into range and let them work. Keep a company ready to save them.',tg:()=>({grp:tagged('gun1')})},
   {t:'Their back is to the brook. Drive them into the mud and they will not reform.',tg:()=>({w:P(-40,50)})}]}}
];

/* Small helpers used by the mission data above. They are called after the game has initialised. */
function hywZone(u,v,r){const p=P(u,v);return[p[0],p[1],r]}
