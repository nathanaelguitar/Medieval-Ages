#!/bin/bash
# Mounted shooters v1 (Castle Age, the Stable) on the Spark: the Mounted Crossbowman (`mxbow`, every civ but England) and
# England's Mounted Longbowman (`mlong`), both on the hobelar's garron, plus a riderless pony (`pony`) that stands beside a
# dismounted Mounted Longbowman. The knight / hobelar pipeline (run_knight_v1.sh, run_hobelar_v1.sh): no new horse.
#   pony     the hobelar's TRELLIS.2 garron (art/models/hobelar_v1/pony_{blue,red}.glb), re-rigged by rig_quadruped.py --knight
#            with --rear 0: it stands still under the shot (the hobelar's toss is a spear jab), and its attack clip is the
#            crossbow's 2.0 s cooldown (48 frames at 24 fps). One horse rig serves both riders and the riderless pony.
#   xbrider  Codex A-pose views (art/source/mounted, prompts/_xb.txt: kettle hat, mail coif, dark padded jack with mail
#            sleeves, short team tabard, bolt case on the right hip, sword), red views by red_views.py, TRELLIS.2 through
#            trellis_units_v1.sh xbrider. Clips: idle / walk seated with the crossbow carried across the body (the foot
#            crossbowman's carry); attack = the foot crossbowman's tracked shoot-and-span clip (crossbow_v1/motion/
#            attack_clip.json, from the user's Gemini video: aim, loose at 0.125, lower, span, lay a bolt, raise) on the
#            saddle: the legs keyed to the seat, the stoop of the span cut to a lean over the pommel (he spans against the
#            saddle, as in art/source/castle_age/ref/mounted_crossbowman_ref.mp4); death: thrown, the crossbow let go.
#   lbrider  Codex A-pose views (prompts/_lb.txt: the Longbowman look, kettle hat, mail coif and sleeves, team surcoat with
#            three gold lions, arrow bag, sword), TRELLIS.2 through trellis_units_v1.sh lbrider. Clips: idle / walk seated
#            with the longbow held upright in the left hand; death: thrown, the bow let go. No attack clip is baked: he
#            dismounts to shoot, and the game draws the foot Longbowman (archer set) with the riderless pony beside him.
#   rig_knight.py puts each rider on the pony; bake_sprites.py bakes mxbow, mlong and pony (blue + red: make_team_masks.py
#   needs the red pair; only blue ships, red is pruned to runtime-tint masks).
#   cd ~/medieval && bash art/source/mounted/gen_all.sh                    # Codex views (+ red_views.py)
# v1 as shipped (2026-10-19) was textured from the FRONT views only (VIEWS=front: TRELLIS.2 fills in the sides and back): Codex
# hung on the Spark after the two fronts. With all four views in gen/, re-run the whole thing without VIEWS for a better back.
#   cd ~/medieval && VIEWS=front bash art/pipeline/run_mounted_v1.sh
#   cd ~/medieval && bash art/pipeline/run_mounted_v1.sh 2>&1 | tee art/out/mounted_v1/run.log
#   STAGES=riderrig,combine bash art/pipeline/run_mounted_v1.sh          # iterate on the clips (diag filmstrips)
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
LOCK="flock $HOME/fasth3_promo.lock nice -n 10"
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-trellis,horse,riderrig,combine,bake,previews}
SETS=${SETS:-mxbow,mlong,pony}
DRY=${DRY:-}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
hasset() { [[ ",$SETS," == *",$1,"* ]]; }
H=art/models/hobelar_v1; V=art/models/mounted_v1; OUT=art/out/mounted_v1; MAA=art/out/man_at_arms_v4/motion
XBM=art/out/crossbow_v1/motion
mkdir -p $V $OUT/previews $OUT/motion

if has trellis; then
echo "== riders: TRELLIS.2 (trellis_units_v1.sh xbrider lbrider)"; T0=$(date +%s)
for U in ${RIDERS:-xbrider lbrider}; do
    $LOCK bash art/pipeline/trellis_units_v1.sh $U
    cp art/models/${U}_v1/${U}_blue.glb art/models/${U}_v1/${U}_red.glb $V/
done
echo "   riders: $(( $(date +%s) - T0 ))s"
fi

if has horse; then
echo "== horse: the hobelar's garron, standing under the shot (rig_quadruped.py --knight --rear 0)"; T0=$(date +%s)
$B --python art/pipeline/rig_quadruped.py -- --body $H/pony_blue.glb --alt red=$H/pony_red.glb --height ${HORSE_H:-3.7} --yaw ${YAW:-0} \
    --knight --leg-z ${LEGZ:-0.08} --poll ${POLL:-0.5} --saddle-y ${SADDLE_Y:-0.4} --gallop-frames 10 --attack-frames 48 --rear 0 \
    --out $V/horse_rig.blend --diag $OUT/previews/horse 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   horse: $(( $(date +%s) - T0 ))s"
fi

