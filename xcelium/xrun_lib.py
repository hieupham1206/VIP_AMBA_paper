"""Phan dung chung cua cac script chay Xcelium: compile + elaborate mot bo test
thanh snapshot, chay mot test, doc log, merge coverage bang IMC.

Bien moi truong (deu co gia tri mac dinh):
  XRUN         lenh xrun                          (xrun)
  IMC          lenh imc                           (imc)
  XRUN_UVM     thu vien UVM cho -uvmhome          (CDNS-1.1d; vi du CDNS-1.2 hoac duong dan toi UVM)
  XRUN_BUILD   thu muc build, nen dat tren o dia cuc bo nhanh   (<repo>/build_xrun)
  XRUN_OUT     thu muc ket qua                    (<repo>/regression/xcelium)
  XRUN_ELAB_OPTS, XRUN_RUN_OPTS   option them cho buoc elaborate / chay
"""
import io, os, re, shlex, shutil, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
# server hay dat LANG=C: van in duoc ky tu ngoai ASCII
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(ROOT, 'scripts'))
from suites import SUITES

fwd = lambda p: p.replace('\\', '/')
XRUN = shlex.split(os.environ.get('XRUN', 'xrun'))
IMC = shlex.split(os.environ.get('IMC', 'imc'))
UVM = os.environ.get('XRUN_UVM', 'CDNS-1.1d')
BUILD = fwd(os.path.abspath(os.environ.get('XRUN_BUILD', os.path.join(ROOT, 'build_xrun'))))
OUT = os.path.abspath(os.environ.get('XRUN_OUT', os.path.join(ROOT, 'regression', 'xcelium')))
ELAB_OPTS = shlex.split(os.environ.get('XRUN_ELAB_OPTS', ''))
RUN_OPTS = shlex.split(os.environ.get('XRUN_RUN_OPTS', ''))
RUN_TIMEOUT_S = 2 * 3600

# ---------------------------------------------------------------- thu vien IP Xilinx
# giong vivado_ip/xilinx_rtl/compile_xilinx_rtl.do: (thu vien, file); thu tu la thu tu compile
_X = 'vivado_ip/xilinx_rtl/'
XIL_LIBS = [
    ('axi_infrastructure_v1_1_0', 'axi_register_slice_0/hdl/axi_infrastructure_v1_1_vl_rfs.v'),
    ('axi_register_slice_v2_1_37', 'axi_register_slice_0/hdl/axi_register_slice_v2_1_rfs.v'),
    ('axi_mmu_v2_1_35', 'axi_mmu_0/hdl/axi_mmu_v2_1_vl_rfs.v'),
    ('generic_baseblocks_v2_1_2', 'axi_dwidth_converter_0/hdl/generic_baseblocks_v2_1_rfs.v'),
    ('fifo_generator_v13_2_15', 'axi_dwidth_converter_0/simulation/fifo_generator_vlog_beh.v'),
    ('axi_data_fifo_v2_1_37', 'axi_dwidth_converter_0/hdl/axi_data_fifo_v2_1_vl_rfs.v'),
    ('axi_protocol_converter_v2_1_38', 'axi_dwidth_converter_0/hdl/axi_protocol_converter_v2_1_vl_rfs.v'),
    ('axi_clock_converter_v2_1_36', 'axi_dwidth_converter_0/hdl/axi_clock_converter_v2_1_vl_rfs.v'),
    ('blk_mem_gen_v8_4_13', 'axi_dwidth_converter_0/simulation/blk_mem_gen_v8_4.v'),
    ('axi_dwidth_converter_v2_1_38', 'axi_dwidth_converter_0/hdl/axi_dwidth_converter_v2_1_vl_rfs.v'),
    ('axi_crossbar_v2_1_39', 'axi_crossbar_0/hdl/axi_crossbar_v2_1_vl_rfs.v'),
    ('xil_defaultlib', 'axi_register_slice_0/sim/axi_register_slice_0.v axi_mmu_0/sim/axi_mmu_0.v '
                       'axi_dwidth_converter_0/sim/axi_dwidth_converter_0.v axi_data_fifo_0/sim/axi_data_fifo_0.v '
                       'axi_crossbar_0/sim/axi_crossbar_0.v'),
    ('axi_apb_bridge_v3_0_22', 'axi_apb_bridge_0/hdl/axi_apb_bridge_v3_0_rfs.vhd'),
    ('axi_ahblite_bridge_v3_0_32', 'axi_ahblite_bridge_0/hdl/axi_ahblite_bridge_v3_0_rfs.vhd'),
    ('ahblite_axi_bridge_v3_0_30', 'ahblite_axi_bridge_0/hdl/ahblite_axi_bridge_v3_0_rfs.vhd'),
    ('xil_defaultlib', 'axi_apb_bridge_0/sim/axi_apb_bridge_0.vhd axi_ahblite_bridge_0/sim/axi_ahblite_bridge_0.vhd '
                       'ahblite_axi_bridge_0/sim/ahblite_axi_bridge_0.vhd'),
]


