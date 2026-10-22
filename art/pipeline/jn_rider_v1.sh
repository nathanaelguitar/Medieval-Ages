#!/bin/bash
# Jinete (Nasrid mounted javelin skirmisher) on the Spark — same recipe as run_mounted_v1.sh (mxbow/mlong):
#   clips     seated rider clips (derive_clip.py): reins + javelin carried low at the right thigh angled forward;
#             attack = 2.0 s cycle tracked from the reference video (gemini_generated_video_efd40114.mp4):
#             cocked high overhead -> whip forward and release at 0.125 (impact_frame=2) -> extended empty-handed
#             follow-through -> reach back to right-hip quiver -> draw fresh javelin up to overhead cocked stance.
#   riderrig  rig_body.py: javelins (`lance` prop, pennon off) in the right hand, the small `adarga` (`heater` prop,
#             shape=kite) on the left arm, no sword; detached quiver-shaft mesh islands bound to Biped_spine1 and
#             javelin_aim hidden during empty-handed follow-through (0.16..0.54).
#   combine   rig_knight.py on the shared garron horse_rig (mounted_v1) — NO re-rig of the horse; on death he lets
#             go of the javelins (javelin_down) at 0.1, impact 0.125 baked into the manifest.
#   bake      bake_sprites.py blue+red (make_team_masks.py needs the pair), the mounted unit's camera/size.
#   masks     make_team_masks.py jn --prune (red ships as runtime tint).
#   previews  attack/death contact sheets + idle/walk/attack gifs.
#   cd ~/medieval && bash art/pipeline/jn_rider_v1.sh                    # all stages
#   cd ~/medieval && STAGES=clips bash art/pipeline/jn_rider_v1.sh      # cheap clip iteration
# Every GPU / Blender run takes the shared lock (~/fasth3_promo.lock) and runs niced.
set -e
M=$HOME/medieval; cd $M
B="flock $HOME/fasth3_promo.lock docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -v $M:/work medieval-blender nice -n 10 blender --background"
LIGHT="--sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 --world-strength 0.55 --world-color 0.6,0.72,0.95 --shadow-pass --shadow-samples 32 --shadow-opacity 0.4"
STAGES=${STAGES:-clips,riderrig,combine,bake,masks,previews}
has() { [[ ",$STAGES," == *",$1,"* ]]; }
V=art/models/jinete_v1; MV=art/models/mounted_v1; OUT=art/out/jinete_v1; MAA=art/out/man_at_arms_v4/motion; XBM=art/out/crossbow_v1/motion
mkdir -p $OUT/previews $OUT/motion
D="python3 art/pipeline/derive_clip.py --base $MAA/walk_clip.json --hold-phase 0"
ABS="--set retarget.arm_mode=\"absolute\" --set retarget.shield_mode=\"absolute\" --set retarget.torso_mode=\"absolute\" --set retarget.torso_ref=0 --set retarget.head_counter=0 --set retarget.foot_lock=false --set retarget.ground_clamp=false --set retarget.pelvis_yaw_deg=0 --set retarget.chest_yaw_deg=0"
SPREAD=${SPREAD:-20}; TH=${TH:-55}; KN=${KN:-58}
SEAT="--curve thigh_L=0:$TH,1:$TH --curve thigh_R=0:$TH,1:$TH --curve knee_L=0:$KN,1:$KN --curve knee_R=0:$KN,1:$KN --curve foot_L=0:12,1:12 --curve foot_R=0:12,1:12 --curve thigh_spread_L=0:$SPREAD,1:$SPREAD --curve thigh_spread_R=0:$SPREAD,1:$SPREAD"
DEATH="--cycle 1.6667 --no-loop --set retarget.hold_s=0 $ABS \
    --curve thigh_L=0:$TH,0.18:$TH,0.55:84,1:88 --curve thigh_R=0:$TH,0.18:$TH,0.55:80,1:86 \
    --curve knee_L=0:$KN,0.18:$KN,0.55:12,1:6 --curve knee_R=0:$KN,0.18:$KN,0.55:16,1:8 \
    --curve foot_L=0:12,1:0 --curve foot_R=0:12,1:0 \
    --curve thigh_spread_L=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6 --curve thigh_spread_R=0:$SPREAD,0.2:$SPREAD,0.6:8,1:6 \
    --curve torso=0:2,0.14:-24,0.3:-40,0.6:-86,1:-90 \
    --curve upperarm_R=0:22,0.14:70,0.5:110,1:150 --curve elbow_R=0:70,0.14:30,1:10 \
    --curve upperarm_L=0:14,0.14:50,0.5:80,1:100 --curve elbow_L=0:76,0.3:40,1:20 \
    --curve arm_yaw_R=0:-10,1:0 --curve arm_yaw_L=0:-14,1:0 --curve head_yaw=0:0,1:0"
