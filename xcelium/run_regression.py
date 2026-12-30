#!/usr/bin/env python3
"""Regression day du tren Xcelium (cung test, seed va tieu chi pass voi ban QuestaSim).

  python3 xcelium/run_regression.py --smoke             thu moi truong: 5 test ngan, vai phut
  python3 xcelium/run_regression.py [--jobs 8]          tat ca (364 lan chay)
  python3 xcelium/run_regression.py --only apb,ahb,axi,amba,rtl_demo,lattice_ip,vivado_ip
  python3 xcelium/run_regression.py --only axi_ram_forencich --test axi_ram_burst_test
Tuy chon: --seeds 12345,1,2,3 (cac test ngau nhien cua VIP); --no-cov (khong do coverage);
--rerun-failed (chi chay lai cac test FAIL trong results.csv).

Test pass khi phan tong ket cua UVM co UVM_ERROR = 0 va UVM_FATAL = 0.
Ket qua: regression/xcelium/results/ (summary.txt, results.csv, compare_questa.txt, *cov_*.txt).
Moi lan chay cap nhat cac dong cua nhung test vua chay, cac dong khac trong results.csv giu nguyen.
"""
import argparse, collections, csv, os, re, sys
from xrun_lib import *
from suites import BASE_SEED, RTL_SEED, SEEDS

RES = os.path.join(OUT, 'results')
FIELDS = ['Group', 'Suite', 'Test', 'Seed', 'UVM_ERROR', 'UVM_FATAL', 'Result', 'BugsDetected', 'SimErrors']
SMOKE = [('apb', 'apb_sanity_test'), ('ahb', 'ahb_sanity_test'), ('axi', 'axi_sanity_test'),
         ('amba', 'amba_xil_soc_perf_test'), ('axi_ram_forencich', 'axi_ram_basic_test')]
Run = collections.namedtuple('Run', 'suite test top plus seed log')


def group_of(suite):
    g = SUITES[suite]['group']
    return 'vip_' + suite if g == 'vip' else g


def runs_of(suite, seeds, base=None):
    """Cac lan chay cua mot bo test. Bo test RTL chay mot seed, giong ban Questa.
    base: thay seed goc, dung de chay lai tat ca voi mot seed khac."""
    s, out = SUITES[suite], collections.OrderedDict()
    base = base or (BASE_SEED if s['group'] == 'vip' else RTL_SEED)
    items = [(t, base) for t in s['tests']]
    items += [(t, sd) for t in s['rand'] for sd in [base] + [x for x in seeds if x != base]]
    for spec, seed in items:
        p = spec.split('@')
        log = p[0].replace('#', '_') + ('' if seed == base else '_s' + seed)
        out[log] = Run(suite, p[0].split('#')[0], p[1] if len(p) > 1 and p[1] else s['top'],
                       tuple(p[2:]), seed, log)
    return list(out.values())


def logfile(r):
    return os.path.join(RES, r.suite, r.log + '.log')


def cov_kind(suite):
    s = SUITES[suite]
    return 'functional' if s['group'] == 'vip' else 'code'


def db(r):
    return BUILD + '/cov', r.suite, r.log


def judge(r):
    path = logfile(r)
    txt = read(path) if os.path.exists(path) else ''
    e, f = verdict(txt)
    return dict(Group=group_of(r.suite), Suite=r.suite, Test=r.log, Seed=r.seed, UVM_ERROR=e, UVM_FATAL=f,
                Result='PASS' if (e, f) == (0, 0) else 'FAIL',
                BugsDetected=' '.join(re.findall(r'BUG DETECTED: (\S+)', txt)) if txt else 'NO_LOG',
                SimErrors=' '.join(sorted(set(sim_errors(txt)))))


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def summary(rows):
    g = collections.OrderedDict()
    for r in rows:
        g.setdefault(r['Group'], []).append(r['Result'] == 'PASS')
    L = ['%-12s tests=%3d  pass=%3d  fail=%3d' % (k, len(v), sum(v), len(v) - sum(v)) for k, v in g.items()]
    n = [r['Result'] == 'PASS' for r in rows]
    L.append('%-12s tests=%3d  pass=%3d  fail=%3d' % ('TOTAL', len(n), sum(n), len(n) - sum(n)))
    return '\n'.join(L) + '\n'


def compare(rows):
    """So voi ket qua QuestaSim da luu trong regression/results/results.csv."""
    key = lambda r: (r['Suite'], r['Test'])
    ref = {key(r): r for r in load(os.path.join(ROOT, 'regression', 'results', 'results.csv'))}
    L, same = [], 0
    for r in rows:
        q = ref.get(key(r))
        if q is None:
            L.append('%-24s %-46s khong co trong ket qua Questa' % key(r))
            continue
        bx, bq = set(r['BugsDetected'].split()), set(q['BugsDetected'].split())
        if r['Result'] == q['Result'] and bx == bq:
            same += 1
            continue
        d = [] if r['Result'] == q['Result'] else ['Questa %s, Xcelium %s' % (q['Result'], r['Result'])]
        if bq - bx: d.append('chi Questa bao: ' + ' '.join(sorted(bq - bx)))
        if bx - bq: d.append('chi Xcelium bao: ' + ' '.join(sorted(bx - bq)))
        L.append('%-24s %-46s %s' % (key(r) + ('; '.join(d),)))
    return '%d test giong het ket qua Questa, %d test khac\n' % (same, len(L)) + ''.join(x + '\n' for x in L)


