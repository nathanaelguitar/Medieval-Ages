#!/bin/bash
# TRELLIS.2 bodies for the archer, the two villagers, the pikeman (`pike`, Castle Age), the crossbowman (`crossbow`, Castle Age), the knight's rider (`rider`), the hobelar's (`hobrider`) and the mounted shooters' (`xbrider`, `lbrider`: run_mounted_v1.sh) on the Spark (GPU half of run_archer_v1.sh /
# run_villagers_v1.sh). Same recipe as the man-at-arms v2 build (docker/trellis2/run_v2.sh): BiRefNet
# cut-outs of the four A-pose views per team, one shape from the blue front, one texture pass per
# view through the generation path, normal-weighted merge per team onto the shared UV mesh.
#   bash art/pipeline/trellis_units_v1.sh archer villager_m villager_f 2>&1 | tee ~/trellis2/units_v1.log
# The back views are NOT mirrored: unlike the man-at-arms generations, these back views already show
# the asymmetric details (archer quiver + tabard half, villager pouch/knife) on the physically
# correct side (checked against the front views). Props (bow, tools, basket) are procedural in
# rig_body.py, so no prop images go through TRELLIS.
set -e
# VIEWS: the A-pose views to texture from (default all four; VIEWS=front when only the front exists: TRELLIS.2 fills in the rest)
VIEWS=${VIEWS:-front back left right}
declare -A ANG=([front]=0 [back]=180 [left]=90 [right]=270)
T=~/trellis2; M=${M:-~/medieval}; HY=~/hunyuan3d/.venv/bin/python
SRC_OF() { case $1 in archer) echo $M/art/source/archer/gen;; pike) echo $M/art/source/pikeman/gen;; crossbow) echo $M/art/source/crossbow/gen;; rider) echo $M/art/source/knight/gen;; hobrider) echo $M/art/source/hobelar/gen;; xbrider|lbrider) echo $M/art/source/mounted/gen;; jnrider) echo $M/art/source/jinete/gen;; hcrider) echo $M/art/source/hand_cannoneer/gen;; villager_*) echo $M/art/source/villager/gen;; esac; }
PFX_OF() { case $1 in archer|pike|crossbow|hcrider) echo "";; rider|hobrider) echo "rider_";; xbrider) echo "xb_";; lbrider) echo "lb_";; jnrider) echo "jn_";; villager_m) echo "male_";; villager_f) echo "female_";; esac; }
# Castle Age infantry (run_longbow_v1.sh, run_maa_v5.sh, run_two_hander_v1.sh): the Longbowman, the 12th-century man-at-arms
# (Feudal) and the Two-Handed Swordsman; no prefix
INF_SRC() { case $1 in longbow) echo $M/art/source/longbow/gen;; maa5) echo $M/art/source/man_at_arms_v5/gen;; twohand) echo $M/art/source/two_hander/gen;; longsword) echo $M/art/source/longsword/gen;; berserker) echo $M/art/source/berserker/gen;; monk) echo $M/art/source/monk/gen;; halberdier) echo $M/art/source/halberdier/gen;; highlander) echo $M/art/source/highlander/gen;; esac; }
for U in "$@"; do
    SRC=$(INF_SRC $U); [ -n "$SRC" ] || SRC=$(SRC_OF $U); PFX=$(PFX_OF $U); W=/trellis2/work/$U; P=$W/prep
    mkdir -p $T/work/$U/prep $M/art/models/${U}_v1
    echo "== $U: cut-outs"; T0=$(date +%s)
    names=""
    for team in blue red; do for v in $VIEWS; do names="$names ${PFX}${team}_apose_$v"; done; done
    nice -n 10 $HY $T/prep_views.py --in $SRC --out $T/work/$U/prep $names
    echo "   prep: $(( $(date +%s) - T0 ))s"
    echo "== $U: shape from the blue front"; T0=$(date +%s)
    $T/run.sh python /trellis2/trellis_body.py shape --image $P/${PFX}blue_apose_front.png --out $W/shape --faces 40000
    echo "   shape: $(( $(date +%s) - T0 ))s"
    for team in blue red; do
        echo "== $U: texture passes, $team"; T0=$(date +%s)
        $T/run.sh python /trellis2/trellis_body.py texture --mesh $W/shape/uvmesh.pt --gen-slat $W/shape/shape_slat.pt \
            --raw $W/shape/raw.pt --out $W/tex_$team $(for v in $VIEWS; do echo --view $v=$P/${PFX}${team}_apose_$v.png; done)
        $T/run.sh python /trellis2/trellis_body.py merge --mesh $W/shape/uvmesh.pt --tex $W/tex_$team --raw $W/shape/raw.pt \
            --out $W/${U}_$team.glb $(for v in $VIEWS; do echo --view $v=${ANG[$v]}; done) --front-axis=-y \
            --saturation 1.3 --value 1.1
        cp $T/work/$U/${U}_$team.glb $M/art/models/${U}_v1/
        echo "   texture+merge $team: $(( $(date +%s) - T0 ))s"
    done
done
echo "DONE trellis_units_v1"
