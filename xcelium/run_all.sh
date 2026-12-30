#!/bin/bash
# Chay moi thi nghiem cua bai bao tren Xcelium roi dong goi toan bo so lieu thanh mot file.
#
#   bash xcelium/run_all.sh --quick [N]     chay thu moi buoc voi it seed, ket qua: xcelium_quick.tgz
#   nohup bash xcelium/run_all.sh [N] > run_all.log 2>&1 &
#                                           chay day du,                  ket qua: xcelium_paper_data.tgz
# N: so mo phong chay song song, moi mo phong mot license (mac dinh 4).
# Bi ngat giua chung thi goi lai dung lenh cu: cac buoc da xong duoc bo qua.
# Lam lai tu dau: xoa regression/xcelium (hoac regression/xcelium_quick).
cd "$(dirname "$0")/.." || exit 1
QUICK=0; J=4
for a in "$@"; do
  case $a in
    --quick) QUICK=1 ;;
    [1-9]*)  J=$a ;;
    *)       sed -n '2,11p' "$0"; exit 1 ;;
  esac
done
PY=${PYTHON:-python3}
NAME=xcelium; TGZ=xcelium_paper_data.tgz; SEEDS=1,2,3,4,5,6,7,8,9,10
if [ $QUICK = 1 ]; then NAME=xcelium_quick; TGZ=xcelium_quick.tgz; SEEDS=1,2; fi
export XRUN_BUILD=${XRUN_BUILD:-$PWD/build_xrun}
export XRUN_OUT=$PWD/regression/$NAME PAPER_SEEDS=$SEEDS
O=$XRUN_OUT
mkdir -p "$O/steps" "$XRUN_BUILD" || exit 1
if command -v flock > /dev/null; then
  exec 9> "$XRUN_BUILD/.lock"
  flock -n 9 || { echo "Script nay dang chay o mot tien trinh khac"; exit 1; }
fi

# ---------------------------------------------------------------- moi truong
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 6))' || { echo "Can Python 3.6 tro len (dat bien PYTHON=...)"; exit 1; }
if [ -z "$XRUN" ] && ! command -v xrun > /dev/null; then
  echo "Khong tim thay xrun: hay nap moi truong Cadence (module load / source) roi chay lai"; exit 1
fi
if [ -z "$XRUN_UVM" ] && command -v xmroot > /dev/null; then
  U=$(xmroot)/tools/methodology/UVM
  if [ -d "$U" ] && [ ! -d "$U/CDNS-1.1d" ]; then
    XRUN_UVM=$(ls "$U" | grep '^CDNS-1\.[0-9]' | head -1); export XRUN_UVM
    echo "Khong co UVM CDNS-1.1d, dung $XRUN_UVM"
  fi
fi
{
  echo "ngay     : $(date '+%F %T')"
  echo "xrun     : $(${XRUN:-xrun} -version 2>&1 | grep -v ld.so | head -2 | tr '\n' ' ')"
  echo "imc      : $(${IMC:-imc} -version 2>&1 | head -2 | tr '\n' ' ')"
  echo "uvm      : ${XRUN_UVM:-CDNS-1.1d}"
  echo "option   : elab [$XRUN_ELAB_OPTS] run [$XRUN_RUN_OPTS] jobs $J"
  echo "python   : $("$PY" --version 2>&1)"
  echo "he dieu hanh: $(uname -srm)"
  echo "cpu      : $(grep -m1 'model name' /proc/cpuinfo 2> /dev/null | cut -d: -f2) x $(nproc 2> /dev/null)"
  echo "commit   : $(git rev-parse --short HEAD 2> /dev/null) $(git status --porcelain -uno 2> /dev/null | wc -l) file da sua"
} > "$O/env.txt"
cat "$O/env.txt"
command -v "${IMC:-imc}" > /dev/null || echo "CHU Y: khong co imc, se thieu bao cao coverage"