def reports(names, seeds):
    """Functional coverage cua tung VIP (ban 32 bit), code coverage cua tung DUT va gop rtl_demo."""
    full = lambda n: ['/'.join(db(r)) for r in runs_of(n, seeds)]
    ok = [cov_report(full(n), n, code=cov_kind(n) == 'code')
          for n in names if cov_kind(n) == 'code' or n in ('apb', 'ahb', 'axi')]
    if any(SUITES[n]['group'] == 'rtl_demo' for n in names):
        ok.append(cov_report([d for n, s in SUITES.items() if s['group'] == 'rtl_demo' for d in full(n)], 'rtl_demo_all'))
    return all(ok)


def main():
    global RES
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='nhom hoac bo test, cach nhau dau phay')
    ap.add_argument('--test', default='', help='chi cac test co ten nay (cach nhau dau phay)')
    ap.add_argument('--seeds', default=','.join(SEEDS))
    ap.add_argument('--base-seed', help='thay seed goc cua moi test; ket qua ghi vao results_seed<N>')
    ap.add_argument('--jobs', type=int, default=4, help='so mo phong chay song song (moi cai mot license)')
    ap.add_argument('--no-cov', action='store_true')
    ap.add_argument('--no-report', action='store_true', help='do coverage nhung chua lap bao cao')
    ap.add_argument('--cov-only', action='store_true', help='chi lap bao cao tu cac coverage database da co')
    ap.add_argument('--build-only', action='store_true', help='chi compile va elaborate')
    ap.add_argument('--smoke', action='store_true')
    ap.add_argument('--rerun-failed', action='store_true')
    a = ap.parse_args()
    if a.base_seed:
        RES += '_seed' + a.base_seed
        a.seeds, a.no_cov = a.base_seed, True
    want = [x for x in a.only.split(',') if x]
    known = set(SUITES) | {s['group'] for s in SUITES.values()}
    bad = [x for x in want if x not in known]
    if bad:
        sys.exit('khong co nhom / bo test: %s\nco: %s' % (' '.join(bad), ' '.join(sorted(known))))
    runs = [r for n, s in SUITES.items() if not want or n in want or s['group'] in want
            for r in runs_of(n, a.seeds.split(','), a.base_seed)]
    if a.smoke:
        runs = [r for r in runs if (r.suite, r.log) in SMOKE]
    if a.test:
        runs = [r for r in runs if r.test in a.test.split(',') or r.log in a.test.split(',')]
    if a.cov_only:
        sys.exit(not reports(list(collections.OrderedDict.fromkeys(r.suite for r in runs)), a.seeds.split(',')))
    os.makedirs(RES, exist_ok=True)
    old = load(os.path.join(RES, 'results.csv'))
    if a.rerun_failed:
        fail = {(r['Suite'], r['Test']) for r in old if r['Result'] != 'PASS'}
        runs = [r for r in runs if (r.suite, r.log) in fail]
    if not runs:
        sys.exit('khong co test nao de chay')
    by = collections.OrderedDict()
    for r in runs:
        by.setdefault(r.suite, []).append(r)
    print('%d lan chay, %d bo test, %d song song; build: %s' % (len(runs), len(by), a.jobs, BUILD), flush=True)

    # 1. compile + elaborate; cac bo test build song song, cac top cua mot bo test lan luot
    bench = {n: Bench(n) for n in by}
    for r in [] if a.build_only else runs:  # log cu khong duoc tinh cho lan chay nay
        if os.path.exists(logfile(r)):
            os.remove(logfile(r))

    def build(n):
        ok = {}
        for top in sorted({r.top for r in by[n]}):
            ok[top] = bench[n].elab(top, 'reg_' + top, cov='' if a.no_cov else cov_kind(n))
        print('[%s] build %s' % (n, 'xong' if all(ok.values()) else 'LOI'), flush=True)
        return n, ok
    built = dict(pmap(build, by, min(a.jobs, 8)))
    if a.build_only:
        bad = [n for n in by if not all(built[n].values())]
        print('%d bo test, %d bo build loi: %s' % (len(by), len(bad), ' '.join(bad)))
        sys.exit(bool(bad))

    # 2. chay
    def one(r):
        if os.path.exists(logfile(r)):
            os.remove(logfile(r))      # elaborate loi thi khong doc nham log cua lan truoc
        if built[r.suite][r.top]:
            bench[r.suite].run('reg_' + r.top, r.test, logfile(r), r.seed, r.plus,
                               cov=None if a.no_cov else db(r))
        row = judge(r)
        print('%-4s %-24s %-46s seed %s%s' % (row['Result'], r.suite, r.log, r.seed,
              '  loi simulator: ' + row['SimErrors'] if row['SimErrors'] else ''), flush=True)
        return row
    rows = pmap(one, runs, a.jobs)

    # 3. ket qua: thay cac dong vua chay, giu thu tu cua bang bo test
    if a.smoke:
        print('\n' + summary(rows))
        return sys.exit(any(r['Result'] != 'PASS' for r in rows))
    new = {(r['Suite'], r['Test']): r for r in old if r['Suite'] in SUITES}
    new.update({(r['Suite'], r['Test']): r for r in rows})
    order = {n: i for i, n in enumerate(SUITES)}
    allrows = sorted(new.values(), key=lambda r: order[r['Suite']])
    with open(os.path.join(RES, 'results.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, restval='', lineterminator='\n')
        w.writeheader()
        w.writerows(allrows)
    write(os.path.join(RES, 'summary.txt'), summary(allrows))
    write(os.path.join(RES, 'compare_questa.txt'), compare(allrows))
    print('\n' + summary(allrows))
    for r in rows:
        if r['Result'] != 'PASS':
            print('FAIL %-24s %-46s %s' % (r['Suite'], r['Test'], fwd(os.path.join(RES, r['Suite'], r['Test'] + '.log'))))

    if not a.no_cov and not a.no_report:
        reports(by, a.seeds.split(','))
    sys.exit(any(r['Result'] != 'PASS' for r in rows))


if __name__ == '__main__':
    main()
