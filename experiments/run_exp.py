#!/usr/bin/env python3
"""Follow-up experiments of the journal paper (Cases 2 and 3 of Section VI).

The sources of the environment are only read: they are compiled into this
directory (sim/work, sim/xlib) and every log, waveform and result is written
under experiments. Nothing in amba/, scripts/ or regression/ changes.

  compile  Xilinx IP libraries, the VIPs, the two SoC testbenches and tb/soc1_exp_tb.sv
  b1       SoC 2, amba_xil_soc_perf_test, seeds 1-10, with a VCD of axi_rs, axi_m00 and
           axi_m01; every stall cycle of axi_rs is classified by what the waiting address
           or data beat waits for (results/b1_*.txt, .csv)
  c1       SoC 1 with cpu1 idle: cpu0 through the crossbar (soc1_exp_tb, CPU0_DIRECT=0,
           checked against the runs of cpu1idle) and cpu0 wired straight to axi_mem
           (CPU0_DIRECT=1), seeds 1-10 (results/c1_*.txt, .csv)

Usage: python experiments/run_exp.py compile|b1|c1 [--seeds 1,...] [--jobs 3]
"""
import argparse, csv, os, re, statistics, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True          # no __pycache__ in scripts/
EXP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(EXP)
SIM = os.path.join(EXP, 'sim')
LOGS = os.path.join(SIM, 'logs')
RES = os.path.join(EXP, 'results')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import perf_reference as pr             # VCD reader and sampling of the reference counters
from perf_stats import ROW, RAW, FIGS, T975
from perf_validation import XIL

fwd = lambda p: p.replace('\\', '/')


def sh(cmd, log):
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w', encoding='utf-8', errors='replace') as f:
        return subprocess.run(cmd, cwd=SIM, shell=True, stdout=f, stderr=subprocess.STDOUT).returncode


# ---------------------------------------------------------------- compile
def compile_all():
    os.makedirs(SIM, exist_ok=True)
    x = fwd(os.path.join(ROOT, 'vivado_ip', 'xilinx_rtl'))
    print('Xilinx IP libraries ...', flush=True)
    sh('vsim -c -do "do %s/compile_xilinx_rtl.do %s; quit -f"' % (x, x), os.path.join(LOGS, 'compile_xilinx.log'))
    # file list of the amba suite with absolute paths, plus the testbench of this directory
    base = os.path.join(ROOT, 'amba', 'sim')
    out = []
    for line in open(os.path.join(base, 'filelist.f')):
        s = line.strip()
        if s.startswith('+incdir+'):
            out.append('+incdir+' + fwd(os.path.normpath(os.path.join(base, s[8:]))))
        elif s and not s.startswith('//'):
            out.append(fwd(os.path.normpath(os.path.join(base, s))))
    out += ['+incdir+' + fwd(os.path.join(EXP, 'tb')), fwd(os.path.join(EXP, 'tb', 'soc1_exp_tb.sv'))]
    open(os.path.join(SIM, 'filelist_exp.f'), 'w').write('\n'.join(out) + '\n')
    print('VIPs and testbenches ...', flush=True)
    rc = sh('vlib work && vlog -work work -f filelist_exp.f -L mtiUvm -timescale 1ns/1ps -cover bcesfx',
            os.path.join(LOGS, 'compile_vlog.log'))
    print('vlog exit code %d (sim/logs/compile_vlog.log)' % rc)


def vopt(top, gen, name):
    rc = sh('vopt +acc %s %s %s -o %s' % (XIL, gen, top, name), os.path.join(LOGS, 'vopt_%s.log' % name))
    if rc:
        sys.exit('vopt %s failed (sim/logs/vopt_%s.log)' % (name, name))


# ---------------------------------------------------------------- log parsing
HSW = re.compile(r'env\.(\w+)_env\.perf_mon \[axi_perf_monitor\] \|\s+(AW|AR) Handshake Wait:\s+AVG=([\d.]+)')


