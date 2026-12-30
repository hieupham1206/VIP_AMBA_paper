"""Chay cac lenh vopt / vsim ma scripts/perf_*.py va experiments/run_exp.py
tao ra bang Xcelium. Nho vay phan thi nghiem, doc log va thong ke van la mot ban duy nhat,
cho so lieu tinh cung cong thuc tren ca hai simulator."""
import re
from xrun_lib import *


class QuestaCmd:
    def __init__(self, bench, signals=None):
        """signals: {design hoac top: [tin hieu can ghi VCD]}"""
        self.b, self.signals, self.snaps = bench, signals or {}, {}    # snaps: design -> Bench, None neu loi
        self.lock = threading.Lock()

    def _xbar_bench(self, name, values):
        """Tham so cua crossbar Xilinx nam trong wrapper cua IP: sua ban sao cua wrapper
        trong thu muc build roi compile thanh bo rieng."""
        src = 'vivado_ip/xilinx_rtl/axi_crossbar_0/sim/axi_crossbar_0.v'
        txt = read(os.path.join(ROOT, src))
        for k, v in values.items():
            txt, n = re.subn(r"(\.%s\()[^)]*\)" % k, r"\g<1>32'd%s)" % v, txt)
            if n != 1:
                sys.exit('khong tim thay tham so %s trong %s' % (k, src))
        b = Bench(tag='perfstats_' + name, swap={src: '%s/wrapper/%s/axi_crossbar_0.v' % (BUILD, name)}, **self.b.args)
        write(b.swap[src], txt)
        return b

    def _elab(self, name, top, params):
        b, extra = self.b, ''
        xbar = {k.split('.')[-1]: v for k, v in params.items() if '.u_xbar.inst.' in k}
        if xbar:
            b = self._xbar_bench(name, xbar)
            params = {k: v for k, v in params.items() if '.u_xbar.inst.' not in k}
        snap = 's_' + name
        if params:
            extra = param_module(snap, params)
        if self.signals.get(name):
            d = dump_module(snap, self.signals[name])
            if params:                       # mot module phu lam ca hai viec
                d = d.replace('endmodule', re.sub(r'^module.*\n|endmodule\n', '', extra, flags=re.M) + 'endmodule')
            extra = d
        self.snaps[name] = b if b.elab(top, snap, extra=extra) else None
        return self.snaps[name]

    def __call__(self, cmd, log):
        """Tra ve 0 neu lenh chay duoc, 1 neu elaborate loi."""
        tok = shlex.split(cmd)
        if tok[0] == 'vopt':
            args = [t for i, t in enumerate(tok[1:], 1) if tok[i - 1] not in ('-L', '-o')]
            top = [t for t in args if t[0] not in '+-'][0].split('.')[-1]
            params = {}
            for t in args:
                m = re.match(r'-G/?(.+)=(.+)', t)
                if m:
                    p = m.group(1).replace('/', '.')
                    params[p if '.' in p else top + '.' + p] = m.group(2)
            return 0 if self._elab(tok[tok.index('-o') + 1], top, params) else 1
        assert tok[0] == 'vsim', cmd
        skip = {'-L', '-sv_seed', '-do'}
        args = [t for i, t in enumerate(tok[1:], 1) if tok[i - 1] not in skip]
        design = [t for t in args if t[0] not in '+-'][0].split('.')[-1]
        plus = [t for t in args if t[0] == '+']
        test = [t for t in plus if t.startswith('+UVM_TESTNAME=')][0].split('=')[1]
        do = tok[tok.index('-do') + 1]
        with self.lock:
            if design not in self.snaps:      # vsim goi thang top, khong qua vopt
                self._elab(design, design, {})
        if not self.snaps[design]:
            write(log, 'elaborate loi\n')
            return 1
        plus = [t for t in plus if not t.startswith('+UVM_TESTNAME=')]
        m = re.search(r'vcd file ([^;]+);', do)
        if m:
            plus.append('+VCD=' + m.group(1).strip())
        self.snaps[design].run('s_' + design, test, log, tok[tok.index('-sv_seed') + 1] if '-sv_seed' in tok else '1', plus)
        return 0
