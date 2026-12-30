#!/usr/bin/env python3
"""Cac thi nghiem hieu nang nhieu seed tren hai SoC (scripts/perf_stats.py) chay bang Xcelium.

  python3 xcelium/run_perf_stats.py [--exp base_open,threads,...] [--seeds 1,...,10] [--jobs 8]
Ket qua: regression/xcelium/perfstats/
"""
from questa_cmd import *
import perf_stats as ps

ps.OUT = os.path.join(OUT, 'perfstats')
ps.sh = QuestaCmd(Bench('amba', 'perfstats'))
ps.main()