# ---------------------------------------------------------------- dong goi, ke ca khi bi ngat
pack() {
  trap - EXIT
  echo "=== $(date '+%F %T')  dong goi"
  "$PY" xcelium/paper_data.py
  # log compile / elaborate va log cac thi nghiem nam trong thu muc build
  ( cd "$XRUN_BUILD" && find . -type f \( -path '*/elab_*.log' -o -path './paper_exp_logs/*.log' -o -path './fault/*.log' \
      -o -path './simcost/*.log' -o -path './cov_merged/*.log' -o -path './cov_merged/*.tcl' \) -print0 |
      tar czf "$O/build_logs.tgz" --null -T - ) 2> /dev/null
  tar czf "$TGZ" --exclude='*.vcd' -C regression "$NAME" && echo "FILE KET QUA: $PWD/$TGZ ($(du -h "$TGZ" | cut -f1))"
  if ls "$O"/steps/*.fail > /dev/null 2>&1; then
    echo "Cac buoc chua dat:"; ls "$O"/steps/*.fail | sed 's/.*\//  /; s/\.fail$//'
  else
    echo "Moi buoc deu dat"
  fi
}
trap pack EXIT
trap 'exit 130' INT TERM HUP

# step <ten> <lenh kiem tra ket qua> <script> <tham so...>
step() {
  local n=$1 check=$2; shift 2
  [ -f "$O/steps/$n.ok" ] && { echo "=== $n: da xong, bo qua"; return 0; }
  rm -f "$O/steps/$n.fail"
  echo "=== $(date '+%F %T')  $n"
  "$PY" "$@" 2>&1 | tee "$O/steps/$n.log"
  if [ "${PIPESTATUS[0]}" = 0 ] && eval "$check"; then
    date '+%F %T' > "$O/steps/$n.ok"
  else
    date '+%F %T' > "$O/steps/$n.fail"
    echo "!!! $n chua dat, xem $O/steps/$n.log"
    return 1
  fi
}

# ---------------------------------------------------------------- cac buoc
step 0_thu true xcelium/run_regression.py --smoke --jobs "$J" || {
  echo "5 test thu chua pass het nen dung lai. Gui file ket qua ben duoi de xu ly."; exit 1; }

R="xcelium/run_regression.py --jobs $J --no-report"; V="xcelium/run_regression.py --cov-only"
if [ $QUICK = 1 ]; then
  Q="--only apb,axi_ram_forencich,axi_mmu_0 --seeds 12345"; R="$R $Q"; V="$V $Q"
elif [ -f "$O/results/results.csv" ]; then
  R="$R --rerun-failed"
fi
step 1_regression true $R
step 1_coverage true $V

if [ $QUICK = 1 ]; then
  step 2_perfval "! grep -qE 'MISMATCH|ERROR' '$O/perfval/summary.txt'" xcelium/run_perf_validation.py --only apb,amba --seeds 12345
else
  step 2_perfval "! grep -qE 'MISMATCH|ERROR' '$O/perfval/summary.txt'" xcelium/run_perf_validation.py
fi

EXPS="base_open base_xil cpu1idle apbwait syncdepth memdelay threads issue xil_accept xil_target"
[ $QUICK = 1 ] && EXPS="base_open base_xil cpu1idle syncdepth xil_accept"
for e in $EXPS; do
  step "3_$e" "! grep -h 'failing runs' '$O/perfstats/$e.txt' | grep -qv ' 0 failing runs'" \
    xcelium/run_perf_stats.py --exp "$e" --seeds "$SEEDS" --jobs "$J"
done
step 4_b1 true xcelium/run_paper_exp.py b1 --seeds "$SEEDS" --jobs "$J"
step 4_c1 true xcelium/run_paper_exp.py c1 --seeds "$SEEDS" --jobs "$J"
step 4_rb true xcelium/run_rb_stall.py --seeds "$SEEDS"

F="xcelium/run_fault_injection.py --jobs $J"; [ $QUICK = 1 ] && F="$F --only F01,F18"
step 5_fault "! grep -qE 'SIM_ERROR|COMPILE_ERROR|EDIT_NOT_FOUND' '$O/fault_injection/results.csv'" $F

C="xcelium/run_sim_cost.py"; [ $QUICK = 1 ] && C="$C --only apb --reps 1"
step 6_simcost true $C
echo "=== $(date '+%F %T')  xong"
