#!/bin/bash
# Kiem tra server truoc khi chay run_all.sh: bash xcelium/check_env.sh
# Chi doc thong tin va chay mot test UVM vai dong trong thu muc tam, khong cai dat hay sua gi.
cd "$(dirname "$0")/.." || exit 1
bad=0
ok()   { printf '  [ OK ] %s\n' "$*"; }
note() { printf '  [ ?? ] %s\n' "$*"; }
no()   { printf '  [THIEU] %s\n' "$*"; bad=1; }

echo "== May"
echo "  $(uname -srm), $(nproc 2> /dev/null) CPU, RAM $(awk '/MemTotal/{printf "%.0f GB", $2/1048576}' /proc/meminfo 2> /dev/null), shell dang nhap: $SHELL"
free=$(df -Pk "${XRUN_BUILD:-$PWD}" 2> /dev/null | awk 'NR==2{print int($4/1048576)}')
[ "${free:-0}" -ge 20 ] && ok "o dia con $free GB" || note "o dia cua thu muc build con ${free:-?} GB, nen co tu 20 GB (dat XRUN_BUILD sang o khac)"
quota -s 2> /dev/null | sed 's/^/  quota: /'

echo "== Python"
PY=${PYTHON:-python3}
if "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 6))' 2> /dev/null; then ok "$("$PY" --version 2>&1)"
else no "can python3 tu 3.6; dang co: $(ls /usr/bin/python3* /usr/local/bin/python3* /opt/rh/*/root/usr/bin/python3 2> /dev/null | tr '\n' ' ')"; fi

echo "== Xcelium"
XR=${XRUN:-xrun}
if command -v ${XR%% *} > /dev/null; then
  ok "$(command -v ${XR%% *}): $($XR -version 2>&1 | grep -v ld.so | head -1)"
else
  no "chua thay xrun trong PATH. Dang tim ban cai dat (toi da 1 phut)..."
  timeout 60 find /opt /tools /cad /eda /usr/local /home/tools /home/cad /home/eda /EDA /CAD /cadence /data /apps -maxdepth 7 \
    -name xrun \( -type f -o -type l \) 2> /dev/null | head -5 | sed 's/^/          /'
  echo "          file nap moi truong co the dung:"
  timeout 20 grep -lsiE 'xcelium|cadence' ~/.bashrc ~/.cshrc ~/.bash_profile ~/*.sh ~/*.csh ~/*cshrc* /etc/profile.d/* \
    /opt/*.*sh /tools/*.*sh /cad/*.*sh /eda/*.*sh 2> /dev/null | head -10 | sed 's/^/          /'
  (type module > /dev/null 2>&1 && module avail 2>&1 | grep -iE 'xcelium|cadence|incisive' | head -5 | sed 's/^/          module: /')
fi
[ -n "$CDS_LIC_FILE$LM_LICENSE_FILE" ] && ok "bien license da dat" || note "chua dat CDS_LIC_FILE / LM_LICENSE_FILE"

IM=${IMC:-imc}
if command -v ${IM%% *} > /dev/null; then ok "$(command -v ${IM%% *}): $($IM -version 2>&1 | grep -v '^$' | head -1)"
else note "chua thay imc (thuoc bo VMANAGER hoac XCELIUM), se thieu bao cao coverage"; fi

UVM=${XRUN_UVM:-CDNS-1.1d}
if command -v xmroot > /dev/null; then
  U=$(xmroot)/tools/methodology/UVM
  echo "  UVM co san: $(ls "$U" 2> /dev/null | tr '\n' ' ')"
  if [ ! -d "$U/$UVM" ] && [ -d "$U" ] && [ -z "$XRUN_UVM" ]; then UVM=$(ls "$U" | grep '^CDNS-1\.[0-9]' | head -1); fi
fi

if command -v ${XR%% *} > /dev/null; then
  echo "== Chay thu mot test UVM nho (-uvmhome $UVM)"
  T=$(mktemp -d) || exit 1
  cat > "$T/t.sv" << 'SV'
module t;
  import uvm_pkg::*;
  `include "uvm_macros.svh"
  class thu_test extends uvm_test;
    `uvm_component_utils(thu_test)
    rand int unsigned x;
    constraint c { x inside {[1:9]}; }
    function new(string name, uvm_component parent); super.new(name, parent); endfunction
    task run_phase(uvm_phase phase);
      if (!randomize()) `uvm_error("THU", "randomize loi")
      `uvm_info("THU", "XRUN_CHAY_DUOC", UVM_LOW)
    endtask
  endclass
  initial run_test();
endmodule
SV
  s=$(date +%s)
  (cd "$T" && timeout 600 $XR -64bit -licqueue -uvmhome "$UVM" -timescale 1ns/1ps -svseed 1 -top t t.sv +UVM_TESTNAME=thu_test) > "$T/log" 2>&1
  if grep -q 'XRUN_CHAY_DUOC' "$T/log" && grep -qE 'UVM_ERROR :\s*0' "$T/log"; then
    ok "compile, license va UVM deu dung duoc ($(($(date +%s) - s)) giay)"
  else
    no "chay thu khong duoc, cac dong loi:"
    grep -E '\*[EF],|[Ll]icense' "$T/log" | head -10 | sed 's/^/          /'
    cp "$T/log" check_env_xrun.log && echo "          log day du: $PWD/check_env_xrun.log"
  fi
  rm -rf "$T"
fi
echo
if [ $bad = 0 ]; then echo "San sang. Buoc tiep theo: bash xcelium/run_all.sh --quick 4"
else echo "Con muc THIEU o tren, xu ly truoc khi chay."; fi
exit $bad
