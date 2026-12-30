#!/usr/bin/env python3
"""Chen 20 loi don diem vao RTL ben thu ba (danh sach trong scripts/fault_injection.py), chay bang Xcelium.

  python3 xcelium/run_fault_injection.py [--jobs 4] [--only F01,F07]
Truoc het chay cac test do, cung seed, tren RTL nguyen ban; test nao khong pass o buoc nay
thi khong duoc dung de ket luan. Mo phong hong (khong co tong ket cua UVM) duoc ghi SIM_ERROR.
Ket qua: regression/xcelium/fault_injection/results.csv va summary.txt
"""
import argparse, csv
from xrun_lib import *
import fault_injection as fi

fi.IDS = re.compile(fi.IDS.pattern.replace('^# ', '^(?:# )?'), re.M)   # log cua Xcelium khong co dau "# "
FOUT = os.path.join(OUT, 'fault_injection')
SEED = '1'
BASELINE = {}      # (bo test, test) -> pass tren RTL nguyen ban


def run_baseline(sc):
    b = Bench(sc['suite'], 'fault_nguyen_ban')
    ok = b.elab(sc['top'], 'fault', access='')
    for t in sc['tests']:
        log = '%s/fault/nguyen_ban/%s_%s.log' % (BUILD, sc['suite'], t)
        good = ok and b.run('fault', t, log, SEED, timeout=RUN_TIMEOUT_S) is not None and passed(read(log))
        BASELINE[sc['suite'], t] = good
        if not good:
            print('RTL nguyen ban: %s %s KHONG pass, bo qua test nay' % (sc['suite'], t), flush=True)


def run_fault(fault):
    fid, name, f, line, old, new, effect = fault
    row = dict(id=fid, design=name, file=os.path.basename(f), line=line, old=old, new=new, effect=effect,
               detected='no', test='', by='', rules='')
    src = read(os.path.join(ROOT, f)).split('\n')
    if src[line - 1].count(old) != 1:
        row['detected'] = 'EDIT_NOT_FOUND'
        return row
    src[line - 1] = src[line - 1].replace(old, new)
    edited = '%s/fault/%s/%s' % (BUILD, fid, os.path.basename(f))
    write(edited, '\n'.join(src))
    for _, sc in fi.suites(fi.DESIGNS[name]):
        b = Bench(sc['suite'], 'fault_' + fid, swap={f: edited})
        if not b.elab(sc['top'], 'fault', access=''):
            row.update(detected='COMPILE_ERROR')
            return row
        for t in sc['tests']:
            if not BASELINE[sc['suite'], t]:
                continue
            log = '%s/fault/%s/%s.log' % (BUILD, fid, t)
            rc = b.run('fault', t, log, SEED, timeout=fi.TIMEOUT_S)
            txt = read(log)
            if rc is None:
                cats, rules = {'timeout'}, {'SIM_HANG'}
            elif min(verdict(txt)) < 0:
                row.update(detected='SIM_ERROR', test=t)
                print('%s mo phong hong: %s' % (fid, log), flush=True)
                return row
            elif fi.failed(txt):
                cats, rules = fi.classify(txt)
            else:
                continue
            row.update(detected='yes', test=t, by=' '.join(sorted(cats or {'other'})), rules=' '.join(sorted(rules)))
            print('%s phat hien: %s %s' % (fid, t, row['rules']), flush=True)
            return row
    print('%s KHONG phat hien' % fid, flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    faults = [f for f in fi.FAULTS if not a.only or f[0] in a.only.split(',')]
    base = {sc['suite']: sc for f in faults for _, sc in fi.suites(fi.DESIGNS[f[1]])}
    pmap(run_baseline, list(base.values()), a.jobs)
    rows = pmap(run_fault, faults, a.jobs)
    os.makedirs(FOUT, exist_ok=True)
    with open(os.path.join(FOUT, 'results.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    txt = 'RTL nguyen ban: %d test, %d pass\n' % (len(BASELINE), sum(BASELINE.values()))
    txt += '%d faults, %d detected\n' % (len(rows), sum(r['detected'] == 'yes' for r in rows))
    for c in ('checker', 'SVA', 'timeout', 'scoreboard', 'read-back'):
        txt += '  %-10s %d\n' % (c, sum(c in r['by'].split() for r in rows))
    write(os.path.join(FOUT, 'summary.txt'), txt)
    print(txt)


if __name__ == '__main__':
    main()
