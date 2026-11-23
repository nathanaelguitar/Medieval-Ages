#!/bin/bash
# harbor_art_run.sh NAME [ref...]: one codex imagegen call; output gen/NAME.png
export PATH=/home/linuxbrew/.linuxbrew/bin:$PATH
H=$HOME/wt/harbor_art; name=$1; shift; imgs=(); for r in "$@"; do imgs+=(-i "$H/$r"); done
mkdir -p $H/gen/$name; cd $H/gen/$name
cat $H/prompts/$name.txt | codex exec --skip-git-repo-check --sandbox workspace-write - "${imgs[@]}" > log.txt 2>&1
ls -la $H/gen/$name