D="python3 art/pipeline/derive_clip.py --hold-phase 0"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0 --set retarget.foot_lock=false --set retarget.ground_clamp=false --set retarget.pelvis_yaw_deg=0 --set retarget.chest_yaw_deg=0"
SPREAD=${SPREAD:-20}; TH=${TH:-55}; KN=${KN:-58}
SEAT="--curve thigh_L=0:$TH,1:$TH --curve thigh_R=0:$TH,1:$TH --curve knee_L=0:$KN,1:$KN --curve knee_R=0:$KN,1:$KN --curve foot_L=0:12,1:12 --curve foot_R=0:12,1:12 --curve thigh_spread_L=0:$SPREAD,1:$SPREAD --curve thigh_spread_R=0:$SPREAD,1:$SPREAD"
# death (both riders): struck, thrown from the saddle (rig_knight.py moves him off the horse), lying on his back
DEATH="--cycle 1.6667 --no-loop --set retarget.hold_s=0 $ABS \
    --curve thigh_L=0:$TH,0.18:$TH,0.55:84,1:88 --curve thigh_R=0:$TH,0.18:$TH,0.55:80,1:86 \
    --curve knee_L=0:$KN,0.18:$KN,0.55:12,1:6 --curve knee_R=0:$KN,0.18:$KN,0.55:16,1:8 \
    --curve foot_L=0:12,1:0 --curve foot_R=0:12,1:0 \
    --curve thigh_spread_L=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6 --curve thigh_spread_R=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6 \
    --curve torso=0:2,0.14:-24,0.3:-40,0.6:-86,1:-90 \
    --curve upperarm_R=0:22,0.14:70,0.5:110,1:150 --curve elbow_R=0:70,0.14:30,1:10 \
    --curve upperarm_L=0:14,0.14:50,0.5:80,1:100 --curve elbow_L=0:76,0.3:40,1:20 \
    --curve arm_yaw_R=0:-10,1:0 --curve arm_yaw_L=0:-14,1:0 --curve head_yaw=0:0,1:0"
if has riderrig && hasset mxbow; then
echo "== Mounted Crossbowman rider: seated clips + rig"; T0=$(date +%s)
# the foot crossbowman's two-handed carry (run_crossbow_v1.sh CARRY): right hand on the grip at the belly, left on the fore-stock
CARRY="--curve upperarm_R=0:18,1:18 --curve elbow_R=0:62,1:62 --curve arm_yaw_R=0:${CY_R:-28},1:${CY_R:-28} \
 --curve upperarm_L=0:${CU_L:-30},1:${CU_L:-30} --curve elbow_L=0:${CE_L:-80},1:${CE_L:-80} --curve arm_yaw_L=0:${CY_L:-4},1:${CY_L:-4}"
$D --base $MAA/walk_clip.json --out $OUT/motion/xb_idle.json --cycle 3.0 --loop $ABS $SEAT $CARRY \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/xb_walk.json --cycle 0.4167 --loop $ABS $SEAT $CARRY \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
# attack: the foot clip's arms, hands and crossbow attitude as tracked; legs on the seat; the span's deep stoop to the stirrup
# becomes a lean over the pommel (he spans against the saddle), upright to aim and loose
python3 art/pipeline/derive_clip.py --base $XBM/attack_clip.json --out $OUT/motion/xb_attack.json $ABS $SEAT \
    --curve "torso=0:${AIM_T:-4},0.125:${AIM_T:-4},0.19:6,0.3:${SPAN_T:-26},0.36:${SPAN_T:-26},0.62:${SPAN_T:-26},0.7:16,0.8:8,0.94:${AIM_T:-4},1:${AIM_T:-4}" \
    --curve "pelvis_yaw=0:0,1:0" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/xb_death.json $DEATH
XB=${XB:-size=2.1;span=0.95}
$B --python art/pipeline/rig_body.py -- \
    --body $V/xbrider_blue.glb --alt red=$V/xbrider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/xb_idle.json \
    --clip walk=$OUT/motion/xb_walk.json --clip attack=$OUT/motion/xb_attack.json --clip death=$OUT/motion/xb_death.json \
    --prop "name=crossbow;as=xbow_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$XB" \
    --prop "name=crossbow;as=xbow_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;along=0.5;pos=${APOS:-0,0,0.06};dir=0,-1,0;edge=1,0,0;$XB" \
    --prop "name=crossbow;as=xbow_down;bone=Biped_hand_R;clips=death;at=death:0;along=0.5;pos=${CPOS:-0,0,0};dir=${CDIR:-0.62,-0.3,0.72};edge=${CEDGE:-0.75,0,-0.65};$XB" \
    --out $V/xbrider_rig.blend --diag $OUT/previews/xbrider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   xbrider: $(( $(date +%s) - T0 ))s"