def xil_rtl():
    """File RTL Xilinx duoc do code coverage (bo hai model mo phong va cac wrapper)."""
    return [_X + f for lib, fs in XIL_LIBS for f in fs.split() if '/hdl/' in f]


# ---------------------------------------------------------------- goi chuong trinh
def call(cmd, cwd, log, timeout=None):
    """Chay cmd, ghi toan bo output vao log; tra ve ma thoat (None neu qua thoi gian)."""
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w', encoding='utf-8', errors='replace') as f:
        f.write('# ' + ' '.join(cmd) + '\n')
        f.flush()
        try:
            return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT,
                                  timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            return None
        except FileNotFoundError:
            sys.exit('khong tim thay lenh %r: hay nap moi truong Cadence (module load / source) hoac dat bien XRUN, IMC'
                     % cmd[0])


def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def pmap(fn, items, jobs):
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        return list(ex.map(fn, items))


# ---------------------------------------------------------------- compile + elaborate
def modules_of(files):
    """Ten module / entity khai bao trong cac file."""
    names = []
    for f in files:
        txt = read(os.path.join(ROOT, f))
        if f.endswith('.vhd'):
            pat = r'^\s*entity\s+(\w+)\s+is\b'
        else:
            txt = re.sub(r'/\*.*?\*/', ' ', txt, flags=re.S)
            pat = r'^\s*(?:\(\*.*?\*\)\s*)?module\s+(?:automatic\s+)?(\w+)'
        for m in re.finditer(pat, txt, re.M | re.I):
            if m.group(1) not in names:
                names.append(m.group(1))
    return names


# '0, '1, "integer unsigned" va $error chi co trong SystemVerilog; file IP ma hoa (`pragma protect)
# khong doc duoc noi dung nen luon compile theo SystemVerilog
SV_IN_V = re.compile(r"`pragma\s+protect\b|(?<![\w'])'[01]\b|\binteger\s+unsigned\b|\$(?:error|warning|info|fatal)\b")