def parse_log(log):
    txt = open(log, errors='replace').read()
    ok = bool(re.search(r'UVM_ERROR :\s*0\b', txt) and re.search(r'UVM_FATAL :\s*0\b', txt))
    rows = {}
    for m in ROW.finditer(txt):
        g = m.groups()
        rows[g[0]] = dict(zip(FIGS, map(float, g[3:])))
    for m in RAW.finditer(txt):
        if m.group(1) in rows:
            cyc, wb, rb, wn, rn, wl, rl = map(int, m.groups()[1:])
            rows[m.group(1)].update(cycles=cyc, wr_n=wn, rd_n=rn)
    for m in HSW.finditer(txt):
        if m.group(1) in rows:
            rows[m.group(1)][m.group(2).lower() + '_wait'] = float(m.group(3))
    raw = {}
    for m in re.finditer(r'PERF_RAW \S*\.env\.(\w+)_env\.perf_mon (cycles=.*)', txt):
        raw[m.group(1)] = dict((a, int(b)) for a, b in re.findall(r'(\w+)=(\d+)', m.group(2)))
    return ok, rows, raw


def mean_ci(v):
    m = statistics.mean(v)
    if len(v) < 2:
        return m, 0.0, 0.0
    sd = statistics.stdev(v)
    return m, sd, T975.get(len(v), 1.96) * sd / len(v) ** 0.5


# ---------------------------------------------------------------- B1
ACC = 2                                   # C_S_AXI_READ/WRITE_ACCEPTANCE of axi_crossbar_0
DEST = {0x000: 'axi_m00', 0x100: 'axi_m01'}   # 4 KB windows of the crossbar (address >> 12)
RS_SIGS = ['aclk', 'aresetn', 'awvalid', 'awready', 'awaddr', 'wvalid', 'wready', 'wlast', 'bvalid', 'bready',
           'arvalid', 'arready', 'araddr', 'rvalid', 'rready', 'rlast']
M_SIGS = ['awvalid', 'awready', 'wvalid', 'wready', 'wlast', 'bvalid', 'bready', 'arvalid', 'arready',
          'rvalid', 'rready', 'rlast']
# cycle categories, in the order used to name the cause of a stall cycle with several stalled channels
ORDER = ['id_rule', 'id_rule_at_limit', 'limit', 'own_dest', 'target_addr', 'target_w', 'pipeline',
         'w_before_aw', 'resp']
LABEL = {
    'id_rule': 'address waits, only transactions to the other output in flight, below the acceptance limit',
    'id_rule_at_limit': 'address waits, transactions to the other output in flight, at the acceptance limit',
    'limit': 'address waits, transactions to its own output in flight, at the acceptance limit',
    'own_dest': 'address waits, transactions to its own output in flight, below the limit',
    'target_addr': 'address waits, nothing in flight, its output does not accept the address',
    'target_w': 'write data waits, its output does not accept the data',
    'pipeline': 'address or data waits, nothing in flight, output free (crossbar latency)',
    'w_before_aw': 'write data waits for its address to be accepted',
    'resp': 'B or R response waits for the register slice',
}


