#!/usr/bin/env python3
"""Chi phi mo phong cua tung thanh phan trong VIP (cung cau hinh voi scripts/sim_cost.py), do bang Xcelium.

  python3 xcelium/run_sim_cost.py [--only apb,ahb,axi] [--reps 5]
Do thoi gian CPU cua tien trinh xrun va cac tien trinh con, tru di thoi gian khoi dong
(chay cung snapshot voi mot ten test khong ton tai, dung ngay o thoi diem 0). Nen chay khi may ranh.
Ket qua: regression/xcelium/simcost/summary.txt
"""
import argparse, statistics
from xrun_lib import *
import sim_cost as sc


def cpu_run(b, snap, test, log, plus):
    """(thoi gian CPU tinh bang giay, noi dung log)"""
    cmd = XRUN + ['-64bit', '-licqueue', '-nocopyright', '-xmlibdirname', b.lib(snap) + '/xcelium.d', '-r', snap, '-svseed', '1',
                  '+UVM_TESTNAME=' + test] + plus + RUN_OPTS
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w', encoding='utf-8') as f:
        p = subprocess.Popen(cmd, cwd=b.dir, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
        ru = os.wait4(p.pid, 0)[2]
        p.returncode = 0
    return ru.ru_utime + ru.ru_stime, read(log)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='apb,ahb,axi')
    ap.add_argument('--reps', type=int, default=5)
    a = ap.parse_args()
    lines = []
    for v in a.only.split(','):
        cfg = sc.VIP[v]
        libs = {lib: Bench(v, lib, define=[d[8:]] if d else []) for lib, d in sc.LIBS}
        for b in libs.values():
            if not b.elab(cfg['top'], 'cost', access=''):
                raise SystemExit(1)
        cpu, start = {n: [] for n, _, _ in sc.CONFIGS}, {lib: [] for lib in libs}
        for r in range(a.reps):          # cac cau hinh luan phien trong moi lan lap
            for lib, b in libs.items():
                start[lib].append(cpu_run(b, 'cost', 'khong_co_test_nay', '%s/simcost/%s_start_%d.log' % (BUILD, lib, r), [])[0])
            for name, lib, plus in sc.CONFIGS:
                log = '%s/simcost/%s_%s_%d.log' % (BUILD, v, name.replace(' ', '_'), r)
                t, txt = cpu_run(libs[lib], 'cost', cfg['test'], log, (cfg['plus'] + ' ' + plus).split())
                if not passed(txt):
                    raise SystemExit('test khong pass: %s' % log)
                cpu[name].append(t)
        base = None
        for name, lib, _ in sc.CONFIGS:
            s = statistics.median(start[lib])
            med = statistics.median(cpu[name]) - s
            base = base or med
            line = '%-4s %-16s cpu %7.2f s (runs %s, startup %.2f)  %5.1f%% of full' % (
                v, name, med, '/'.join('%.2f' % x for x in cpu[name]), s, 100.0 * med / base)
            print(line, flush=True)
            lines.append(line)
    write(os.path.join(OUT, 'simcost', 'summary.txt'), '\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