if has clips; then
echo "== jinete rider clips (total pitch = upperarm+elbow+wrist, 90 = levelled)"; T0=$(date +%s)
# idle: javelin carried low at the right thigh angled forward, left arm holding the adarga across the chest
$D --out $OUT/motion/jn_idle.json --cycle 3.0 --loop $ABS $SEAT \
    --curve "upperarm_R=0:12,1:12" --curve "elbow_R=0:56,1:56" --curve "arm_yaw_R=0:-8,1:-8" \
    --curve "upperarm_L=0:24,1:24" --curve "elbow_L=0:58,1:58" --curve "arm_yaw_L=0:-18,1:-18" \
    --curve "torso=0:2,0.5:3.5,1:2" --curve "head_yaw=0:0,0.35:0,0.45:18,0.65:18,0.75:0,1:0"
# walk: the garron's gait, javelin carried low at the right thigh
$D --out $OUT/motion/jn_walk.json --cycle 0.4167 --loop $ABS $SEAT \
    --curve "upperarm_R=0:12,1:12" --curve "elbow_R=0:56,1:56" --curve "arm_yaw_R=0:-8,1:-8" \
    --curve "upperarm_L=0:24,1:24" --curve "elbow_L=0:58,1:58" --curve "arm_yaw_L=0:-18,1:-18" \
    --curve "torso=0:10,0.5:14,1:10" --curve "head_yaw=0:0,1:0"
# attack: 2.0 s cycle tracked from gemini_generated_video_efd40114.mp4:
# high overhead cocked stance (0) -> whip forward over the shoulder (0.0625) -> release at 0.125 (impact_frame=2)
# -> extended empty-handed follow-through pointing at the target (0.19..0.31) -> reach back to right-hip quiver (0.55)
# -> draw fresh javelin up from quiver and raise overhead into cocked stance (0.68..1.0).
python3 art/pipeline/derive_clip.py --base $XBM/attack_clip.json --out $OUT/motion/jn_attack.json \
    --cycle 2.0 --loop --impact-phase 0.125 $ABS $SEAT \
    --curve "upperarm_R=0:115,0.0625:98,0.125:78,0.19:74,0.31:64,0.44:12,0.55:-28,0.68:42,0.81:96,0.92:112,1:115" \
    --curve "elbow_R=0:68,0.0625:52,0.125:22,0.19:16,0.31:22,0.44:50,0.55:45,0.68:72,0.81:74,0.92:70,1:68" \
    --hand-pitch "R=0:98,0.0625:95,0.125:92,0.19:84,0.31:86,0.44:50,0.55:35,0.68:78,0.81:104,0.92:100,1:98" \
    --curve "arm_yaw_R=0:14,0.0625:6,0.125:-4,0.19:-10,0.31:-8,0.44:-4,0.55:12,0.68:14,0.81:16,0.92:15,1:14" \
    --curve "upperarm_L=0:38,0.0625:30,0.125:22,0.25:18,0.5:22,0.75:34,1:38" \
    --curve "elbow_L=0:58,0.125:52,0.25:50,0.5:56,0.75:58,1:58" \
    --curve "arm_yaw_L=0:-18,0.125:-12,0.25:-10,0.5:-18,1:-18" \
    --curve "torso=0:-6,0.0625:2,0.125:10,0.19:16,0.31:15,0.44:6,0.55:10,0.68:4,0.81:-4,0.92:-6,1:-6" \
    --curve "chest_yaw=0:-18,0.0625:-4,0.125:12,0.19:20,0.31:16,0.44:4,0.55:-10,0.68:-12,0.81:-16,1:-18" \
    --curve "pelvis_yaw=0:-6,0.0625:-1,0.125:5,0.19:8,0.31:6,0.55:-4,0.81:-6,1:-6" \
    --curve "head_yaw=0:12,0.0625:2,0.125:-8,0.19:-12,0.31:-10,0.55:6,0.81:10,1:12"
