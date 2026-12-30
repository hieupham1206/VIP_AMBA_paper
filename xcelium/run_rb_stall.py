#!/usr/bin/env python3
"""Dem chu ky ket theo tung kenh AXI (AW, W, B, AR, R) tren moi bus AXI cua hai SoC, tu VCD.

  python3 xcelium/run_rb_stall.py [--seeds 1,...,10]
only_rb: chu ky chi B hoac R bi ket. Tong moi bus duoc doi chieu voi bo dem stall tham chieu.
Ket qua: regression/xcelium/paper_exp/rb_stall.txt
"""
import os, runpy, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'scripts')]
from questa_cmd import OUT
import perf_reference as pr

SEEDS = sys.argv[sys.argv.index('--seeds') + 1] if '--seeds' in sys.argv else '1,2,3,4,5,6,7,8,9,10'
CH = ('aw', 'w', 'b', 'ar', 'r')
KEYS = ('cycles',) + CH + ('any', 'only_rb')
total, scope = {}, ['']
read_vcd, ref_axi = pr.read_vcd, pr.ref_axi


def read(path, sc, names):
    scope[0] = sc
    return read_vcd(path, sc, names)


def count(ch, bus_bytes, id_w, t_end):
    ref = ref_axi(ch, bus_bytes, id_w, t_end)
    low = {k.lower(): k for k in ch}
    s = {n: pr.Sampler(ch[low[n]]) for n in ['aresetn'] + [c + x for c in CH for x in ('valid', 'ready')]}
    n, on = dict.fromkeys(KEYS, 0), False
    for t in pr.rising_edges(ch[low['aclk']], t_end):
        v = {k: pr.is1(x.at(t)) for k, x in s.items()}
        if not on:
            on = v['aresetn']
            continue
        w = [c for c in CH if v[c + 'valid'] and not v[c + 'ready']]
        n['cycles'] += 1
        for c in w:
            n[c] += 1
        n['any'] += bool(w)
        n['only_rb'] += bool(w) and not set(w) - {'b', 'r'}
    if n['any'] != ref['stall']:
        sys.exit('%s: dem %d chu ky ket, tham chieu %d' % (scope[0], n['any'], ref['stall']))
    d = total.setdefault(scope[0], dict.fromkeys(KEYS, 0))
    for k in KEYS:
        d[k] += n[k]
    return ref


pr.read_vcd, pr.ref_axi = read, count
SUMMARY = os.path.join(OUT, 'perfval', 'summary.txt')
old = open(SUMMARY, encoding='utf-8').read() if os.path.exists(SUMMARY) else None
sys.argv = ['run_perf_validation.py', '--only', 'amba', '--seeds', SEEDS]
rc = 0
try:
    runpy.run_path(os.path.join(HERE, 'run_perf_validation.py'), run_name='__main__')
except SystemExit as e:
    rc = e.code or 0
if old is not None:              # giu ket qua kiem dinh 81 phep do
    open(SUMMARY, 'w', encoding='utf-8').write(old)
L = ['Stall cycles per AXI channel, seeds ' + SEEDS, '%-26s' % 'bus' + ''.join('%9s' % k for k in KEYS)]
L += ['%-26s' % b + ''.join('%9d' % d[k] for k in KEYS) for b, d in total.items()]
os.makedirs(os.path.join(OUT, 'paper_exp'), exist_ok=True)
open(os.path.join(OUT, 'paper_exp', 'rb_stall.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))
sys.exit(rc)
