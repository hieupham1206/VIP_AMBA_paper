#!/usr/bin/env python3
"""Kiem dinh bo do hieu nang tren Xcelium: so bo dem cua VIP voi phep do tham chieu
tinh lai tu VCD (scripts/perf_validation.py, perf_reference.py).

  python3 xcelium/run_perf_validation.py [--only apb,ahb,axi,amba] [--seeds 12345,1,2]
Ket qua: regression/xcelium/perfval/summary.txt
"""
import sys
from questa_cmd import *
import perf_validation as pv

pv.OUT = os.path.join(OUT, 'perfval')
SIM = {}


def run(cmd, cwd, log):
    suite = os.path.relpath(cwd, ROOT).replace('\\', '/').split('/')[0]
    if suite not in SIM:
        sig = {}
        for _, top, _, buses in pv.SCEN[suite][1]:
            L = sig.setdefault(top.split('.')[-1], [])
            L += [s for scope, proto, _, _, _ in buses for n in pv.pr.SIGS[proto]
                  for s in ['%s/%s' % (scope, n)] if s not in L]
        SIM[suite] = QuestaCmd(Bench(suite, 'perfval'), sig)
    return SIM[suite](cmd, log)


pv.run = run
if '--seeds' not in ' '.join(sys.argv):
    sys.argv += ['--seeds', '12345,1,2']
pv.main()