class Bench:
    """Mot bo test da compile vao thu muc build rieng."""

    def __init__(self, suite, tag='', files=None, define=(), inc=(), swap=None):
        """tag: ten thu muc build khac cho cung bo test; swap: {file goc: file thay the}
        (chen loi vao RTL); files, define, inc: them vao phan cua bo test."""
        self.s = dict(SUITES[suite])
        self.dir = '%s/%s%s' % (BUILD, suite, '_' + tag if tag else '')
        self.args = dict(suite=suite, files=files, define=define, inc=inc)
        self.swap = swap or {}
        self.files = [self.swap.get(f, f) for f in self.s['files']] + list(files or [])
        self.define = self.s['define'] + list(define)
        self.inc = self.s['inc'] + list(inc)
        self.lock = threading.Lock()

    def _abs(self, p):
        return fwd(p if os.path.isabs(p) else os.path.join(ROOT, p))

    def lib(self, snap):
        """Moi snapshot mot thu vien rieng: cac cau hinh tham so khac nhau khong ghi de len nhau."""
        return '%s/lib_%s' % (self.dir, snap)

    def filelist(self, snap):
        lib_dir = self.lib(snap)
        L = ['+define+%s' % d for d in self.define]
        L += ['+incdir+' + self._abs(i) for i in self.inc]
        if self.s['xil']:
            # cac file VHDL co cau "library unisim" nhung khong dung primitive nao,
            # nen thu vien unisim chi can ton tai
            L += ['+incdir+' + self._abs(_X + 'include'),
                  '-makelib %s/xlib/unisim' % lib_dir, '  ' + self._abs('xcelium/unisim_empty.v'), '-endlib']
            for lib, fs in XIL_LIBS:
                L += ['-makelib %s/xlib/%s' % (lib_dir, lib)] + ['  ' + self._abs(self.swap.get(_X + f, _X + f)) for f in fs.split()] + \
                     ['-endlib']
        for k, f in enumerate(self.files):
            if f.endswith('.v') and not self.s['sv'] and SV_IN_V.search(read(self._abs(f))):
                # file .v dung cu phap SystemVerilog: boc trong mot file .sv, khong sua file goc
                w = '%s/sv/%02d_%s.sv' % (self.dir, k, os.path.basename(f)[:-2])
                write(w, '`include "%s"\n' % self._abs(f))
                L.append(w)
            else:
                L.append(self._abs(f))
            if f in self.s['rtl'] or f.startswith(('rtl_demo/', 'lattice_ip/')) or os.path.isabs(f):
                # `default_nettype / `timescale cua RTL ben thu ba khong duoc lan sang file sau
                r = '%s/reset/reset_%02d.v' % (self.dir, k)
                write(r, '`resetall\n')
                L.append(r)
        return '\n'.join(L) + '\n'

    def elab(self, top, snap, cov='', extra='', access='+r'):
        """cov: '' khong do, 'functional' chi covergroup, 'code' them code coverage cua DUT;
        extra: ma nguon mot module phu ten <snap>_x (gan tham so, dump VCD), elaborate cung top."""
        cmd = XRUN + ['-64bit', '-elaborate', '-licqueue', '-nocopyright', '-uvmhome', UVM, '-timescale', '1ns/1ps',
                      '-xmlibdirname', self.lib(snap) + '/xcelium.d', '-f', '%s/files_%s.f' % (self.dir, snap)]
        os.makedirs(self.lib(snap), exist_ok=True)
        write('%s/files_%s.f' % (self.dir, snap), self.filelist(snap))
        if access:
            cmd += ['-access', access]
        if self.s['sv']:
            cmd += ['-sv']
        if self.s['xil']:
            cmd += ['-v93', '-relax', '-namemap_mixgen']
        cmd += ['-top', top]
        if extra:
            write('%s/%s_x.sv' % (self.dir, snap), extra)
            cmd += ['%s/%s_x.sv' % (self.dir, snap), '-top', snap + '_x']
        if cov == 'functional':
            cmd += ['-coverage', 'functional']
        elif cov == 'code':
            rtl = xil_rtl() if self.s['xil'] else self.s['rtl']
            write(self.dir + '/cover.ccf', read(HERE + '/cover.ccf') +
                  ''.join('select_coverage -bef -module %s\n' % m for m in modules_of(rtl)))
            cmd += ['-coverage', 'all', '-covfile', self.dir + '/cover.ccf']
        cmd += ['-snapshot', snap] + ELAB_OPTS
        log = '%s/elab_%s.log' % (self.dir, snap)
        with self.lock:
            rc = call(cmd, self.dir, log)
        ok = rc == 0 and not re.search(r'^\w+: \*[EF],', read(log), re.M)
        if not ok:
            print('  ELABORATE LOI: %s (xem %s)' % (snap, log), flush=True)
            for l in re.findall(r'^\w+: \*[EF],.*$', read(log), re.M)[:5]:
                print('    ' + l, flush=True)
        return ok

    def run(self, snap, test, log, seed='1', plus=(), cov=None, timeout=RUN_TIMEOUT_S):
        """Chay mot test tu snapshot, trong thu muc rieng (cac file CSV test ghi ra khong de len nhau).
        cov: thu muc coverage database cua lan chay nay."""
        rdir = '%s/run/%s' % (self.dir, os.path.splitext(os.path.basename(log))[0])
        os.makedirs(rdir, exist_ok=True)
        cmd = XRUN + ['-64bit', '-licqueue', '-nocopyright', '-xmlibdirname', self.lib(snap) + '/xcelium.d', '-r', snap,
                      '-svseed', str(seed), '+UVM_TESTNAME=' + test] + self.s['plus'] + list(plus)
        if cov:
            w, scope, t = cov
            cmd += ['-covmodeldir', '%s/%s/%s' % (w, scope, t), '-covworkdir', w, '-covscope', scope,
                    '-covtest', t, '-covoverwrite']
        return call(cmd + RUN_OPTS, rdir, log, timeout)


