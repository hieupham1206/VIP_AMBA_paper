#!/usr/bin/env python3
"""Tinh moi con so cua bai bao co nguon tu mo phong, dat canh gia tri trong bai bao.

  python3 xcelium/paper_data.py             doc regression/xcelium/, ghi regression/xcelium/paper_data.txt va .csv
  python3 xcelium/paper_data.py --questa    doc ket qua Questa trong regression/ (de kiem tra chinh script nay)
Cac hieu theo cap seed va ty so tinh tu bo dem goc (PERF_RAW), chua lam tron.
Muc nao chua co du lieu thi ghi THIEU, cac muc khac van duoc tinh.
"""
import csv, glob, io, os, re, statistics, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'scripts')]
from perf_stats import FIGS, ROW, STALLED, T975

QUESTA = '--questa' in sys.argv
REG = os.path.join(ROOT, 'regression') if QUESTA else os.environ.get('XRUN_OUT', os.path.join(ROOT, 'regression', 'xcelium'))
EXP = os.path.join(ROOT, 'experiments', 'results') if QUESTA else os.path.join(REG, 'paper_exp')
SEEDS = os.environ.get('PAPER_SEEDS', '1,2,3,4,5,6,7,8,9,10').split(',')
RAW = re.compile(r'PERF_RAW \S*\.env\.(\w+)_env\.perf_mon (cycles=.*)')
ITEMS = []        # (muc, noi dung, gia tri trong bai, gia tri do duoc)


def text(*p):
    with open(os.path.join(*p), encoding='utf-8-sig', errors='replace') as f:
        return f.read()


def table(*p):
    return list(csv.DictReader(io.StringIO(text(*p))))


_runs = {}


def run(exp, point, seed):
    """{port: so lieu} cua mot lan chay; '' la thong tin chung."""
    k = (exp, point, seed)
    if k not in _runs:
        t = text(REG, 'perfstats', '%s_%s_s%s.log' % k)
        d = {}
        for m in ROW.finditer(t):
            g = m.groups()
            d[g[0]] = dict(zip(FIGS, map(float, g[3:])))
        for m in RAW.finditer(t):
            r = {a: int(b) for a, b in re.findall(r'(\w+)=(\d+)', m.group(2))}
            p = d[m.group(1)]
            c = r['cycles']
            p.update(r, stall=100.0 * r['stall'] / c, util=100.0 * r['busy'] / c,
                     bw=100.0 * (r['wr_bytes'] + r['rd_bytes']) / c, L=(r['wr_lat_sum'] + r['rd_lat_sum']) / c,
                     n=r['wr_count'] + r['rd_count'])
            for w in ('wr', 'rd'):
                p[w + '_lat'] = r[w + '_lat_sum'] / r[w + '_count'] if r[w + '_count'] else 0.0
        ck = re.search(r'checks / errors\s*:\s*(\d+) / (\d+)', t)
        d[''] = dict(ok=bool(re.search(r'UVM_ERROR :\s*0\b', t) and re.search(r'UVM_FATAL :\s*0\b', t)),
                     stalled=STALLED.search(t).group(1), checks=int(ck.group(1)), errors=int(ck.group(2)))
        _runs[k] = d
    return _runs[k]


def vals(exp, point, port, f):
    f = f if callable(f) else (lambda p, k=f: p[k])
    return [f(run(exp, point, s)[port]) for s in SEEDS]


mean = lambda v: statistics.mean(v)
avg = lambda *a: mean(vals(*a))


def ms(v, n=1):
    return '%.*f+-%.*f' % (n, mean(v), n, statistics.stdev(v))


def paired(b, a, n=1):
    """Hieu b - a theo tung seed: trung binh va khoang tin cay 95%."""
    d = [y - x for x, y in zip(a, b)]
    h = T975[len(d)] * statistics.stdev(d) / len(d) ** 0.5
    m = mean(d)
    return '%+.*f (%+.*f to %+.*f)' % (n, m, n, m - h, n, m + h)


def item(sec, what, paper, f):
    try:
        v = f()
    except (OSError, KeyError, IndexError, ValueError, AttributeError, ZeroDivisionError, statistics.StatisticsError) as e:
        v = 'THIEU (%s: %s)' % (type(e).__name__, str(e)[-90:])
    ITEMS.append((sec, what, paper, v))


