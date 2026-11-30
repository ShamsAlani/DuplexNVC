# E2 settings shared by e2_setup.sh, e2_calls.sh and e2_collect.sh (sourced, not run). Works on both laptops:
#   the M4 Pro: ~/Downloads/d/settings.sh  -> TAG=M4, results in $WORK/phase2/e2
#   the M1:       ~/Downloads/dm1/vm1        -> TAG=M1, results in $WORK/runs/e2
D=$(cd "$(dirname "$0")" && pwd)
if [ -f ~/Downloads/d/settings.sh ]; then
  . ~/Downloads/d/settings.sh; TAG=M4; OUT="$WORK/phase2/e2"
  CLIP=px7ppl; PLAN="0:s540a1,40:s720g,180:s540a1,210:s720g"; BSTAR_IN="$CAM"      # sends: B* camera clips, px7ppl
elif [ -f ~/Downloads/dm1/vm1 ]; then
  . ~/Downloads/dm1/vm1; TAG=M1; OUT="$WORK/runs/e2"
  CLIP=ce4peo; PLAN="0:s540a1,40:s720g"; BSTAR_IN="$INCSRC"                       # sends: B* incoming clips, ce4peo
else
  echo "neither ~/Downloads/d/settings.sh (M4 Pro) nor ~/Downloads/dm1/vm1 (M1) found"; exit 1
fi
eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null)"
CALL="$WORK/e2harness/build/ninja-release/libmlvc_example"
IN="$OUT/inputs"; mkdir -p "$OUT" "$IN"
TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale; [ -x "$TS" ] || TS=$(command -v tailscale 2>/dev/null)
# the controller's plan comes from E1 (rule a, on AC): px7ppl 0-39 540p, 40-179 720p, 180-209 540p, 210-299 720p;
# ce4peo 0-39 540p, 40-299 720p. 540p = MLVC-S 540p on the NE with A1; 720p = MLVC-S 720p, encoder on the GPU, A1 + A2.
A1=-8
SET_B="bstar|$WORK/bundles/mlvc|640x360|$BSTAR_IN|npu|npu|0|-1|-1"
SET_5="s540a1|$WORK/bundles/mlvcs_540p|960x540|$IN/${CLIP}_960x540.nv12|npu|npu|$A1|-1|-1"
SET_7="s720g|$WORK/bundles/mlvcs_720p|1280x720|$IN/${CLIP}_1280x720.nv12|gpu|npu|$A1|16|2"
# arguments of each kind of call (both laptops use the same setting list, so the setting numbers in the packets agree)
callargs () {
  case $1 in
    bstar)  echo "--setting $SET_B";;
    s540a1) echo "--setting $SET_5";;
    s720g)  echo "--setting $SET_7";;
    ctl)    echo "--setting $SET_5 --setting $SET_7 --plan $PLAN";;
  esac
}
COMMON="--qp 26 --iframe-period 64 --fps 30"
machine () { echo "chip: $(sysctl -n machdep.cpu.brand_string)  memory: $(( $(sysctl -n hw.memsize) / 1073741824 )) GB  model: $(sysctl -n hw.model)"; sw_vers | tr '\n' ' '; echo; }