# ---------------------------------------------------------------- doc log
def verdict(txt):
    """(UVM_ERROR, UVM_FATAL) trong phan tong ket cua UVM; -1 neu khong co tong ket."""
    r = []
    for k in ('UVM_ERROR', 'UVM_FATAL'):
        m = re.search(k + r'\s*:\s*(\d+)', txt)
        r.append(int(m.group(1)) if m else -1)
    return tuple(r)


def passed(txt):
    return verdict(txt) == (0, 0)


def sim_errors(txt):
    """Loi do chinh simulator bao luc chay (vi du truy cap handle null)."""
    return re.findall(r'^xmsim: \*[EF],(\w+)', txt, re.M)


# ---------------------------------------------------------------- module phu
def param_module(snap, params):
    """params: {'top.duong_dan.THAM_SO': gia tri}, tuong duong -G cua Questa."""
    return 'module %s_x;\n%sendmodule\n' % (
        snap, ''.join('  defparam %s = %s;\n' % kv for kv in params.items()))


def dump_module(snap, signals):
    """Ghi VCD cac tin hieu da liet ke vao file +VCD=<file>."""
    sig = ',\n      '.join(s.replace('/', '.') for s in signals)
    return ('`timescale 1ns/1ps\nmodule %s_x;\n  string f;\n  initial if ($value$plusargs("VCD=%%s", f)) begin\n'
            '    $dumpfile(f);\n    $dumpvars(1,\n      %s);\n  end\nendmodule\n' % (snap, sig))


# ---------------------------------------------------------------- coverage
def imc(script, cwd, log):
    if shutil.which(IMC[0]) is None and not os.path.exists(IMC[0]):
        print('  khong co imc trong PATH: bo qua bao cao coverage (database van con trong %s)' % BUILD)
        return False
    path = os.path.splitext(log)[0] + '.tcl'
    write(path, script)
    rc = call(IMC + ['-64bit', '-licqueue', '-exec', path], cwd, log)
    if rc != 0 or re.search(r'\*[EF],', read(log)):
        print('  IMC bao loi, xem %s' % log)
    return True


def cov_report(dbs, name, code=True):
    """Merge cac coverage database roi ghi bao cao vao regression/xcelium/results/cov_<name>*.txt."""
    dbs = [d for d in dbs if os.path.isdir(d)]
    if not dbs:
        print('  khong co coverage database cua %s' % name)
        return False
    out = fwd(os.path.join(OUT, 'results'))
    merged = '%s/cov_merged/%s' % (BUILD, name)
    os.makedirs(os.path.dirname(merged), exist_ok=True)
    # tung lenh nam trong catch: ban IMC nao khong nhan mot lenh thi cac bao cao khac van co
    s = 'proc thu {cmd} { if {[catch {uplevel #0 $cmd} e]} { puts "LOI: $cmd: $e" } }\n'
    s += 'merge %s -out %s -overwrite -initial_model union_all\nload -run %s\n' % (' '.join(dbs), merged, merged)
    if code:
        files = ['cov_%s.txt' % name]
        s += 'thu {report -summary -type -all -metrics all -source off -out %s/cov_%s.txt}\n' % (out, name)
        if name != 'rtl_demo_all':      # tung dong chua dat, de xet cac phan loai tru
            s += 'thu {report -detail -type -uncovered -metrics all -source on -out %s/cov_%s_uncovered.txt *}\n' % (out, name)
    else:
        files = ['func_cov_%s.txt' % name]
        s += 'thu {report -summary -type -all -metrics covergroup -source off -out %s/func_cov_%s.txt}\n' % (out, name)
        s += 'thu {report -detail -type -all -metrics covergroup -source off -out %s/func_cov_%s_bins.txt}\n' % (out, name)
    s += 'thu {help report}\nexit\n'
    for f in files:
        if os.path.exists(os.path.join(out, f)):
            os.remove(os.path.join(out, f))
    imc(s, BUILD, '%s/cov_merged/%s.log' % (BUILD, name))
    ok = all(os.path.exists(os.path.join(out, f)) for f in files)
    print('  coverage: %s/%s%s' % (out, files[0], '' if ok else ' KHONG tao duoc'))
    return ok
