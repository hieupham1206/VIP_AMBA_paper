# Follow-up experiments of Cases 2 and 3

Two experiments behind Sections VI-E and VI-F of the paper. The commands below run them on
QuestaSim, and `results/` holds that output. The figures of the paper come from Xcelium:
`xcelium/run_paper_exp.py b1|c1`, output in `regression/xcelium/paper_exp/`. The environment is used
unchanged: `run_exp.py` compiles the existing sources into `sim/` (own `work` and Xilinx
libraries) and writes logs and waveforms there; only `tb/soc1_exp_tb.sv` is new.

| Step | What it runs | Result |
|---|---|---|
| `compile` | Xilinx IP libraries, the VIPs, the SoC testbenches and `tb/soc1_exp_tb.sv` | `sim/` |
| `b1` | SoC 2, `amba_xil_soc_perf_test`, seeds 1-10, VCD of `axi_rs`, `axi_m00`, `axi_m01` | `results/b1_axi_rs_stalls.*` |
| `c1` | SoC 1 with `cpu1` idle: `cpu0` through the crossbar and wired straight to `axi_mem`, seeds 1-10 | `results/c1_direct.*`, `results/c1_rtl_count.txt` |

```
python experiments/run_exp.py compile
python experiments/run_exp.py b1
python experiments/run_exp.py c1
```

Each step takes a few minutes with three parallel runs.

## B1: stall cycles at the crossbar input of SoC 2

Every stall cycle of `axi_rs` is classified by what the waiting address or data beat waits
for: transactions to the other output in flight (ID rule of the crossbar, below or at the
acceptance limit of 2), transactions to its own output, its own output not taking the data,
crossbar latency, or write data waiting for its address. The count of stall cycles equals the
`stall` counter of the `axi_rs` monitor in every seed, and the stall ratio equals the value of
the seed runs (`regression/perfstats/base_xil_seeds.csv`).

## C1: address waits at the crossbar input of SoC 1

`tb/soc1_exp_tb.sv` is `amba/tb/amba_soc_tb.sv` with one parameter. With `CPU0_DIRECT=0` the
connections are those of the original testbench, and the runs reproduce
`regression/perfstats/cpu1idle_seeds.csv` seed by seed; with `CPU0_DIRECT=1`, `cpu0` is wired
straight to `axi_mem`. Both connections are compared with `soc1_exp_test`, which leaves out the
four accesses that `cpu0` makes outside the address map after its 200 operations (they need the
decoder of the crossbar). For the crossbar runs, every waiting cycle of every `cpu0` address is
attributed to the state of the crossbar RTL (address decoder of input S0, arbiter and write data
routing of output M0).