# death: struck, thrown from the saddle (rig_knight.py moves him off the horse, javelins let go)
$D --out $OUT/motion/jn_death.json $DEATH
echo "   clips: $(( $(date +%s) - T0 ))s"
fi
if has riderrig; then
echo "== jinete rider: body rig (javelins in the right hand, adarga on the left)"; T0=$(date +%s)
JAV="size=2.1;radius=0.09;pennon=0;grip=0.35;along=0.55"
ADV="size=1.6;shape=kite"
$B --python art/pipeline/rig_body.py -- \
    --body $V/jnrider_blue.glb --alt red=$V/jnrider_red.glb --sword none --height ${RIDER_H:-4.2} \
    --clip base=art/source/zeroad_clips/biped/citizen/idle_relax_f.dae --clip idle=$OUT/motion/jn_idle.json \
    --clip walk=$OUT/motion/jn_walk.json --clip attack=$OUT/motion/jn_attack.json --clip death=$OUT/motion/jn_death.json \
    --prop "name=lance;as=javelin_carry;bone=Biped_hand_R;clips=idle|walk;at=idle:0;pos=0,0,0;dir=${JDIR:-0.08,-0.96,-0.25};edge=${JEDGE:-1,0,0};$JAV" \
    --prop "name=lance;as=javelin_aim;bone=Biped_hand_R;clips=attack;at=attack:0.125;pos=0,0,0.05;dir=0,-1,0;edge=1,0,0;$JAV" \
    --prop "name=lance;as=javelin_down;bone=Biped_hand_R;clips=death;at=death:0;pos=0,0,0;dir=${JDIR:-0.08,-0.96,-0.25};edge=${JEDGE:-1,0,0};$JAV" \
    --prop "name=heater;as=adarga_carry;bone=Biped_hand_L;clips=idle|walk|attack;at=idle:0;along=${ALONG:-0.45};pos=${AP:-0.18,0,0};dir=${ADIR:-0.35,-0.90,0.25};edge=${AEDGE:--0.25,-0.32,-0.91};$ADV" \
    --prop "name=heater;as=adarga_down;bone=Biped_hand_L;clips=death;at=death:0;along=${ALONG:-0.45};pos=${AP:-0.18,0,0};dir=${ADIR:-0.35,-0.90,0.25};edge=${AEDGE:--0.25,-0.32,-0.91};$ADV" \
    --out $V/jnrider_rig.blend --diag $OUT/previews/jnrider_diag --strip-frames 12 \
    2>&1 | grep -E "^==|^   (rest|ground|frame|props|prop|strip|clip)|Traceback|Error"
cat > $V/_fix_quiver.py << 'PYEOF'
import bpy, numpy as np
from mathutils import kdtree

body = bpy.data.objects["Body"]
me = body.data
n = len(me.vertices)
v_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices])
kd = kdtree.KDTree(n)
for i, v in enumerate(me.vertices):
    kd.insert(v.co, i)
kd.balance()
adj = [set() for _ in range(n)]
for e in me.edges:
    u, w = e.vertices
    adj[u].add(w); adj[w].add(u)
for i, v in enumerate(me.vertices):
    for (_, j, _) in kd.find_range(v.co, 1e-4):
        if i != j:
            adj[i].add(j); adj[j].add(i)

visited = [False]*n
islands = []
for i in range(n):
    if visited[i]: continue
    stack = [i]; visited[i] = True; comp = []
    while stack:
        cur = stack.pop(); comp.append(cur)
        for nb in adj[cur]:
            if not visited[nb]:
                visited[nb] = True; stack.append(nb)
    islands.append(comp)

