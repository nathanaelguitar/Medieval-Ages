#!/bin/bash
# Halberdier v1 (the Pikeman's Imperial upgrade, docs/IMPERIAL_AGE.md) on the Spark, in its own copy of the repo pipeline
# (~/wt/halberdier), never in ~/medieval.
# Body   TRELLIS.2 from four Codex image-generation A-pose views in art/source/halberdier/gen (steel burgonet with a
#        team-colour plume, steel breastplate and tassets, pauldrons and vambraces over a slashed doublet in team colour;
#        hose and boots), the monk recipe: python3 art/source/halberdier/red_views.py, then
#        M=~/wt/halberdier bash art/pipeline/trellis_units_v1.sh halberdier   (INF_SRC has `halberdier`).
# Rig    rig_body.py through rig_halberdier.py (procedural halberd: ash shaft, langets, crescent axe blade, top spike, rear
#        fluke, iron shoe), clips derived (derive_clip.py) from the man-at-arms v4 / condottiero curves, no video:
#   idle    halberd upright at his right side, butt on the ground, left arm relaxed
#   walk    the march with the halberd carried upright in the right hand (butt lifted)
#   attack  two-handed overhead chop: the halberd rises over the right shoulder, drives down forward; 12 frames, impact = frame 6
#   death   the man-at-arms death; the halberd is let go and falls beside him
# Baked with the man-at-arms v4 camera / lighting / contrast / scale (14.34 px/unit); idle 12, walk 12, attack 12, death 12.
#   rsync -a --exclude __pycache__ art/pipeline/ spark:wt/halberdier/art/pipeline/
#   rsync -a art/source/halberdier/ spark:wt/halberdier/art/source/halberdier/
#   ssh spark '~/bin/spark-claim -n "medieval halberdier" -d "halberdier rig+bake" -m 16 -g -- bash ~/wt/halberdier/art/source/halberdier/run_halberdier_v1.sh'
#   STAGES=extract,rig ...     # clips + diag filmstrips only
set -e
M=${M:-$HOME/wt/halberdier}; cd $M
V4=$HOME/medieval/art/models/man_at_arms_v4; V=art/models/halberdier_v1; OUT=art/out/halberdier_v1
MAA=art/out/man_at_arms_v4/motion
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-extract,rig,bake,previews}
DRY=${DRY:-}
HEIGHT=${HEIGHT:-4.2}
BODY=${BODY:-$V/halberdier}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
mkdir -p $V/_cache $V/alt $OUT/previews $OUT/motion
cp -n $V4/_cache/biped.glb $V/_cache/ 2>/dev/null || true
ABS='--set retarget.arm_mode="absolute" --set retarget.shield_mode="absolute"'
# the carry hand: right hand at the hip, the shaft vertical (the prop dir is world +Z at hand pitch SP)
SU_R=${SU_R:-8}; SE_R=${SE_R:-28}; SY_R=${SY_R:-0}; SP=${SP:-90}
HAL_R="--curve upperarm_R=0:$SU_R,1:$SU_R --curve elbow_R=0:$SE_R,1:$SE_R --curve arm_yaw_R=0:$SY_R,1:$SY_R --hand-pitch R=0:$SP,1:$SP"
REST_L="--curve upperarm_L=0:${RU_L:-8},1:${RU_L:-8} --curve elbow_L=0:${RE_L:-26},1:${RE_L:-26}"

if has extract; then
echo "== 1. clips (derived; no video)"
python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --out $OUT/motion/walk_clip.json $ABS $HAL_R \
    --scale upperarm_L=${WSW:-0.8}