# ---------------------------------------------------------------- cac bang
def base_row(exp, port):
    v = lambda f: vals(exp, 'base', port, f)
    return '%.1f | %.1f | %s | %.1f | %.1f | %.2f' % (
        mean(v('bw')), mean(v('util')), ms(v('stall')), mean(v('wr_lat')), mean(v('rd_lat')), mean(v('L')))


both = lambda p: (p['wr_lat_sum'] + p['rd_lat_sum']) / (p['wr_count'] + p['rd_count'])


def dma_row(exp, pt):
    a, h = avg(exp, pt, 'apb_bus', both), avg(exp, pt, 'ahb_m01', both)
    return '%.1f | %.1f | %.1f | %s | %s' % (a, h, h - a, ms(vals(exp, pt, 'ahb_m01', 'peak')), ms(vals(exp, pt, 'dma', 'stall')))


def in_xbar(exp, pt, w):
    """Thoi gian trong crossbar cua SoC 2: latency vao tru trung binh co trong so cua hai cong ra (cong thuc 3)."""
    r = []
    for s in SEEDS:
        d = run(exp, pt, s)
        o = [d['axi_m00'], d['axi_m01']]
        n = sum(p[w + '_count'] for p in o)
        r.append(d['axi_rs'][w + '_lat'] - sum(p[w + '_lat_sum'] for p in o) / n)
    return mean(r)


def xil_row(exp, pt):
    return '%s | %.1f | %.1f | %.2f | %.1f / %.1f | %s' % (
        ms(vals(exp, pt, 'axi_rs', 'stall')), avg(exp, pt, 'cpu0', 'wr_lat'), avg(exp, pt, 'cpu0', 'rd_lat'),
        avg(exp, pt, 'cpu0', 'L'), in_xbar(exp, pt, 'wr'), in_xbar(exp, pt, 'rd'),
        ms(vals(exp, pt, 'cpu0', 'peak'), 0))


def pct(a, b):
    return '%+.0f%%' % (100.0 * (b / a - 1))


def d2(exp, a, b, port, f, n=1):
    return lambda: paired(vals(exp, b, port, f), vals(exp, a, port, f), n)


def exact(pt):
    """Moi transaction qua bridge mat dung 2S+5 chu ky?"""
    want = 2 * int(pt) + 5
    v = {(run('syncdepth', pt, s)['ahb_m01'][k]) for s in SEEDS for k in ('wr_lat_min', 'wr_lat_max', 'rd_lat_min', 'rd_lat_max')}
    return 'dung %d' % want if v == {want} else 'KHONG: tu %d den %d, cong thuc %d' % (min(v), max(v), want)


BASE = [(e, s) for e in ('base_open', 'base_xil') for s in SEEDS]