fi
if has riderrig && hasset mlong; then
echo "== Mounted Longbowman rider: seated clips + rig"; T0=$(date +%s)
# right hand on the reins at the pommel, left hand forward and low holding the longbow upright by the grip
LARMS="--curve upperarm_R=0:20,1:20 --curve elbow_R=0:72,1:72 --curve arm_yaw_R=0:-12,1:-12 --curve upperarm_L=0:${LU_L:-24},1:${LU_L:-24} --curve elbow_L=0:${LE_L:-58},1:${LE_L:-58} --curve arm_yaw_L=0:${LY_L:--18},1:${LY_L:--18}"
$D --base $MAA/walk_clip.json --out $OUT/motion/lb_idle.json --cycle 3.0 --loop $ABS $SEAT $LARMS \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/lb_walk.json --cycle 0.4167 --loop $ABS $SEAT $LARMS \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
$D --base $MAA/walk_clip.json --out $OUT/motion/lb_death.json $DEATH
BOW=${BOW:-size=4.0}
$B --python art/pipeline/rig_body.py -- \
    --body $V/lbrider_blue.glb --alt red=$V/lbrider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/lb_idle.json \
    --clip walk=$OUT/motion/lb_walk.json --clip attack=$OUT/motion/lb_idle.json --clip death=$OUT/motion/lb_death.json \
    --prop "name=bow;as=bow_up;bone=Biped_hand_L;clips=idle|walk|attack;at=idle:0;pos=${BPOS:-0,0,0};dir=${BDIR:-0,-0.12,1};edge=${BEDGE:-0,-1,0};$BOW" \
    --prop "name=bow;as=bow_down;bone=Biped_hand_L;clips=death;at=death:0;pos=${BPOS:-0,0,0};dir=${BDIR:-0,-0.12,1};edge=${BEDGE:-0,-1,0};$BOW" \
    --out $V/lbrider_rig.blend --diag $OUT/previews/lbrider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
echo "   lbrider: $(( $(date +%s) - T0 ))s"
fi

if has combine; then
for S in mxbow mlong; do hasset $S || continue
R=$([ $S = mxbow ] && echo xbrider || echo lbrider); DROP=$([ $S = mxbow ] && echo xbow_down || echo bow_down)
IMP=""; if [ $S = mxbow ]; then IMP="--impact 0.125"; fi   # the loose (the horse clip's own impact is the hobelar's jab, 0.5)
echo "== $S: rider on the pony (rig_knight.py)"; T0=$(date +%s)
$B $V/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/${R}_rig.blend --out $V/${S}_rig.blend \
    --seat-drop ${SEAT_DROP:-0.3} --seat-fwd ${SEAT_FWD:-0} --fall-to=${FALL_TO:--1.7,1.6} --drop $DROP --drop-at 0.1 $IMP \
    --diag $OUT/previews/$S 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine $S: $(( $(date +%s) - T0 ))s"
done
fi

if has bake; then
for S in mxbow mlong pony; do hasset $S || continue
echo "== bake $S"; T0=$(date +%s); O=art/out/${S}_v1; mkdir -p $O
[ -z "$DRY" ] && rm -rf $O/sprites $O/sprites@2x $O/_tiles
case $S in
  mxbow) BL=$V/mxbow_rig.blend; CL="--clip idle=12:${CELL_IDLE:-140} --clip walk=12:${CELL_WALK:-146} --clip attack=16:${CELL_ATTACK:-150} --clip death=12:${CELL_DEATH:-150}";;
  mlong) BL=$V/mlong_rig.blend; CL="--clip idle=12:${CELL_IDLE:-150} --clip walk=12:${CELL_WALK:-150} --clip death=12:${CELL_DEATH:-160}";;
  pony)  BL=$V/horse_rig.blend; CL="--clip idle=${PONY_FRAMES:-8}:${CELL_PONY:-120}";;
esac
$B $BL --python art/pipeline/bake_sprites.py -- \
    --name $S --teams blue,red $CL \
    --size 72 --supersample 2 --out $O --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake $S: $(( $(date +%s) - T0 ))s"
done
fi

if has previews; then
echo "== previews"; T0=$(date +%s)
for S in mxbow mlong; do hasset $S || continue; O=art/out/${S}_v1
    for clip in $([ $S = mxbow ] && echo attack death || echo death); do
        python3 art/pipeline/clip_contact.py --name $S --sprites $O/sprites --clip $clip --out $OUT/previews/${S}_${clip}_contact.png
    done
    for clip in idle walk $([ $S = mxbow ] && echo attack) death; do
        python3 art/pipeline/walk_gif.py --sprites $O/sprites --name $S --team blue --clip $clip --dirs 1,0,7 --zoom 3 --out $OUT/previews/${S}_${clip}_blue.gif
    done
done
python3 art/pipeline/lineup.py --out $OUT/previews/lineup.png \
    --unit "archer=art/out/archer_v1/sprites@2x" --unit "hobelar=art/out/hobelar_v1/sprites@2x" \
    --unit "mxbow=art/out/mxbow_v1/sprites@2x" --unit "mlong=art/out/mlong_v1/sprites@2x" --unit "pony=art/out/pony_v1/sprites@2x" || true
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_mounted_v1 ($STAGES; $SETS)"