def b1_classify(vcd, t_end):
    rs = pr.read_vcd(vcd, 'amba_xil_soc_tb/axi_rs', RS_SIGS)
    ms = [pr.read_vcd(vcd, 'amba_xil_soc_tb/' + p, M_SIGS) for p in ('axi_m00', 'axi_m01')]
    S = {n: pr.Sampler(c) for n, c in rs.items()}
    M = [{n: pr.Sampler(c) for n, c in m.items()} for m in ms]
    q = {'aw': [], 'ar': []}              # destinations of the accepted, unfinished transactions
    wq = []                                # destinations of accepted write addresses with data still due
    cyc = stall = 0
    cyc_cat = Counter()                    # stall cycles by cause (one cause per cycle)
    ch_cat = {'aw': Counter(), 'ar': Counter(), 'w': Counter()}   # per channel, (cause, destination)
    both_dest = Counter()                  # cycles with transactions to both outputs in flight
    idle_m00 = Counter()                   # id_rule cycles of addresses to axi_m00 while axi_m00 is idle
    episodes = {'aw': [], 'ar': []}        # per waiting address: destination, cycles, cycles by cause
    cur = {'aw': None, 'ar': None}
    started = False
    for t in pr.rising_edges(rs['aclk'], t_end):
        v = {n: S[n].at(t) for n in S}
        if not started:
            if pr.is1(v['aresetn']): started = True
            else: continue
        cyc += 1
        mv = [{n: m[n].at(t) for n in m} for m in M]
        hs = lambda c: pr.is1(v[c + 'valid']) and pr.is1(v[c + 'ready'])
        wait = lambda c: pr.is1(v[c + 'valid']) and not pr.is1(v[c + 'ready'])
        reasons = []
        for k in ('aw', 'ar'):
            if len(set(q[k])) > 1: both_dest[k] += 1
        for c in ('aw', 'ar'):
            if not wait(c):
                continue
            d = DEST.get(pr.to_int(v[c + 'addr']) >> 12, 'decerr')
            di = 0 if d == 'axi_m00' else 1
            out = q[c]
            other = any(e != d for e in out)
            if other and len(out) < ACC: r = 'id_rule'
            elif other: r = 'id_rule_at_limit'
            elif len(out) >= ACC: r = 'limit'
            elif out: r = 'own_dest'
            elif pr.is1(mv[di][c + 'valid']) and not pr.is1(mv[di][c + 'ready']): r = 'target_addr'
            else: r = 'pipeline'
            if r in ('id_rule', 'id_rule_at_limit') and d != 'decerr':
                # own output of the waiting address carries no transaction of this direction: no address
                # or response VALID and no data transfer (the crossbar already offers the data beat of
                # the waiting write to its output, which does not take it before the address)
                idle_m00[(c, d, 'all')] += 1
                busy = (pr.is1(mv[di]['awvalid']) or pr.is1(mv[di]['bvalid']) or
                        (pr.is1(mv[di]['wvalid']) and pr.is1(mv[di]['wready']))) if c == 'aw' else                        (pr.is1(mv[di]['arvalid']) or pr.is1(mv[di]['rvalid']))
                if not busy:
                    idle_m00[(c, d, 'idle')] += 1
            reasons.append(r)
            ch_cat[c][(r, d)] += 1
            if cur[c] is None: cur[c] = dict(dest=d, n=0, why=Counter())
            cur[c]['n'] += 1
            cur[c]['why'][r] += 1
        if wait('w'):
            if wq:
                d = wq[0]
                di = 0 if d == 'axi_m00' else 1
                r = 'target_w' if pr.is1(mv[di]['wvalid']) and not pr.is1(mv[di]['wready']) else 'pipeline'
            else:
                d, r = '-', 'w_before_aw'
            reasons.append(r)
            ch_cat['w'][(r, d)] += 1
        if wait('b') or wait('r'):
            reasons.append('resp')
        if reasons:
            stall += 1
            cyc_cat[min(reasons, key=ORDER.index)] += 1
        # handshakes of this cycle
        for c in ('aw', 'ar'):
            if hs(c):
                d = DEST.get(pr.to_int(v[c + 'addr']) >> 12, 'decerr')
                q[c].append(d)
                if c == 'aw': wq.append(d)
                if cur[c] is not None:
                    episodes[c].append(cur[c]); cur[c] = None
        if hs('w') and pr.is1(v['wlast']) and wq: wq.pop(0)
        if hs('b') and q['aw']: q['aw'].pop(0)
        if hs('r') and pr.is1(v['rlast']) and q['ar']: q['ar'].pop(0)
    return dict(cycles=cyc, stall=stall, cyc_cat=cyc_cat, ch_cat=ch_cat, both_dest=both_dest,
                idle_m00=idle_m00, episodes=episodes)