def build():
    S = 'V-C Kiem tra dung sai'
    item(S, 'so phep kiem tra end-to-end trong 20 lan chay / loi', '535,192 / 0', lambda: '{:,} / {}'.format(
        sum(run(e, 'base', s)['']['checks'] for e, s in BASE), sum(run(e, 'base', s)['']['errors'] for e, s in BASE)))
    item(S, 'so lan chay hieu nang co loi UVM (moi thi nghiem)', '0', lambda: str(sum(
        not re.search(r'UVM_ERROR :\s*0\b', text(p)) for p in glob.glob(os.path.join(REG, 'perfstats', '*_s*.log'))
        if not os.path.basename(p).startswith(('vopt', 'streams')))))
    res = lambda: table(REG, 'results', 'results.csv')
    FLT = [('PSTRB bi ep ve 0', 'amba_fault_test_pstrb', 'SYS_SLV_RDATA'), ('PWDATA sai', 'amba_fault_test_pwdata', 'SYS_SLV_RDATA'),
           ('dao bit dia chi AW', 'amba_soc_fault_test_awaddr', 'SYS_ROUTE SYS_WR_LOST'),
           ('HRDATA sai', 'amba_soc_fault_test_hrdata', 'SYS_RDATA'), ('hai PSELx', 'amba_soc_fault_test_psel', 'APB_PSEL_ONEHOT SYS_ROUTE')]
    for n, t, w in FLT:
        item(S, 'loi chen o muc he thong: ' + n, w, lambda t=t: [r['Result'] + ': ' + ' '.join(sorted(r['BugsDetected'].split()))
                                                              for r in res() if r['Test'] == t][0].replace('PASS: ', ''))

    S = 'IV-C Kiem dinh bo dem'
    item(S, 'phep do bus khop phep do tham chieu', '81 / 81', lambda: '%d / %d' % (
        len(re.findall(r'\bMATCH\b', text(REG, 'perfval', 'summary.txt'))), len(re.findall(r'^\w+_s\d+\s', text(REG, 'perfval', 'summary.txt'), re.M))))

    def formula():
        n = bad = 0
        for t in ('apb/apb_vip_perf_check_test', 'ahb/ahb_perf_check_test', 'axi/axi_vip_perf_check_test'):
            for a, b in re.findall(r'\[PERF_CHECK\].*?expected (\d+), measured (\d+)', text(REG, 'results', t + '.log')):
                n, bad = n + 1, bad + (a != b)
        return '%d / %d' % (n - bad, n)
    item(S, 'phep so voi cong thuc', '80 / 80', formula)
    for v, w in (('apb', '1.8'), ('ahb', '?'), ('axi', '?')):
        item(S, 'CPU tiet kiem khi bo bo do hieu nang, %s (%%, trong bai: nhieu nhat 5.2)' % v.upper(), 'xem khoang',
             lambda v=v: '%.1f' % (100 - float(re.search(r'^%s\s+no perf monitor .*?([\d.]+)%% of full' % v, text(REG, 'simcost', 'summary.txt'), re.M).group(1))))

    S = 'V-A Cau hinh'
    item(S, 'do dai lan chay, chu ky (min - max, 20 lan chay goc)', '4,193 - 10,304', lambda: '{:,} - {:,}'.format(
        min(run(e, 'base', s)['cpu0']['cycles'] for e, s in BASE), max(run(e, 'base', s)['cpu0']['cycles'] for e, s in BASE)))

    S = 'Bang III (bandwidth | busy | stall | write lat | read lat | L)'
    P = dict(base_open=[('cpu0', '113.2 | 23.4 | 31.3+-2.6 | 16.8 | 22.4 | 0.85'), ('axi_mem', '223.6 | 35.4 | 11.2+-0.9 | 15.9 | 21.7 | 1.60'),
                        ('dma', '46.2 | 11.6 | 84.3+-0.8 | 8.3 | 8.3 | 0.96'), ('ahb_m01', '30.6 | 7.6 | 84.2+-0.8 | 12.0 | 12.0 | 0.92'),
                        ('apb_bus', '30.6 | 23.0 | 7.7+-0.9 | 2.0 | 2.0 | 0.15')],
             base_xil=[('cpu0', '237.9 | 51.4 | 62.4+-1.2 | 35.2 | 37.8 | 3.07'), ('axi_rs', '237.9 | 50.5 | 83.4+-1.3 | 24.1 | 24.7 | 2.05'),
                       ('axi_m00', '110.5 | 25.3 | 6.8+-0.5 | 15.6 | 14.3 | 0.61'), ('axi_m01', '127.0 | 31.8 | 59.5+-4.3 | 16.1 | 17.0 | 0.70')])
    for e, n in (('base_open', 'SoC 1'), ('base_xil', 'SoC 2')):
        for p, w in P[e]:
            item(S, '%s %s' % (n, p), w, lambda e=e, p=p: base_row(e, p))
    S = 'V-D So lieu tung bus'
    item(S, 'SD lon nhat cua stall tren moi bus', '4.3', lambda: '%.1f' % max(
        statistics.stdev(vals(e, 'base', p, 'stall')) for e in ('base_open', 'base_xil') for p in run(e, 'base', '1') if p))
    for e, n, w in (('base_open', 'SoC 1', 'dma x10'), ('base_xil', 'SoC 2', 'axi_rs x10')):
        def most(e=e):
            v = [run(e, 'base', s)['']['stalled'] for s in SEEDS]
            return ' '.join('%s x%d' % (k, v.count(k)) for k in sorted(set(v)))
        item(S, 'bus stall nhieu nhat moi seed, ' + n, w, most)

    S = 'V-E Case 1, bang IV (lat APB | lat AHB | dD | peak | stall dma)'
    for e, pt, n, w in (('apbwait', '0', 'S=3, wait 0', '1.0 | 11.0 | 10.0 | 35.0+-0.4 | 83.0+-0.8'),
                        ('apbwait', '2', 'S=3, wait 0-2', '1.5 | 11.5 | 10.0 | 34.0+-0.4 | 83.7+-0.9'),
                        ('apbwait', '4', 'S=3, wait 0-4', '2.0 | 12.0 | 10.0 | 32.9+-0.8 | 84.3+-0.8'),
                        ('apbwait', '8', 'S=3, wait 0-8', '3.1 | 13.1 | 10.0 | 31.6+-0.8 | 85.5+-0.9'),
                        ('syncdepth', '4', 'S=4, wait 0', '1.0 | 13.0 | 12.0 | 30.0+-0.4 | 85.4+-0.7'),
                        ('syncdepth', '5', 'S=5, wait 0', '1.0 | 15.0 | 14.0 | 26.2+-0.2 | 87.2+-0.7'),
                        ('syncdepth', '6', 'S=6, wait 0', '1.0 | 17.0 | 16.0 | 23.1+-0.2 | 88.6+-0.6')):
        item(S, n, w, lambda e=e, pt=pt: dma_row(e, pt))
    S = 'V-E Case 1'
    item(S, 'dD/D cua bridge o cau hinh goc', '83%', lambda: '%.0f%%' % (100 * (1 - avg('base_open', 'base', 'apb_bus', both) / avg('base_open', 'base', 'ahb_m01', both))))
    item(S, 'rho cua dma', '0.96', lambda: '%.2f' % avg('base_open', 'base', 'dma', 'L'))
    item(S, 'stall dma, wait 0-4 -> 0 (diem %)', '-1.3 (-1.4 to -1.2)', d2('apbwait', '4', '0', 'dma', 'stall'))
    item(S, 'peak ahb_m01, wait 0-4 -> 0 (MB/s)', '+2.0 (+1.4 to +2.7)', d2('apbwait', '4', '0', 'ahb_m01', 'peak'))
    for s in '3456':
        item(S, 'S=%s: moi transaction mat dung 2S+5 chu ky' % s, 'dung %d' % (2 * int(s) + 5), lambda s=s: exact(s))
    item(S, 'peak / gioi han 400/(2S+5), S=3..6 (%)', '96.1 - 98.1', lambda: '%.1f - %.1f' % (lambda v: (min(v), max(v)))(
        [100 * avg('syncdepth', s, 'ahb_m01', 'peak') * (2 * int(s) + 5) / 400 for s in '3456']))

    S = 'V-F Case 2, bang V (stall axi_rs | write | read | L | trong crossbar w/r | peak cpu0)'
    for e, pt, n, w in (('xil_accept', '2', 'gioi han 2', '83.4+-1.3 | 35.2 | 37.8 | 3.07 | 8.3 / 9.0 | 278+-10'),
                        ('xil_accept', '4', 'gioi han 4', '81.7+-1.6 | 35.1 | 37.7 | 3.07 | 8.3 / 9.1 | 278+-10'),
                        ('xil_accept', '8', 'gioi han 8', '81.7+-1.6 | 35.1 | 37.7 | 3.07 | 8.3 / 9.1 | 278+-10'),
                        ('xil_target', 'mem', 'chi axi_mem', '40.4+-2.4 | 21.6 | 20.0 | 2.58 | 0.8 / 0.9 | 442+-24'),
                        ('xil_target', 'ahb', 'chi ahb_mem', '93.9+-1.0 | 58.1 | 75.0 | 3.55 | 31.1 / 32.2 | 167+-3')):
        item(S, n, w, lambda e=e, pt=pt: xil_row(e, pt))
    S = 'V-F Case 2'
    for w, v in (('wr', '11.0'), ('rd', '13.1')):
        item(S, 'latency cpu0 - axi_rs, ' + w, v, lambda w=w: '%.1f' % (
            avg('base_xil', 'base', 'cpu0', w + '_lat') - avg('base_xil', 'base', 'axi_rs', w + '_lat')))
    item(S, 'rho cua cpu0 (L/4)', '0.77', lambda: '%.2f' % (avg('base_xil', 'base', 'cpu0', 'L') / 4))
    item(S, 'outstanding lon nhat o axi_m01, moi seed', '1', lambda: '%d' % max(vals('base_xil', 'base', 'axi_m01', 'max_outstanding')))
    item(S, 'stall axi_rs, gioi han 2 -> 4', '-1.7 (-2.2 to -1.2)', d2('xil_accept', '2', '4', 'axi_rs', 'stall'))
    lat = lambda p: both(p)
    item(S, 'latency cpu0, gioi han 2 -> 4', '-0.1 (-0.2 to +0.1)', d2('xil_accept', '2', '4', 'cpu0', lat))
    item(S, 'stall axi_rs, gioi han 4 -> 8', '+0.0 (+0.0 to +0.0)', d2('xil_accept', '4', '8', 'axi_rs', 'stall'))
    item(S, 'stall axi_rs, hai dich -> chi axi_mem', '-43.0 (-45.4 to -40.6)', d2('xil_target', 'both', 'mem', 'axi_rs', 'stall'))
    for w, v in (('wr', '-39%'), ('rd', '-47%')):
        item(S, 'latency cpu0, hai dich -> chi axi_mem, ' + w, v, lambda w=w: pct(avg('xil_target', 'both', 'cpu0', w + '_lat'), avg('xil_target', 'mem', 'cpu0', w + '_lat')))
    item(S, 'bandwidth cpu0, hai dich -> chi axi_mem', '238 -> 331, +39%', lambda: (lambda a, b: '%.0f -> %.0f, %s' % (a, b, pct(a, b)))(
        avg('xil_target', 'both', 'cpu0', 'bw'), avg('xil_target', 'mem', 'cpu0', 'bw')))

    def b1(f):
        r = table(EXP, 'b1_axi_rs_stalls.csv')
        t = lambda *k: sum(int(x[c]) for x in r for c in k)
        return f(r, t, t('stall_vcd'))
    item(S, 'stall dem tu VCD = dem boi monitor (so seed)', '10 / 10', lambda: b1(lambda r, t, n: '%d / %d' % (sum(x['stall_vcd'] == x['stall_monitor'] for x in r), len(r))))
    item(S, 'tong so chu ky stall cua axi_rs', '37,986', lambda: b1(lambda r, t, n: '{:,}'.format(n)))
    item(S, 'do luat ID (trong do dang o gioi han)', '67.6% (9.1%)', lambda: b1(lambda r, t, n: '%.1f%% (%.1f%%)' % (
        100.0 * t('id_rule', 'id_rule_at_limit') / n, 100.0 * t('id_rule_at_limit') / n)))
    item(S, 'cho dau ra cua chinh no', '26.4%', lambda: b1(lambda r, t, n: '%.1f%%' % (100.0 * t('limit', 'own_dest', 'target_addr', 'target_w') / n)))
    item(S, 'pipeline cua crossbar hoac dia chi cua chinh no', '6.0%', lambda: b1(lambda r, t, n: '%.1f%%' % (100.0 * t('pipeline', 'w_before_aw') / n)))
    item(S, 'chu ky co transaction toi ca hai dau ra (doc, ghi)', '0, 0', lambda: ', '.join(re.search(
        r'both outputs in flight: reads (\d+), writes (\d+)', text(EXP, 'b1_axi_rs_stalls.txt')).groups()))
    item(S, 'chu ky luat ID ma dau ra cua no dang ranh', 'tat ca', lambda: (lambda v: 'tat ca' if v and all(a == b for a, b in v) else str(v))(
        re.findall(r'^ID-rule cycles.*?: (\d+) of (\d+)', text(EXP, 'b1_axi_rs_stalls.txt'), re.M)))

    S = 'V-G Case 3'
    item(S, 'latency ghi cpu0, tre bo nho 0 -> 0-16', '+10.3 (+10.1 to +10.5)', d2('memdelay', '0', '16', 'cpu0', 'wr_lat'))
    item(S, 'stall cpu0, tre bo nho 0 -> 0-16', '-0.4 (-1.0 to +0.1)', d2('memdelay', '0', '16', 'cpu0', 'stall'))
    item(S, 'stall cpu0, S_THREADS 2 -> 16 (4 stream)', '-1.8 (-2.4 to -1.3)', d2('threads', 's4_t2', 's4_t16', 'cpu0', 'stall'))
    item(S, 'latency doc cpu0, S_THREADS 2 -> 16', '+1.0 (+0.7 to +1.4)', d2('threads', 's4_t2', 's4_t16', 'cpu0', 'rd_lat'))
    item(S, 'peak axi_mem, S_THREADS 2 -> 16', '+1 (-3 to +5)', d2('threads', 's4_t2', 's4_t16', 'axi_mem', 'peak', 0))
    item(S, 'peak axi_mem, M_ISSUE 4 -> 16 (8 stream)', '+0.7 (-2.3 to +3.6)', d2('issue', 's8_i4', 's8_i16', 'axi_mem', 'peak'))
    pk = lambda s: avg('threads', 's%d_t2' % s, 'axi_mem', 'peak')
    item(S, 'peak axi_mem, 1 -> 4 stream (lan)', '2.5', lambda: '%.1f' % (pk(4) / pk(1)))
    item(S, 'peak axi_mem, 4 -> 8 va 8 -> 16 stream', '+5%, +1%', lambda: '%s, %s' % (pct(pk(4), pk(8)), pct(pk(8), pk(16))))
    item(S, 'latency doc cpu0, 4 -> 8 stream', '+13%', lambda: pct(avg('threads', 's4_t2', 'cpu0', 'rd_lat'), avg('threads', 's8_t2', 'cpu0', 'rd_lat')))
    item(S, 'peak axi_mem voi 8 stream / 800 MB/s', '81%', lambda: '%.0f%%' % (pk(8) / 8))
    for s in (1, 2, 4, 8, 16):
        item(S, 'hinh 3, %d stream: peak axi_mem | latency doc cpu0' % s, 'hinh 3', lambda s=s: ms(vals('threads', 's%d_t2' % s, 'axi_mem', 'peak')) +
             ' | ' + ms(vals('threads', 's%d_t2' % s, 'cpu0', 'rd_lat')))
    item(S, 'stall cpu0 khi cpu1 nghi', '20.3', lambda: '%.1f' % avg('cpu1idle', 'cpu1idle', 'cpu0', 'stall'))
    item(S, 'stall cpu0, cho cpu1 nghi', '-11.1 (-11.8 to -10.3)', d2('cpu1idle', 'both', 'cpu1idle', 'cpu0', 'stall'))
    item(S, 'latency doc cpu0, cho cpu1 nghi', '-5.9 (-6.5 to -5.4)', d2('cpu1idle', 'both', 'cpu1idle', 'cpu0', 'rd_lat'))

    def c1(pt, k):
        return [float(r[k]) for r in sorted(table(EXP, 'c1_direct_seeds.csv'), key=lambda r: int(r['seed'])) if r['point'] == pt and r['port'] == 'cpu0']
    item(S, 'dia chi cho o dau vao crossbar, ghi / doc (cpu1 nghi)', '5.6 / 4.3', lambda: '%.1f / %.1f' % (mean(c1('xbar_idle', 'aw_wait')), mean(c1('xbar_idle', 'ar_wait'))))
    item(S, 'stall cpu0: qua crossbar -> noi thang', '20.2 -> 3.3', lambda: '%.1f -> %.1f' % (mean(c1('xbar_cmp', 'stall')), mean(c1('direct', 'stall'))))
    item(S, 'hieu stall', '-16.9 (-17.9 to -15.8)', lambda: paired(c1('direct', 'stall'), c1('xbar_cmp', 'stall')))
    item(S, 'hieu peak cpu0', '+97 (+85 to +110)', lambda: paired(c1('direct', 'peak'), c1('xbar_cmp', 'peak'), 0))
    item(S, 'dia chi cho khi noi thang, ghi / doc', '0.0 / 0.0', lambda: '%.1f / %.1f' % (mean(c1('direct', 'aw_wait')), mean(c1('direct', 'ar_wait'))))

    def cnt():
        t = text(EXP, 'c1_rtl_count.txt')
        rd, wr = t.split('write addresses:')
        f = lambda s, k: float(re.search(k + r'\s+([\d.]+)', s).group(1))
        n = lambda s, k: int(re.search(k, s).group(1).replace(',', ''))
        return dict(n=n(rd, r'read addresses: ([\d,]+)') + n(wr, r'^ ([\d,]+)'), rd=(f(rd, 'mean wait'), f(rd, 'registered ready'), f(rd, r'\(third ID in flight\)')),
                    wr=(f(wr, 'mean wait'), f(wr, 'registered ready'), f(wr, r'\(third ID in flight\)'), f(wr, 'request waits for the output')),
                    other=[float(x) for x in re.findall(r'^  other\s+([\d.]+)', t, re.M)])
    item(S, 'so dia chi da phan loai', '3,782', lambda: '{:,}'.format(cnt()['n']))
    item(S, 'doc: cho = 3 tang + gioi han ID', '4.4 = 3.0 + 1.4', lambda: '%.1f = %.1f + %.1f' % cnt()['rd'])
    item(S, 'ghi: cho = 3 tang + gioi han ID + burst truoc', '5.6 = 3.0 + 1.1 + 1.5', lambda: '%.1f = %.1f + %.1f + %.1f' % cnt()['wr'])
    item(S, 'chu ky cho khong giai thich duoc (doc, ghi)', '0.0, 0.0', lambda: ', '.join('%.1f' % x for x in cnt()['other']))

    S = 'V-I Thiet ke ben thu ba'
    item(S, 'regression pass / tong', '364 / 364', lambda: '%d / %d' % (sum(r['Result'] == 'PASS' for r in res()), len(res())))
    item(S, 'test RTL ma nguon mo / vendor IP', '131 / 85', lambda: '%d / %d' % (sum(r['Group'] == 'rtl_demo' for r in res()), sum(r['Group'] in ('lattice_ip', 'vivado_ip') for r in res())))
    item(S, 'lan chay khai bao loi va phat hien du', '74', lambda: str(sum(bool(r['BugsDetected'].strip()) and r['Result'] == 'PASS' for r in res())))
    item(S, 'loi don diem da chen / phat hien', '20 / 20', lambda: (lambda r: '%d / %d' % (len(r), sum(x['detected'] == 'yes' for x in r)))(table(REG, 'fault_injection', 'results.csv')))


