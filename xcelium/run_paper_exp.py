#!/usr/bin/env python3
"""Hai thi nghiem bo sung cua bai bao (experiments/run_exp.py) chay bang Xcelium.
Chay sau run_perf_stats.py: ket qua duoc doi chieu voi cac seed cua base_xil va cpu1idle.

  python3 xcelium/run_paper_exp.py b1|c1 [--seeds 1,...,10] [--jobs 8]
Ket qua: regression/xcelium/paper_exp/
"""
import sys
from questa_cmd import *
sys.path.insert(0, os.path.join(ROOT, 'experiments'))
import run_exp as rx

XBAR = 'soc1_exp_tb/u_xbar/axi_crossbar_%s_inst/'
ADDR = ['state_reg', 'm_axi_avalid_reg', 'm_wc_valid_reg', 'trans_count_reg']
c1 = ['soc1_exp_tb/cpu0/' + n for n in ('aclk', 'aresetn', 'arvalid', 'arready', 'awvalid', 'awready')]
for d in ('rd', 'wr'):
    c1 += [XBAR % d + 's_ifaces[0]/addr_inst/' + n for n in ADDR]
    c1 += [XBAR % d + 'm_ifaces[0]/a_arb_inst/grant_valid_reg', XBAR % d + 'm_ifaces[0]/trans_count_reg']
c1 += [XBAR % 'wr' + 's_ifaces[0]/w_select_valid_reg', XBAR % 'wr' + 'm_ifaces[0]/w_select_valid_reg']
b1 = ['amba_xil_soc_tb/axi_rs/' + n for n in rx.RS_SIGS]
b1 += ['amba_xil_soc_tb/%s/%s' % (p, n) for p in ('axi_m00', 'axi_m01') for n in rx.M_SIGS]


def compat_open(path, *a, **k):
    """Doi chieu voi cac lan chay cua Xcelium, khong phai cua Questa."""
    return open(str(path).replace(os.path.join('regression', 'perfstats'),
                                  os.path.join(os.path.relpath(OUT, ROOT), 'perfstats')), *a, **k)


rx.open = compat_open
rx.RES = os.path.join(OUT, 'paper_exp')
rx.LOGS = BUILD + '/paper_exp_logs'
rx.sh = QuestaCmd(Bench('amba', 'paper_exp', files=['experiments/tb/soc1_exp_tb.sv'],
                        inc=['experiments/tb']), dict(xil_acc=b1, soc1_xbar=c1))
if 'compile' in sys.argv:
    sys.exit('khong can buoc compile: b1 va c1 tu compile')
rx.main()