def run_b1(seeds, jobs):
    vopt('amba_xil_soc_tb', '', 'xil_acc')
    os.makedirs(RES, exist_ok=True)

    def one(seed):
        tag = 'b1_s%s' % seed
        vcd, log = fwd(os.path.join(LOGS, tag + '.vcd')), os.path.join(LOGS, tag + '.log')
        adds = '; '.join('vcd add -r /amba_xil_soc_tb/%s/*' % b for b in ('axi_rs', 'axi_m00', 'axi_m01'))
        sh('vsim -c %s xil_acc -sv_seed %s +UVM_TESTNAME=amba_xil_soc_perf_test +VIP_PERF_RAW '
           '-do "vcd file %s; %s; run -all; quit -f"' % (XIL, seed, vcd, adds), log)
        ok, rows, raw = parse_log(log)
        mon = pr.monitor_raw(log, '.axi_rs_env.')
        res = b1_classify(vcd, mon[0][1]['_t_end_fs'])
        os.remove(vcd)
        return seed, ok, rows, raw, res

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        runs = list(ex.map(one, seeds))
    # published per-seed values of the same runs (regression/perfstats/base_xil_seeds.csv)
    pub = {}
    for r in csv.DictReader(open(os.path.join(ROOT, 'regression', 'perfstats', 'base_xil_seeds.csv'))):
        pub[(r['seed'], r['port'])] = r
    L, rows_csv = [], []
    tot_cyc, tot_stall = Counter(), 0
    tot_ch = {'aw': Counter(), 'ar': Counter(), 'w': Counter()}
    both, idle = Counter(), Counter()
    eps = {'aw': [], 'ar': []}
    L.append('B1: stall cycles of axi_rs (input of the Xilinx crossbar, SoC 2), amba_xil_soc_perf_test')
    L.append('')
    L.append('seed  ok  cycles  stall(VCD)  stall(monitor)  stall%  published%  ' + '  '.join('%s' % k for k in ORDER))
    for seed, ok, rows, raw, res in runs:
        monst = raw['axi_rs']['stall']
        p = pub.get((seed, 'axi_rs'), {}).get('stall', '')
        sp = 100.0 * res['stall'] / res['cycles']
        L.append('%4s  %-3s %6d  %10d  %14d  %6.2f  %10s  ' % (seed, 'ok' if ok else 'ERR', res['cycles'], res['stall'],
                 monst, sp, p) + '  '.join('%d' % res['cyc_cat'][k] for k in ORDER))
        rows_csv.append(dict(seed=seed, ok=ok, cycles=res['cycles'], stall_vcd=res['stall'], stall_monitor=monst,
                             stall_pct=round(sp, 3), stall_published=p,
                             **{k: res['cyc_cat'][k] for k in ORDER}))
        tot_cyc.update(res['cyc_cat']); tot_stall += res['stall']
        for c in tot_ch: tot_ch[c].update(res['ch_cat'][c])
        both.update(res['both_dest']); idle.update(res['idle_m00'])
        for c in eps: eps[c] += res['episodes'][c]
    L.append('')
    L.append('All seeds: %d stall cycles at axi_rs; cause of each stall cycle (one cause per cycle, the first'
             ' of the list that applies to one of its stalled channels):' % tot_stall)
    for k in ORDER:
        if tot_cyc[k]:
            L.append('  %-17s %7d  %5.1f%%  %s' % (k, tot_cyc[k], 100.0 * tot_cyc[k] / tot_stall, LABEL[k]))
    L.append('')
    for c, name in (('ar', 'AR'), ('aw', 'AW'), ('w', 'W')):
        n = sum(tot_ch[c].values())
        L.append('%s stall cycles at axi_rs: %d' % (name, n))
        for (r, d), k in sorted(tot_ch[c].items(), key=lambda x: (-x[1])):
            L.append('  %-17s to %-7s %7d  %5.1f%%' % (r, d, k, 100.0 * k / n if n else 0))
    L.append('')
    L.append('Cycles with accepted transactions to both outputs in flight: reads %d, writes %d'
             % (both['ar'], both['aw']))
    for c, name in (('ar', 'read'), ('aw', 'write')):
        for d in ('axi_m00', 'axi_m01'):
            L.append('ID-rule cycles (below or at the limit) of a %s address to %s with no %s transaction on %s: %d of %d'
                     % (name, d, name, d, idle[(c, d, 'idle')], idle[(c, d, 'all')]))
    for c, name in (('ar', 'read'), ('aw', 'write')):
        for d in ('axi_m00', 'axi_m01'):
            e = [x for x in eps[c] if x['dest'] == d]
            n = sum(x['n'] for x in e)
            why = Counter()
            for x in e: why.update(x['why'])
            L.append('%s addresses to %s that waited at axi_rs: %d, %d waiting cycles (%s)' % (
                name, d, len(e), n, ', '.join('%s %.1f%%' % (k, 100.0 * why[k] / n) for k in ORDER if why[k])))
    txt = '\n'.join(L) + '\n'
    open(os.path.join(RES, 'b1_axi_rs_stalls.txt'), 'w', encoding='utf-8').write(txt)
    with open(os.path.join(RES, 'b1_axi_rs_stalls.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows_csv[0].keys()))
        w.writeheader(); w.writerows(rows_csv)
    print(txt)


# ---------------------------------------------------------------- C1
C1_FIELDS = ['stall', 'wr_lat', 'rd_lat', 'peak', 'wr_mbps', 'rd_mbps', 'longest', 'aw_wait', 'ar_wait']
XB = 'soc1_exp_tb/u_xbar/axi_crossbar_%s_inst/'


def c1_rtl(vcd, t_end):
    """Every waiting cycle of every cpu0 address at the crossbar input, by the state of the RTL:
    the address decoder of input S0 (axi_crossbar_addr: IDLE / DECODE, request to the output,
    write command to the write data path) and the output arbiter of axi_mem (M0)."""
    cpu = pr.read_vcd(vcd, 'soc1_exp_tb/cpu0', ['aclk', 'aresetn', 'arvalid', 'arready', 'awvalid', 'awready'])
    sig = {}
    for ch, path in (('ar', 'rd'), ('aw', 'wr')):
        a = pr.read_vcd(vcd, XB % path + 's_ifaces[0]/addr_inst',
                        ['state_reg', 'm_axi_avalid_reg', 'm_wc_valid_reg', 'trans_count_reg'])
        sig.update({(ch, n): c for n, c in a.items()})
        g = pr.read_vcd(vcd, XB % path + 'm_ifaces[0]/a_arb_inst', ['grant_valid_reg'])
        sig[(ch, 'grant')] = g['grant_valid_reg']
        m = pr.read_vcd(vcd, XB % path + 'm_ifaces[0]', ['trans_count_reg'])
        sig[(ch, 'm_trans')] = m['trans_count_reg']
    sig[('aw', 'w_in')] = pr.read_vcd(vcd, XB % 'wr' + 's_ifaces[0]', ['w_select_valid_reg'])['w_select_valid_reg']
    sig[('aw', 'w_out')] = pr.read_vcd(vcd, XB % 'wr' + 'm_ifaces[0]', ['w_select_valid_reg'])['w_select_valid_reg']
    S = {k: pr.Sampler(c) for k, c in sig.items()}
    C = {n: pr.Sampler(c) for n, c in cpu.items()}
    cur = {'ar': None, 'aw': None}
    done = {'ar': [], 'aw': []}
    started = False
    for t in pr.rising_edges(cpu['aclk'], t_end):
        v = {n: C[n].at(t) for n in C}
        if not started:
            if pr.is1(v['aresetn']): started = True
            else: continue
        for ch in ('ar', 'aw'):
            if not pr.is1(v[ch + 'valid']):
                continue
            if cur[ch] is None:
                cur[ch] = Counter()
            e = cur[ch]
            if pr.is1(v[ch + 'ready']):
                # request cycles without grant: the last one is the request itself, the others are blocked
                pend = e.pop('_pend', [])
                for k in (pend[:-1] if pend else []):
                    e['req_blk_' + k] += 1
                done[ch].append(e); cur[ch] = None
                continue
            st = pr.to_int(S[(ch, 'state_reg')].at(t))
            e['n'] += 1
            e['max_trans'] = max(e['max_trans'], pr.to_int(S[(ch, 'trans_count_reg')].at(t)))
            if st == 0:
                e['idle'] += 1                                    # decoder deciding, or blocked
            elif pr.is1(S[(ch, 'm_axi_avalid_reg')].at(t)):
                e['req'] += 1                                     # request to the output arbiter
                if not pr.is1(S[(ch, 'grant')].at(t)):
                    if ch == 'aw' and pr.is1(S[('aw', 'w_out')].at(t)):
                        k = 'wout'                                # output still routing a write burst
                    elif pr.to_int(S[(ch, 'm_trans')].at(t)) >= 4:
                        k = 'issue'                               # M_ISSUE transactions in flight
                    else:
                        k = 'other'
                    e.setdefault('_pend', []).append(k)
            elif ch == 'aw' and pr.is1(S[('aw', 'm_wc_valid_reg')].at(t)):
                e['wc'] += 1                                      # write data path of the input busy
                if pr.is1(S[('aw', 'w_in')].at(t)):
                    e['wc_win'] += 1
            else:
                e['other'] += 1
    return done


def c1_rtl_report(per_seed):
    L = ['C1: waiting cycles of the cpu0 addresses at the input of the crossbar (cpu1 idle), counted from',
         'the state of the crossbar RTL in every waiting cycle, seeds %s' % ','.join(sorted(per_seed, key=int)), '']
    for ch, name in (('ar', 'read'), ('aw', 'write')):
        es = [e for s in per_seed for e in per_seed[s][ch]]
        n = len(es)
        tot = sum(e['n'] for e in es)
        dist = Counter(e['n'] for e in es)
        idle_x = sum(e['idle'] - 1 for e in es)                   # one IDLE cycle decodes the address
        req_x = sum(e['req'] - 2 for e in es)                     # request + grant are two cycles
        wc = sum(e['wc'] for e in es)
        other = sum(e['other'] for e in es)
        bad = sum(1 for e in es if e['idle'] < 1 or e['req'] < 2 or e['n'] != e['idle'] + e['req'] + e['wc'] + e['other'])
        L.append('%s addresses: %d, mean wait %.3f cycles, minimum %d, exactly 3 cycles: %d (%.1f%%)'
                 % (name, n, tot / n, min(dist), dist[3], 100.0 * dist[3] / n))
        L.append('  fixed decode + arbitration + registered ready   3.000 cycles per address')
        L.append('  decoder blocked in IDLE (third ID in flight)     %.3f  (%d addresses, max transactions at the'
                 ' input %d)' % (idle_x / n, sum(1 for e in es if e['idle'] > 1), max(e['max_trans'] for e in es)))
        L.append('  request waits for the output                     %.3f  (output still routes the previous write'
                 ' burst %.3f, M_ISSUE reached %.3f, other %.3f)'
                 % (req_x / n, sum(e['req_blk_wout'] for e in es) / n, sum(e['req_blk_issue'] for e in es) / n,
                    sum(e['req_blk_other'] for e in es) / n))
        if ch == 'aw':
            L.append('  write command waits for the input data path      %.3f  (previous burst still entering:'
                     ' %.3f)' % (wc / n, sum(e['wc_win'] for e in es) / n))
        L.append('  other                                            %.3f' % (other / n))
        L.append('  addresses not following decode-request-grant-ready: %d' % bad)
        L.append('  distribution of the wait (cycles: addresses): ' + ', '.join('%d: %d' % kv for kv in sorted(dist.items())))
        L.append('')
    return '\n'.join(L) + '\n'


def run_c1(seeds, jobs, vcd_xbar=True):
    vopt('soc1_exp_tb', '-GCPU0_DIRECT=0', 'soc1_xbar')
    vopt('soc1_exp_tb', '-GCPU0_DIRECT=1', 'soc1_direct')
    os.makedirs(RES, exist_ok=True)
    # xbar_both, xbar_idle: the published runs (amba_soc_sweep_test), reproduced seed by seed;
    # xbar_cmp, direct: cpu0 alone through the crossbar and wired straight, same traffic (soc1_exp_test)
    points = [('xbar_both', 'soc1_xbar', 'amba_soc_sweep_test', ''),
              ('xbar_idle', 'soc1_xbar', 'amba_soc_sweep_test', '+SOC_CPU1_IDLE'),
              ('xbar_cmp', 'soc1_xbar', 'soc1_exp_test', '+SOC_CPU1_IDLE'),
              ('direct', 'soc1_direct', 'soc1_exp_test', '+SOC_CPU1_IDLE')]

    rtl = {}

    def one(run):
        (label, design, test, plus), seed = run
        tag = 'c1_%s_s%s' % (label, seed)
        log = os.path.join(LOGS, tag + '.log')
        do = 'run -all; quit -f'
        vcd = fwd(os.path.join(LOGS, tag + '.vcd'))
        if vcd_xbar and label == 'xbar_cmp':
            do = 'vcd file %s; vcd add -r /soc1_exp_tb/cpu0/*; vcd add -r /soc1_exp_tb/u_xbar/*; %s' % (vcd, do)
        sh('vsim -c %s -sv_seed %s +UVM_TESTNAME=%s +VIP_PERF_RAW %s -do "%s"'
           % (design, seed, test, plus, do), log)
        r = parse_log(log)
        if vcd_xbar and label == 'xbar_cmp':
            rtl[seed] = c1_rtl(vcd, pr.monitor_raw(log, '.cpu0_env.')[0][1]['_t_end_fs'])
            os.remove(vcd)
        return run, r

    runs = [(p, s) for p in points for s in seeds]
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        res = dict(((p[0], s), r) for (p, s), r in ex.map(one, runs))
    # published per-seed values: both CPUs = base point of cpu1idle, cpu0 alone = cpu1idle point
    pub = {}
    for r in csv.DictReader(open(os.path.join(ROOT, 'regression', 'perfstats', 'cpu1idle_seeds.csv'))):
        pub[(r['point'], r['seed'], r['port'])] = r
    L = ['C1: cpu0 of SoC 1 with cpu1 idle, through the crossbar and wired straight to axi_mem', '']
    # reproduction of the published runs
    chk = ['wr_mbps', 'rd_mbps', 'util', 'stall', 'longest', 'wr_lat', 'rd_lat', 'peak']
    for label, point in (('xbar_both', 'both'), ('xbar_idle', 'cpu1idle')):
        diff = 0
        for s in seeds:
            for port in ('cpu0', 'axi_mem'):
                p = pub.get((point, s, port))
                got = res[(label, s)][1].get(port)
                if p is None or got is None:
                    diff += 1; continue
                diff += sum(1 for f in chk if abs(float(p[f]) - got[f]) > 1e-6)
        L.append('%s against the published runs (cpu1idle_seeds.csv, point %s): %s'
                 % (label, point, 'identical in every seed' if diff == 0 else '%d values differ' % diff))
    bad = [(k, s) for (k, s), (ok, _, _) in res.items() if not ok]
    L.append('runs with UVM errors: %s' % (bad or 'none'))
    L.append('')
    table = []
    L.append('%-12s %-8s ' % ('point', 'port') + ' '.join('%17s' % f for f in C1_FIELDS))
    for label, _, _, _ in points:
        for port in ('cpu0', 'axi_mem'):
            cells = []
            for f in C1_FIELDS:
                v = [res[(label, s)][1][port][f] for s in seeds if f in res[(label, s)][1].get(port, {})]
                m, sd, _ = mean_ci(v) if v else (float('nan'), 0, 0)
                cells.append('%9.2f +- %5.2f' % (m, sd))
                table.append(dict(point=label, port=port, field=f, mean=round(m, 3), sd=round(sd, 3)))
            L.append('%-12s %-8s ' % (label, port) + ' '.join(cells))
    L.append('')
    L.append('Paired differences, direct - xbar_cmp, cpu0 (mean, 95% CI over seeds):')
    for f in C1_FIELDS:
        d = [res[('direct', s)][1]['cpu0'][f] - res[('xbar_cmp', s)][1]['cpu0'][f] for s in seeds]
        m, sd, h = mean_ci(d)
        L.append('  %-8s %+8.2f  (CI %+.2f to %+.2f)' % (f, m, m - h, m + h))
    txt = '\n'.join(L) + '\n'
    open(os.path.join(RES, 'c1_direct.txt'), 'w', encoding='utf-8').write(txt)
    with open(os.path.join(RES, 'c1_direct.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['point', 'port', 'field', 'mean', 'sd'])
        w.writeheader(); w.writerows(table)
    with open(os.path.join(RES, 'c1_direct_seeds.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['point', 'seed', 'port'] + C1_FIELDS, restval='')
        w.writeheader()
        for (label, s), (ok, rows, _) in sorted(res.items()):
            for port in ('cpu0', 'axi_mem'):
                if port in rows:
                    w.writerow(dict(point=label, seed=s, port=port, **{k: rows[port].get(k, '') for k in C1_FIELDS}))
    print(txt)
    if rtl:
        txt = c1_rtl_report(rtl)
        open(os.path.join(RES, 'c1_rtl_count.txt'), 'w', encoding='utf-8').write(txt)
        print(txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('step', choices=['compile', 'b1', 'c1'])
    ap.add_argument('--seeds', default='1,2,3,4,5,6,7,8,9,10')
    ap.add_argument('--jobs', type=int, default=3)
    a = ap.parse_args()
    seeds = a.seeds.split(',')
    if a.step == 'compile': compile_all()
    elif a.step == 'b1': run_b1(seeds, a.jobs)
    else: run_c1(seeds, a.jobs)


if __name__ == '__main__':
    main()