python3 art/pipeline/derive_clip.py --base $MAA/idle_clip.json --out $OUT/motion/idle_clip.json $ABS $HAL_R $REST_L
# attack: phase 0 the idle carry (shaft vertical, hand pitch SP = 90 = shaft up); 0.2 the halberd rises back over the
# shoulder, left hand joins (pitch ${WP} tips the head back); 0.35 the head high; 0.5 impact (head forward and low,
# arms extended, the body driving down); 0.66 follow-through low; 0.84 lifting; 1 carried again.
# hand pitch: shaft angle from forward-horizontal = pitch (90 = up, 0 = level forward, > 90 = tipped back)
python3 art/pipeline/derive_clip.py --base $MAA/attack_clip.json --out $OUT/motion/attack_clip.json $ABS \
    --cycle ${CYCLE:-1.3} --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:$SU_R,0.18:${WU:-120},0.34:${WU2:-118},0.44:95,0.5:${IU:-66},0.66:${FU:-42},0.84:${RU:-40},1:$SU_R" \
    --curve "elbow_R=0:$SE_R,0.18:${WE:-80},0.34:48,0.44:24,0.5:${IE:-12},0.66:${FE:-16},0.84:${RE:-60},1:$SE_R" \
    --curve "arm_yaw_R=0:$SY_R,0.18:${WY:--10},0.34:-10,0.5:-10,0.66:-10,1:$SY_R" \
    --hand-pitch "R=0:$SP,0.18:${WP:-165},0.34:${WP2:-140},0.44:80,0.5:${IP:-28},0.66:${FP:-10},0.84:${RP:-60},1:$SP" \
    --curve "upperarm_L=0:${RU_L:-8},0.12:60,0.18:${WUL:-118},0.34:112,0.44:90,0.5:${IUL:-64},0.66:${FUL:-36},0.84:20,1:${RU_L:-8}" \
    --curve "elbow_L=0:${RE_L:-26},0.12:70,0.18:${WEL:-84},0.34:52,0.44:28,0.5:${IEL:-16},0.66:20,0.84:35,1:${RE_L:-26}" \
    --curve "arm_yaw_L=0:0,0.12:-30,0.18:${WYL:--46},0.34:-44,0.5:-40,0.66:-40,0.84:-12,1:0" \
    --curve "chest_yaw=0:0,0.18:${WC:--12},0.5:${IC:-8},0.66:10,0.84:4,1:0" \
    --curve "pelvis_yaw=0:0,0.18:-5,0.5:4,0.66:5,1:0" \
    --curve "torso=0:6,0.18:${WT:--2},0.34:4,0.5:${IT:-22},0.66:${FT:-26},0.84:12,1:6"
# attack2: the diagonal two-handed THRUST of the owner's attack reference (the spike forward from a wide braced stance), derived from
# the pikeman's brace / thrust curves (run_pike_v1.sh): phase 0 = the braced idle, impact at 0.5 (frame 6 of 12), 1.3 s.
python3 art/pipeline/derive_clip.py --base $OUT/motion/walk_clip.json --out $OUT/motion/brace_clip.json \
    --hold-phase 0 --cycle 3.6 --loop \
    --curve "thigh_L=0:22,1:22" --curve "knee_L=0:28,0.25:30,0.5:28,0.75:30,1:28" --curve "foot_L=0:0,1:0" \
    --curve "thigh_R=0:-14,1:-14" --curve "knee_R=0:8,0.25:10,0.5:8,0.75:10,1:8" --curve "foot_R=0:0,1:0" \
    --curve "torso=0:12,0.25:13.5,0.5:12,0.75:13.5,1:12" \
    --curve "pelvis_yaw=0:-12,1:-12" --curve "chest_yaw=0:-6,1:-6" \
    --curve "head_yaw=0:6,1:6" \
    --curve "upperarm_R=0:15,0.25:16,0.5:15,0.75:16,1:15" --curve "elbow_R=0:45,1:45" \
    --curve "upperarm_L=0:50,0.25:51.5,0.5:50,0.75:51.5,1:50" --curve "elbow_L=0:30,1:30" \
    --curve "arm_yaw_L=0:-14,1:-14" \
    --set retarget.arm_mode='"absolute"' --set retarget.shield_mode='"absolute"' \
    --set retarget.torso_mode='"absolute"' --set retarget.torso_ref=0 --set retarget.head_counter=0.7 \
    --set retarget.foot_lock=true
python3 art/pipeline/derive_clip.py --base $OUT/motion/brace_clip.json --out $OUT/motion/attack2_clip.json \
    --hold-phase 0 --cycle 1.3 --loop --impact-phase 0.5 \
    --curve "upperarm_R=0:15,0.15:5.0,0.33:-10,0.42:25.8,0.5:55,0.62:55,1:15" \
    --curve "elbow_R=0:45,0.15:45.0,0.33:45,0.42:39.5,0.5:35,0.62:35,1:45" \
    --curve "wrist_R=0:0,0.15:5,0.33:12,0.42:-16.6,0.5:-40,0.62:-40,1:0" \
    --curve "upperarm_L=0:50,0.15:40.0,0.33:25,0.42:58.0,0.5:85,0.62:85,1:50" \
    --curve "elbow_L=0:30,0.15:33.2,0.33:38,0.42:21.5,0.5:8,0.62:8,1:30" \
    --curve "torso=0:12,0.15:8.8,0.33:4,0.42:15.0,0.5:24,0.62:24,1:12" \
    --curve "chest_yaw=0:-6,0.15:-8.4,0.33:-12,0.42:-2.1,0.5:6,0.62:6,1:-6" \
    --curve "thigh_L=0:22,0.15:20.8,0.33:19,0.42:26.1,0.5:32,0.62:32,1:22" \
    --curve "knee_L=0:28,0.15:26.8,0.33:25,0.42:33.2,0.5:40,0.62:40,1:28" \
    --curve "thigh_R=0:-14,0.15:-12.8,0.33:-11,0.42:-18.1,0.5:-24,0.62:-24,1:-14" \
    --curve "knee_R=0:8,0.15:9.2,0.33:11,0.42:7.1,0.5:4,0.62:4,1:8" \
    --curve "root_fwd=0:0,0.15:-0.1,0.33:-0.25,0.42:0.19,0.5:0.55,0.62:0.55,1:0" \
    --curve "head_yaw=0:6,1:6"