def bugs():
    """Loi ma tung bo test cua thiet ke ma nguon mo bao duoc, de doi chieu voi bang VI."""
    d = {}
    for r in table(REG, 'results', 'results.csv'):
        if r['Group'] == 'rtl_demo' and r['BugsDetected'].strip():
            d.setdefault(r['Suite'], []).append('%-46s %s  %s' % (r['Test'], r['Result'], ' '.join(sorted(r['BugsDetected'].split()))))
    return d


if __name__ == '__main__':
    build()
    L, sec = [], ''
    for s, w, p, v in ITEMS:
        if s != sec:
            L += ['', '== ' + s]
            sec = s
        L += ['%-3s %s' % ('' if v == p or p in ('hinh 3', 'xem khoang') else '*' if not v.startswith('THIEU') else '!', w),
              '       bai bao : ' + p, '       do duoc : ' + v]
    miss = sum(i[3].startswith('THIEU') for i in ITEMS)
    head = ['So lieu cua bai bao (%s): %d muc, %d muc thieu du lieu' % ('Questa' if QUESTA else 'Xcelium', len(ITEMS), miss),
            'Dau * : khac bai bao; dau ! : thieu du lieu. Hieu theo cap seed ghi kem khoang tin cay 95%.']
    try:
        for s, r in bugs().items():
            L += ['', '-- bang VI, ' + s] + ['   ' + x for x in r]
    except OSError:
        pass
    txt = '\n'.join(head + L) + '\n'
    if QUESTA:
        sys.stdout.buffer.write(txt.encode('utf-8'))
    else:
        os.makedirs(REG, exist_ok=True)
        with io.open(os.path.join(REG, 'paper_data.txt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(txt)
        with io.open(os.path.join(REG, 'paper_data.csv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['section', 'item', 'paper', 'measured'])
            w.writerows(ITEMS)
        print(head[0] + '; xem ' + os.path.join(REG, 'paper_data.txt'))
