#!/bin/bash
cd ~/wt/stakes/art/source/buildings/gen
timeout 900 /home/linuxbrew/.linuxbrew/bin/codex exec --skip-git-repo-check --sandbox workspace-write "$(cat ../prompts/bld_stakes.txt)" -i bld_palisade.png </dev/null > log_bld_stakes.txt 2>&1
if [ ! -s bld_stakes.png ]; then sid=$(grep -m1 "session id:" log_bld_stakes.txt | awk '{print $3}'); img=$(ls -t ~/.codex/generated_images/$sid/*.png 2>/dev/null | head -1); [ -n "$img" ] && cp "$img" bld_stakes.png; fi
echo STAKES_DONE >> log_bld_stakes.txt