cp $MAA/death_clip.json $OUT/motion/death_clip.json
fi

if has rig; then
echo "== 2. rig"; T0=$(date +%s)
HAL=${HAL:-size=5.5;head=${HEAD:-1.0};radius=${HRAD:-0.085}}
EDGE=${EDGE:-0.78,-0.62,0}; AEDGE=${AEDGE:-0.15,-0.99,0}
$B --python art/source/halberdier/rig_halberdier.py -- \
    --body ${BODY}_blue.glb --alt red=${BODY}_red.glb --sword none --height $HEIGHT \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/idle_clip.json \
    --clip walk=$OUT/motion/walk_clip.json --clip attack=$OUT/motion/attack_clip.json --clip attack2=$OUT/motion/attack2_clip.json \
    --clip death=$OUT/motion/death_clip.json \
    --prop "name=halberd;as=hal_idle;bone=Biped_hand_R;clips=idle;at=idle:0;pos=${SPOS:-0.12,0,0};dir=0,0,1;edge=$EDGE;butt=${IBUTT:-2.34};$HAL" \
    --prop "name=halberd;as=hal_walk;bone=Biped_hand_R;clips=walk;at=walk:0;pos=${SPOS:-0.12,0,0};dir=${WDIR:-0,-0.08,1};edge=$EDGE;butt=${WBUTT:-2.05};$HAL" \
    --prop "name=halberd;as=hal_chop;bone=Biped_hand_R;clips=attack;at=attack:0;pos=${SPOS:-0.12,0,0};dir=0,0,1;edge=$AEDGE;butt=${ABUTT:-1.9};$HAL" \
    --prop "name=halberd;as=hal_thrust;bone=Biped_hand_R;clips=attack2;at=attack2:0;along=0.6;pos=0,0,0;dir=${TDIR:-0.37,-0.916,0.156};edge=${TEDGE:-0,0,1};butt=${TBUTT:-1.8};$HAL" \
    --prop "name=halberd;as=hal_down;bone=Biped_hand_R;clips=death;at=death:0;pos=0,0,0;dir=0,0,1;edge=$EDGE;drop=${DROP:-0.12};fall=${FALL:-0.3};rest=${DOWN_POS:--1.1,0.2,0.08};restdir=${DOWN_DIR:-0.15,-1,0};restedge=${DOWN_EDGE:-0,0.15,1};butt=${IBUTT:-2.34};$HAL" \
    --out $V/halberdier_rig.blend --diag $OUT/previews/rig_diag --strip-frames ${STRIP:-12} \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip|   frame)|Traceback|Error"
echo "   rig: $(( $(date +%s) - T0 ))s"
fi

if has bake; then
echo "== 3. bake"; T0=$(date +%s)
[ -z "$DRY" ] && rm -rf $OUT/sprites $OUT/sprites@2x $OUT/_tiles
$B $V/halberdier_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name halberdier --teams blue,red --clip idle=12:${CELL_IDLE:-104} --clip walk=12:${CELL_WALK:-104} \
    --clip attack=12:${CELL_ATTACK:-124} --clip attack2=12:${CELL_ATTACK:-124} --clip death=12:${CELL_DEATH:-112} \
    --size 72 --supersample 2 --out $OUT --px-per-unit 14.34 $DRY \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi

if has previews; then
echo "== 4. previews"; T0=$(date +%s)
[ -f $OUT/previews/body_textured.png ] || \
$B --python art/pipeline/preview_models.py -- --out $OUT/previews/body_textured.png --size 512 --samples 48 \
    --views "front,3/4,side,back" --mesh "blue team=${BODY}_blue.glb" --mesh "red team=${BODY}_red.glb" 2>&1 | tail -1
python3 art/pipeline/contact_sheet.py --name halberdier --out $OUT/previews/contact_sheet.png \
    --turnaround $OUT/previews/body_textured.png --rows "blue team,red team" --sprites $OUT/sprites
for clip in attack attack2 death; do
    python3 art/pipeline/clip_contact.py --name halberdier --sprites $OUT/sprites --clip $clip --out $OUT/previews/${clip}_contact.png
done
for team in blue red; do
    for clip in idle walk attack attack2 death; do
        python3 art/pipeline/walk_gif.py --sprites $OUT/sprites --name halberdier --team $team --clip $clip \
            --dirs 1,0,7 --zoom 3 --out $OUT/previews/${clip}_$team.gif
    done
done
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE run_halberdier_v1 ($STAGES)"