islands.sort(key=len, reverse=True)
rebound = 0
for comp in islands[1:]:
    pts = v_co[comp]
    for vg in body.vertex_groups:
        vg.remove(comp)
    target = "Biped_head" if pts[:,2].min() > 3.5 else "Biped_spine1"
    body.vertex_groups[target].add(comp, 1.0, "REPLACE")
    rebound += len(comp)

chest_quiver = [i for i in range(n) if -0.58 <= v_co[i,0] <= -0.10 and v_co[i,1] < -0.17 and 2.2 <= v_co[i,2] <= 3.55]
for vg in body.vertex_groups:
    if vg.name in ("Biped_arm_R", "Biped_forearm_R", "Biped_hand_R", "Biped_finger_R", "Biped_fingertip_R", "Biped_thigh_R"):
        vg.remove(chest_quiver)
body.vertex_groups["Biped_spine1"].add(chest_quiver, 1.0, "REPLACE")
print(f"Rebound {rebound} sub-island verts and {len(chest_quiver)} front-chest quiver verts to Biped_spine1")

jav = bpy.data.objects.get("javelin_aim")
if jav is not None:
    act = bpy.data.actions["clip_attack"]
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    for f in range(f0, f1 + 1):
        ph = (f - f0) / max(1, (f1 - f0))
        s = 0.0001 if (0.16 <= ph <= 0.54) else 1.0
        jav.scale = (s, s, s)
        jav.keyframe_insert("scale", frame=f)
    if jav.animation_data and jav.animation_data.action:
        act_j = jav.animation_data.action
        fcs = act_j.fcurves if hasattr(act_j, "fcurves") else [fc for layer in act_j.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"

bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
PYEOF
$B $V/jnrider_rig.blend --python $V/_fix_quiver.py 2>&1 | grep -E "Rebound|Keyed|Traceback|Error"
echo "   riderrig: $(( $(date +%s) - T0 ))s"
fi
if has combine; then
echo "== jinete: rider on the garron (rig_knight.py)"; T0=$(date +%s)
$B $MV/horse_rig.blend --python art/pipeline/rig_knight.py -- --rider $V/jnrider_rig.blend --out $V/jinete_rig.blend \
    --seat-drop ${SEAT_DROP:-0.3} --seat-fwd 0 --fall-to=-1.7,1.6 --drop javelin_down --drop-at 0.1 --impact 0.125 \
    --diag $OUT/previews/jinete 2>&1 | grep -E "^==|^   |Traceback|Error"
echo "   combine: $(( $(date +%s) - T0 ))s"
fi
if has bake; then
echo "== bake jn"; T0=$(date +%s); O=art/out/jn_v1; mkdir -p $O
rm -rf $O/sprites $O/sprites@2x $O/_tiles
$B $V/jinete_rig.blend --python art/pipeline/bake_sprites.py -- \
    --name jn --teams blue,red \
    --clip idle=12:140 --clip walk=12:146 --clip attack=16:150 --clip death=12:150 \
    --size 72 --supersample 2 --out $O --px-per-unit 14.34 \
    $LIGHT --contrast 0.35 2>&1 | grep -E "^==|span|clip |prop|second|wrote|Traceback|Error"
echo "   bake: $(( $(date +%s) - T0 ))s"
fi
if has masks; then
echo "== team masks"; T0=$(date +%s)
python3 art/pipeline/make_team_masks.py jn --prune || true
echo "   masks: $(( $(date +%s) - T0 ))s"
fi
if has previews; then
echo "== previews"; T0=$(date +%s); O=art/out/jn_v1
python3 art/pipeline/clip_contact.py --name jn --sprites $O/sprites --clip attack --out $OUT/previews/jn_attack_contact.png || true
python3 art/pipeline/clip_contact.py --name jn --sprites $O/sprites --clip death --out $OUT/previews/jn_death_contact.png || true
for clip in idle walk attack; do
    python3 art/pipeline/walk_gif.py --sprites $O/sprites --name jn --team blue --clip $clip --dirs 1,0,7 --zoom 3 --out $OUT/previews/jn_${clip}_blue.gif || true
done
printf 'jn' > $OUT/previews/_bake_stamp
echo "   previews: $(( $(date +%s) - T0 ))s"
fi
echo "DONE jn_rider ($STAGES)"
