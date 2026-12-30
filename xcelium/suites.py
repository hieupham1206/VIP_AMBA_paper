"""Bang cac bo test cua project cho Xcelium: file nguon, thu muc include, define,
top, danh sach test va seed. Moi duong dan tinh tu goc repo. Noi dung giong
scripts/run_full_regression.ps1 va cac file run_*.bat (ban chay QuestaSim);
them hoac bo test ben do thi sua ca o day.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_SEED = '12345'   # cac bo test cua VIP
RTL_SEED = '0'        # cac bo test RTL: ban Questa khong truyen -sv_seed, mac dinh la 0
SEEDS = ['12345', '1', '2', '3']

_SUB = ['sv', 'sv/master', 'sv/slave', 'sv/monitor', 'sv/env', 'sv/seq_lib', 'sv/checks', 'sv/coverage',
        'sv/scoreboard', 'sv/perf', 'tests', 'tb', 'rtl']
_VIP = {'apb': ['apb/sv/apb_pkg.sv'],                       # apb_pkg.sv tu include apb_if.sv
        'ahb': ['ahb/sv/ahb_if.sv', 'ahb/sv/ahb_pkg.sv'],
        'axi': ['axi/sv/axi_if.sv', 'axi/sv/axi_pkg.sv']}


def _inc(vips):
    return ['%s/%s' % (v, s) for v in vips for s in _SUB if os.path.isdir(os.path.join(ROOT, v, s))]


SUITES = {}


def _s(group, name, top, vips, tb, tests, rand='', rtl='', inc='', define='', sv=False, xil=False, plus=''):
    """rtl: file DUT (duoc do code coverage); sv: file .v cung doc theo SystemVerilog;
    xil: can cac thu vien IP Xilinx; tests/rand: 'test[#tag][@top[@plusargs]]', rand chay voi moi seed."""
    vips = vips.split()
    tbf = tb.split()
    amba = [f for f in tbf if f.startswith('amba/')]
    SUITES[name] = dict(
        group=group, name=name, top=top, rtl=rtl.split(), xil=xil, sv=sv, plus=plus.split(),
        files=[f for v in vips for f in _VIP[v]] + rtl.split() + tbf,
        inc=inc.split() + sorted({os.path.dirname(f) for f in tbf}) + _inc(vips + (['amba'] if amba else [])),
        define=define.split(), tests=tests.split(), rand=rand.split())


# ---------------------------------------------------------------- cac VIP chay rieng
_s('vip', 'apb', 'tb_top', 'apb',
   tb='apb/tb/apb_slave_buggy.sv apb/tb/apb_slave_mem.sv apb/tb/tb_top.sv apb/tb/apb_checker_selftest.sv',
   tests='apb_sanity_test apb_burst_test apb_random_test apb_back2back_test apb_addr_sweep_test '
         'apb_regression_test apb_active_slave_test apb_buggy_slave_test apb_vip_sanity_test '
         'apb_vip_master_error_test apb_vip_slave_error_test apb_vip_cb_err_inj_test apb_vip_ral_test '
         'apb_vip_slave_cb_err_inj_test apb_vip_perf_check_test apb_checker_selftest@tb_apb_chk_selftest',
   rand='apb_random_test apb_vip_reset_test@tb_top@+VIP_RESET_AT=3003')
_s('vip', 'ahb', 'tb_top', 'ahb',
   tb='ahb/rtl/ahb_slave_buggy.sv ahb/rtl/ahb_slave_mem.sv ahb/tb/tb_top.sv ahb/tb/ahb_checker_selftest.sv '
      'ahb/tb/tb_ahb_multi.sv',
   tests='ahb_sanity_test ahb_single_rw_test ahb_buggy_slave_test ahb_wrap_1kb_test ahb_active_slave_test '
         'ahb_err_inj_test ahb_active_slave_wait_test ahb_rtl_error_test ahb_cb_err_inj_test ahb_ral_test '
         'ahb_slave_seq_test ahb_multi_ral_test@tb_ahb_multi ahb_locked_test ahb_slave_cb_err_inj_test '
         'ahb_regression_test ahb_addr_sweep_test ahb_perf_check_test '
         'ahb_checker_selftest@tb_ahb_chk_selftest',
   rand='ahb_random_burst_test ahb_random_burst_test#vip@tb_top@+VIP_SLAVE_ACTIVE '
        'ahb_multi_slave_test@tb_ahb_multi ahb_reset_test@tb_top@+VIP_RESET_AT=2003')
_s('vip', 'ahb_w128', 'tb_ahb_multi', 'ahb', tb='ahb/tb/tb_ahb_multi.sv', define='AHB_IF_DATA_WIDTH=128',
   tests='ahb_multi_ral_test#w128',
   rand='ahb_multi_slave_test#w128')
_s('vip', 'axi', 'tb_top', 'axi',
   tb='axi/tb/axi_ram_buggy.sv axi/tb/axi_ram.sv axi/tb/tb_top.sv axi/tb/tb_vip.sv axi/tb/axi_checker_selftest.sv',
   tests='axi_sanity_test axi_ooo_test axi_rtl_test axi_mixed_burst_test axi_err_inj_test axi_exclusive_test '
         'axi_lite_test axi_unaligned_narrow_test axi_buggy_ram_test@tb_top@+AXI_DUT=BUGGY '
         'axi_vip_ooo_test@tb_vip axi_vip_exclusive_test@tb_vip axi_vip_err_resp_test@tb_vip '
         'axi_sanity_test#vip@tb_vip@+VIP_SLAVE_ACTIVE axi_mixed_burst_test#vip@tb_vip@+VIP_SLAVE_ACTIVE '
         'axi_unaligned_narrow_test#vip@tb_vip@+VIP_SLAVE_ACTIVE axi_vip_ral_test@tb_vip '
         'axi_vip_ral_corrupt_test@tb_vip axi_vip_slave_seq_test@tb_vip axi_vip_slave_cb_err_inj_test@tb_vip '
         'axi_vip_perf_check_test@tb_vip axi_vip_lite_test@tb_vip axi_regression_test '
         'axi_regression_test#vip@tb_vip@+VIP_SLAVE_ACTIVE axi_checker_selftest@tb_axi_chk_selftest',
   rand='axi_random_test axi_random_top_test axi_random_test#vip@tb_vip@+VIP_SLAVE_ACTIVE '
        'axi_random_top_test#vip@tb_vip@+VIP_SLAVE_ACTIVE axi_vip_outstanding_test@tb_vip '
        'axi_vip_reset_test@tb_vip@+VIP_RESET_AT=2003')
_s('vip', 'axi_w128', 'tb_vip', 'axi', tb='axi/tb/tb_vip.sv',
   define='AXI_IF_DATA_WIDTH=128 AXI_MAX_DATA_WIDTH=128', tests='axi_vip_ral_test#w128 axi_vip_ral_corrupt_test#w128',
   rand='axi_random_test#w128@tb_vip@+VIP_SLAVE_ACTIVE axi_random_top_test#w128@tb_vip@+VIP_SLAVE_ACTIVE')

# ---------------------------------------------------------------- he AMBA: chuoi bridge va hai SoC
AMBA_RTL = (
    'rtl_demo/axi_to_ahb_kasugano/fifo_wrapper.v rtl_demo/axi_to_ahb_kasugano/addr_fifo.v '
    'rtl_demo/axi_to_ahb_kasugano/data_fifo.v rtl_demo/axi_to_ahb_kasugano/id_send_fifo.v '
    'rtl_demo/axi_to_ahb_kasugano/size_fifo.v rtl_demo/axi_to_ahb_kasugano/write_fifo.v '
    'rtl_demo/axi_to_ahb_kasugano/rdata_fifo.v rtl_demo/axi_to_ahb_kasugano/resp_fifo.v '
    'rtl_demo/axi_to_ahb_kasugano/id_resp_fifo.v rtl_demo/axi_to_ahb_kasugano/axi2fifo.v '
    'rtl_demo/axi_to_ahb_kasugano/fifo2axi.v rtl_demo/axi_to_ahb_kasugano/axi_controller.v '
    'rtl_demo/axi_to_ahb_kasugano/ahb_controller.v rtl_demo/axi_to_ahb_kasugano/axi2ahb_bridge_top.v '
    'rtl_demo/axi_crossbar_forencich/arbiter.v rtl_demo/axi_crossbar_forencich/priority_encoder.v '
    'rtl_demo/axi_crossbar_forencich/axi_register_rd.v '
    'rtl_demo/axi_crossbar_forencich/axi_register_wr.v '
    'rtl_demo/axi_crossbar_forencich/axi_crossbar_addr.v '
    'rtl_demo/axi_crossbar_forencich/axi_crossbar_rd.v '
    'rtl_demo/axi_crossbar_forencich/axi_crossbar_wr.v rtl_demo/axi_crossbar_forencich/axi_crossbar.v '
    'lattice_ip/ahb_inter/rtl/ahb_inter.v rtl_demo/ahb_to_apb_roalogic/ahb3lite_pkg.sv '
    'rtl_demo/apb_mux_roalogic/apb_mux.sv rtl_demo/ahb_to_apb_roalogic/ahb3lite_apb_bridge.sv')
_s('vip', 'amba', 'amba_tb_top', 'axi ahb apb', xil=True,
   tb='amba/amba_pkg.sv amba/rtl/apb_mem_slave.sv ' + AMBA_RTL + ' amba/tb/axi2ahb_kasugano_wrap.sv '
      'amba/tb/amba_tb_top.sv amba/tb/amba_soc_tb.sv amba/tb/amba_xil_soc_tb.sv',
   tests='amba_system_test amba_fault_test#pstrb@amba_tb_top@+AMBA_FAULT=PSTRB '
         'amba_fault_test#pwdata@amba_tb_top@+AMBA_FAULT=PWDATA amba_bridge_burst_test amba_bridge_resp_test '
         'amba_bridge_wstrb_test amba_soc_perf_test@amba_soc_tb amba_soc_bridge_test@amba_soc_tb '
         'amba_soc_fault_test#awaddr@amba_soc_tb@+SOC_FAULT=AWADDR '
         'amba_soc_fault_test#hrdata@amba_soc_tb@+SOC_FAULT=HRDATA '
         'amba_soc_fault_test#psel@amba_soc_tb@+SOC_FAULT=PSEL amba_xil_soc_perf_test@amba_xil_soc_tb',
   rand='amba_soc_test@amba_soc_tb amba_soc_wait_test@amba_soc_tb amba_xil_soc_test@amba_xil_soc_tb '
        'amba_xil_soc_wait_test@amba_xil_soc_tb')

# ---------------------------------------------------------------- RTL ben thu ba, IP Lattice va Vivado
_s('rtl_demo', 'E_ahb_slave_yadav', 'tb_ahb_slave_yadav', 'ahb',
   tb='rtl_demo/sim/E_ahb_slave_yadav/tb_ahb_slave_yadav.sv',
   rtl='rtl_demo/E_ahb_slave_yadav/AHB_Lite_Slave.v',
   inc='rtl_demo/sim/E_ahb_slave_yadav/tests',
   sv=True,
   tests='ahb_slave_yadav_phase_bug_test ahb_slave_yadav_pipeline_crosstalk_test ahb_slave_yadav_regmap_test')
_s('rtl_demo', 'E_apb_slave_dutt', 'tb_apb_slave_dutt', 'apb',
   tb='rtl_demo/sim/E_apb_slave_dutt/tb_apb_slave_dutt.sv',
   rtl='rtl_demo/E_apb_slave_dutt/apb_slave.v',
   inc='rtl_demo/sim/E_apb_slave_dutt/tests rtl_demo/E_apb_slave_dutt',
   sv=True,
   tests='apb_slave_dutt_valid_test apb_slave_dutt_invalid_addr_test apb_slave_dutt_boundary_test '
         'apb_slave_dutt_protocol_error_test')
_s('rtl_demo', 'E_apb_uart_patra', 'tb_apb_uart_patra', 'apb',
   tb='rtl_demo/sim/E_apb_uart_patra/tb_apb_uart_patra.sv',
   rtl='rtl_demo/E_apb_uart_patra/APB_Slave.v',
   inc='rtl_demo/sim/E_apb_uart_patra/tests rtl_demo/E_apb_uart_patra',
   sv=True,
   tests='apb_uart_patra_reg_access_test apb_uart_patra_slverr_oob_test apb_uart_patra_timing_bug_test')
_s('rtl_demo', 'E_axi_ram_buggy', 'tb_axi_ram_buggy', 'axi',
   tb='rtl_demo/sim/E_axi_ram_buggy/tb_axi_ram_buggy.sv',
   rtl='rtl_demo/E_axi_ram_buggy/axi_ram_buggy.sv',
   inc='rtl_demo/sim/E_axi_ram_buggy/tests',
   sv=True,
   tests='axi_ram_buggy_corruption_test axi_ram_buggy_wstrb_test axi_ram_buggy_slverr_test '
         'axi_ram_buggy_burst_test axi_ram_buggy_bvalid_drop_test')
_s('rtl_demo', 'ahb_gpio_efabless', 'tb_ahb_gpio_efabless', 'ahb',
   tb='rtl_demo/sim/ahb_gpio_efabless/tb_ahb_gpio_efabless.sv',
   rtl='rtl_demo/ahb_gpio_efabless/ef_util_gating_cell.v rtl_demo/ahb_gpio_efabless/EF_GPIO8.v '
       'rtl_demo/ahb_gpio_efabless/EF_GPIO8_AHBL.v',
   inc='rtl_demo/sim/ahb_gpio_efabless/tests',
   sv=True,
   tests='ahb_gpio_efabless_basic_test ahb_gpio_efabless_dir_test ahb_gpio_efabless_irq_test')
_s('rtl_demo', 'ahb_memory_roalogic', 'tb_ahb_memory', 'ahb',
   tb='rtl_demo/sim/ahb_memory_roalogic/tb_ahb_memory.sv',
   rtl='rtl_demo/ahb_memory_roalogic/ahb3lite_pkg.sv rtl_demo/ahb_sram_roalogic/rl_ram_1r1w.sv '
       'rtl_demo/ahb_memory_roalogic/ahb3lite_sram1rw.sv',
   inc='rtl_demo/sim/ahb_memory_roalogic/tests',
   sv=True,
   tests='ahb_memory_basic_test ahb_memory_sizes_test ahb_memory_burst_test ahb_memory_rand_xfer_test '
         'ahb_memory_incr_offset_test ahb_memory_wrap_size_test ahb_memory_busy_test ahb_memory_vip_rand_test '
         'ahb_memory_vip_stress_test')
_s('rtl_demo', 'ahb_sram_roalogic', 'tb_ahb_sram', 'ahb',
   tb='rtl_demo/sim/ahb_sram_roalogic/tb_ahb_sram.sv',
   rtl='rtl_demo/ahb_sram_roalogic/ahb3lite_pkg.sv rtl_demo/ahb_sram_roalogic/rl_ram_1r1w.sv '
       'rtl_demo/ahb_sram_roalogic/ahb3lite_sram1rw.sv',
   inc='rtl_demo/ahb_sram_roalogic rtl_demo/sim/ahb_sram_roalogic/tests',
   sv=True,
   tests='ahb_sram_basic_test ahb_sram_burst_wrap_test ahb_sram_pipelined_stress_test ahb_sram_multi_size_test '
         'ahb_sram_random_test ahb_sram_rand_xfer_test ahb_sram_incr_offset_test ahb_sram_wrap_size_test '
         'ahb_sram_busy_test ahb_sram_vip_rand_test ahb_sram_vip_stress_test')
_s('rtl_demo', 'ahb_timer_roalogic', 'tb_ahb_timer', 'ahb',
   tb='rtl_demo/sim/ahb_timer_roalogic/tb_ahb_timer.sv',
   rtl='rtl_demo/ahb_timer_roalogic/ahb3lite_pkg.sv rtl_demo/ahb_timer_roalogic/ahb3lite_timer.sv',
   inc='rtl_demo/sim/ahb_timer_roalogic/tests',
   sv=True,
   tests='ahb_timer_basic_test ahb_timer_compare_test ahb_timer_irq_test')
_s('rtl_demo', 'ahb_to_apb_roalogic', 'tb_ahb_to_apb_roalogic', 'ahb',
   tb='rtl_demo/sim/ahb_to_apb_roalogic/tb_ahb_to_apb_roalogic.sv',
   rtl='rtl_demo/ahb_to_apb_roalogic/ahb3lite_pkg.sv rtl_demo/ahb_to_apb_roalogic/ahb3lite_apb_bridge.sv '
       'rtl_demo/apb_gpio_roalogic/apb_gpio.sv',
   inc='rtl_demo/sim/ahb_to_apb_roalogic/tests',
   sv=True,
   tests='ahb_to_apb_roalogic_basic_test ahb_to_apb_roalogic_burst_test ahb_to_apb_roalogic_stress_test '
         'ahb_to_apb_roalogic_burst_busy_test ahb_to_apb_roalogic_subword_lane_test')
_s('rtl_demo', 'ahb_to_apb_shalan', 'tb_ahb_to_apb', 'ahb apb',
   tb='rtl_demo/sim/ahb_to_apb_shalan/tb_ahb_to_apb.sv',
   rtl='rtl_demo/ahb_to_apb_shalan/AHB_APB_BRIDGE.v rtl_demo/apb_gpio_roalogic/apb_gpio.sv',
   inc='rtl_demo/ahb_to_apb_shalan rtl_demo/ahb_to_apb_shalan/include rtl_demo/sim/ahb_to_apb_shalan',
   sv=True,
   tests='ahb_to_apb_basic_test ahb_to_apb_pipelined_test ahb_to_apb_random_test ahb_to_apb_ready_idle_test')
_s('rtl_demo', 'apb_gpio_roalogic', 'tb_apb_gpio', 'apb',
   tb='rtl_demo/sim/apb_gpio_roalogic/tb_apb_gpio.sv',
   rtl='rtl_demo/apb_gpio_roalogic/apb_gpio.sv',
   inc='rtl_demo/sim/apb_gpio_roalogic/tests rtl_demo/apb_gpio_roalogic',
   sv=True,
   tests='apb_gpio_basic_test apb_gpio_sparse_test apb_gpio_random_test apb_gpio_registers_test '
         'apb_gpio_ral_test')
_s('rtl_demo', 'apb_mux_roalogic', 'tb_apb_mux', 'apb',
   tb='rtl_demo/sim/apb_mux_roalogic/tb_apb_mux.sv',
   rtl='rtl_demo/ahb_sram_roalogic/ahb3lite_pkg.sv rtl_demo/apb_mux_roalogic/apb_mux.sv '
       'rtl_demo/apb_gpio_roalogic/apb_gpio.sv',
   inc='rtl_demo/sim/apb_mux_roalogic/tests',
   sv=True,
   tests='apb_mux_basic_test apb_mux_multi_slave_test')
_s('rtl_demo', 'apb_pwm_coppola', 'tb_apb_pwm', 'apb',
   tb='rtl_demo/sim/apb_pwm_coppola/tb_apb_pwm.sv',
   rtl='rtl_demo/apb_pwm_coppola/PWM.sv rtl_demo/apb_pwm_coppola/APB_PWM.sv',
   inc='rtl_demo/sim/apb_pwm_coppola/tests',
   sv=True,
   tests='apb_pwm_basic_test apb_pwm_duty_test apb_pwm_enable_test')
_s('rtl_demo', 'apb_spi_qubit', 'tb_apb_spi', 'apb',
   tb='rtl_demo/sim/apb_spi_qubit/tb_apb_spi.sv',
   rtl='rtl_demo/apb_spi_qubit/APBSlaveI.v rtl_demo/apb_spi_qubit/BaudRateGen.v '
       'rtl_demo/apb_spi_qubit/ShiftReg.v rtl_demo/apb_spi_qubit/Slave_select.v '
       'rtl_demo/apb_spi_qubit/spi_core.v',
   inc='rtl_demo/sim/apb_spi_qubit/tests',
   sv=True,
   tests='apb_spi_basic_test apb_spi_txrx_test apb_spi_modes_test')
_s('rtl_demo', 'apb_timer_efabless', 'tb_apb_timer_efabless', 'apb',
   tb='rtl_demo/sim/apb_timer_efabless/tb_apb_timer_efabless.sv',
   rtl='rtl_demo/apb_timer_efabless/EF_TCC32.v rtl_demo/apb_timer_efabless/EF_TCC32_apb.v',
   inc='rtl_demo/sim/apb_timer_efabless/tests',
   sv=True,
   tests='apb_timer_efabless_basic_test apb_timer_efabless_compare_test apb_timer_efabless_irq_test')
_s('rtl_demo', 'apb_uart_roalogic', 'tb_apb_uart_roalogic', 'apb',
   tb='rtl_demo/sim/apb_uart_roalogic/tb_apb_uart_roalogic.sv',
   rtl='rtl_demo/apb_uart_roalogic/uart16550_pkg.sv rtl_demo/apb_uart_roalogic/uart16550_fifo.sv '
       'rtl_demo/apb_uart_roalogic/uart16550_regs.sv rtl_demo/apb_uart_roalogic/uart16550_rx.sv '
       'rtl_demo/apb_uart_roalogic/uart16550_tx.sv rtl_demo/apb_uart_roalogic/apb_uart16550.sv',
   inc='rtl_demo/sim/apb_uart_roalogic/tests',
   sv=True,
   tests='apb_uart_roalogic_basic_test apb_uart_roalogic_baud_test apb_uart_roalogic_loopback_test '
         'apb_uart_roalogic_modem_test')
_s('rtl_demo', 'axi_crossbar_forencich', 'tb_axi_crossbar', 'axi',
   tb='rtl_demo/sim/axi_crossbar_forencich/tb_axi_crossbar.sv',
   rtl='rtl_demo/axi_ram_forencich/axi_ram.v rtl_demo/axi_crossbar_forencich/priority_encoder.v '
       'rtl_demo/axi_crossbar_forencich/arbiter.v rtl_demo/axi_crossbar_forencich/axi_register_wr.v '
       'rtl_demo/axi_crossbar_forencich/axi_register_rd.v rtl_demo/axi_crossbar_forencich/axi_register.v '
       'rtl_demo/axi_crossbar_forencich/axi_crossbar_addr.v '
       'rtl_demo/axi_crossbar_forencich/axi_crossbar_rd.v rtl_demo/axi_crossbar_forencich/axi_crossbar_wr.v '
       'rtl_demo/axi_crossbar_forencich/axi_crossbar.v',
   inc='rtl_demo/sim/axi_crossbar_forencich/tests',
   sv=True,
   tests='axi_crossbar_basic_test axi_crossbar_cross_traffic_test axi_crossbar_concurrent_test '
         'axi_crossbar_decerr_test axi_crossbar_decerr_burst_write_test axi_crossbar_decerr_lockup_test '
         'axi_crossbar_burst_stress_test axi_crossbar_vip_rand_test axi_crossbar_vip_stress_test '
         'axi_crossbar_interleave_test')
_s('rtl_demo', 'axi_fifo_forencich', 'tb_axi_fifo', 'axi',
   tb='rtl_demo/sim/axi_fifo_forencich/tb_axi_fifo.sv',
   rtl='rtl_demo/axi_fifo_forencich/axi_fifo_rd.v rtl_demo/axi_fifo_forencich/axi_fifo_wr.v '
       'rtl_demo/axi_fifo_forencich/axi_fifo.v rtl_demo/axi_ram_forencich/axi_ram.v',
   inc='rtl_demo/sim/axi_fifo_forencich/tests',
   sv=True,
   tests='axi_fifo_basic_test axi_fifo_burst_test axi_fifo_stress_test axi_fifo_burst_stress_test '
         'axi_fifo_full_test axi_fifo_vip_rand_test')
_s('rtl_demo', 'axi_ram_forencich', 'tb_axi_ram', 'axi',
   tb='rtl_demo/sim/axi_ram_forencich/tb_axi_ram.sv',
   rtl='rtl_demo/axi_ram_forencich/axi_ram.v',
   inc='rtl_demo/sim/axi_ram_forencich/tests',
   sv=True,
   tests='axi_ram_basic_test axi_ram_burst_test axi_ram_wstrb_test axi_ram_pipelined_stress_test '
         'axi_ram_random_test axi_ram_stress_test axi_ram_wrap_test axi_ram_vip_rand_test')
_s('rtl_demo', 'axi_register_forencich', 'tb_axi_register', 'axi',
   tb='rtl_demo/sim/axi_register_forencich/tb_axi_register.sv',
   rtl='rtl_demo/axi_register_forencich/axi_register_wr.v rtl_demo/axi_register_forencich/axi_register_rd.v '
       'rtl_demo/axi_register_forencich/axi_register.v rtl_demo/axi_ram_forencich/axi_ram.v',
   inc='rtl_demo/sim/axi_register_forencich/tests',
   sv=True,
   tests='axi_register_basic_test axi_register_burst_test axi_register_stress_test '
         'axi_register_burst_stress_test axi_register_vip_rand_test')
_s('rtl_demo', 'axi_to_ahb_kasugano', 'tb_axi_to_ahb', 'axi ahb', plus='+UVM_VERBOSITY=UVM_HIGH',
   tb='rtl_demo/sim/axi_to_ahb_kasugano/tb_axi_to_ahb.sv',
   rtl='rtl_demo/axi_to_ahb_kasugano/fifo_wrapper.v rtl_demo/axi_to_ahb_kasugano/addr_fifo.v '
       'rtl_demo/axi_to_ahb_kasugano/data_fifo.v rtl_demo/axi_to_ahb_kasugano/id_send_fifo.v '
       'rtl_demo/axi_to_ahb_kasugano/size_fifo.v rtl_demo/axi_to_ahb_kasugano/write_fifo.v '
       'rtl_demo/axi_to_ahb_kasugano/rdata_fifo.v rtl_demo/axi_to_ahb_kasugano/resp_fifo.v '
       'rtl_demo/axi_to_ahb_kasugano/id_resp_fifo.v rtl_demo/axi_to_ahb_kasugano/axi2fifo.v '
       'rtl_demo/axi_to_ahb_kasugano/fifo2axi.v rtl_demo/axi_to_ahb_kasugano/axi_controller.v '
       'rtl_demo/axi_to_ahb_kasugano/ahb_controller.v rtl_demo/axi_to_ahb_kasugano/axi2ahb_bridge_top.v',
   inc='rtl_demo/axi_to_ahb_kasugano rtl_demo/sim/axi_to_ahb_kasugano/tests',
   define='AXI_IF_DATA_WIDTH=64 AXI_MAX_DATA_WIDTH=64 AHB_IF_DATA_WIDTH=64',
   sv=True,
   tests='axi_to_ahb_basic_test axi_to_ahb_stress_test axi_to_ahb_random_test axi_to_ahb_burst_test '
         'axi_to_ahb_seq_burst_test axi_to_ahb_outstanding_test axi_to_ahb_wait_state_test '
         'axi_to_ahb_w_before_aw_test axi_to_ahb_wr_rd_overlap_test axi_to_ahb_unaligned_test '
         'axi_to_ahb_fixed_burst_test axi_to_ahb_concurrent_wr_burst_test axi_to_ahb_burst_wait_test '
         'axi_to_ahb_wvalid_gap_test')
_s('rtl_demo', 'axi_to_apb_zipcpu', 'tb_axi_to_apb', 'axi ahb apb',
   tb='amba/amba_pkg.sv rtl_demo/sim/axi_to_apb_zipcpu/tb_axi_to_apb.sv',
   rtl='rtl_demo/axi_to_apb_zipcpu/skidbuffer.v rtl_demo/axi_to_apb_zipcpu/axil2apb.v '
       'rtl_demo/apb_gpio_roalogic/apb_gpio.sv',
   inc='amba/sv rtl_demo/sim/axi_to_apb_zipcpu/tests',
   sv=True,
   tests='axi_to_apb_basic_test axi_to_apb_stress_test axi_to_apb_random_test axi_to_apb_pipelined_test '
         'axi_to_apb_first_rw_test axi_to_apb_sys_test axi_to_apb_pstrb_read_test')
_s('rtl_demo', 'axi_to_axil_forencich', 'tb_axi_to_axil', 'axi',
   tb='rtl_demo/sim/axi_to_axil_forencich/tb_axi_to_axil.sv',
   rtl='rtl_demo/axi_to_axil_forencich/axi_axil_adapter_rd.v '
       'rtl_demo/axi_to_axil_forencich/axi_axil_adapter_wr.v '
       'rtl_demo/axi_to_axil_forencich/axi_axil_adapter.v rtl_demo/axil_ram_forencich/axil_ram.v',
   inc='rtl_demo/sim/axi_to_axil_forencich/tests',
   sv=True,
   tests='axi_to_axil_basic_test axi_to_axil_burst_test axi_to_axil_stress_test axi_to_axil_burst_stress_test '
         'axi_to_axil_vip_rand_test')
_s('rtl_demo', 'axil_ram_forencich', 'tb_axil_ram', 'axi',
   tb='rtl_demo/sim/axil_ram_forencich/tb_axil_ram.sv',
   rtl='rtl_demo/axil_ram_forencich/axil_ram.v',
   inc='rtl_demo/sim/axil_ram_forencich/tests',
   sv=True,
   tests='axil_ram_basic_test axil_ram_random_test axil_ram_strobe_test axil_ram_same_cycle_test '
         'axil_ram_vip_rand_test axil_ram_vip_stress_test')
_s('lattice_ip', 'ahb_2_apb', 'tb_top', 'ahb apb',
   tb='lattice_ip/ahb_2_apb/sim/tb_top.sv',
   rtl='lattice_ip/ahb_2_apb/rtl/ahb_2_apb.sv',
   inc='lattice_ip/ahb_2_apb/sim',
   sv=True,
   tests='lattice_ahb2apb_basic_test lattice_ahb2apb_pipelined_test lattice_ahb2apb_random_test '
         'lattice_ahb2apb_stress_test lattice_ahb2apb_error_resp_test lattice_ahb2apb_addr_sweep_test '
         'lattice_ahb2apb_subword_test')
_s('lattice_ip', 'ahb_feedthrough', 'tb_top', 'ahb',
   tb='lattice_ip/ahb_feedthrough/sim/tb_top.sv',
   rtl='lattice_ip/ahb_feedthrough/rtl/ahb_feedthrough.v',
   inc='lattice_ip/ahb_feedthrough/sim',
   tests='lattice_ahb_feed_basic_test lattice_ahb_feed_sequential_test lattice_ahb_feed_random_test '
         'ahb_addr_sweep_test ahb_rand_test')
_s('lattice_ip', 'ahb_inter', 'tb_top', 'ahb',
   tb='lattice_ip/ahb_inter/sim/tb_top.sv',
   rtl='lattice_ip/ahb_inter/rtl/ahb_inter.v',
   inc='lattice_ip/ahb_inter/sim',
   tests='lattice_ahb_inter_m00_test lattice_ahb_inter_m01_test lattice_ahb_inter_crossbank_test '
         'lattice_ahb_inter_stress_test lattice_ahb_inter_error_resp_test lattice_ahb_inter_rand_test '
         'lattice_ahb_inter_unmapped_test')
_s('lattice_ip', 'apb_feed', 'tb_top', 'apb',
   tb='lattice_ip/apb_feed/sim/tb_top.sv',
   rtl='lattice_ip/apb_feed/rtl/apb_feed.v',
   tests='lattice_apb_feed_basic_test lattice_apb_feed_burst_test lattice_apb_feed_random_test '
         'apb_addr_sweep_test apb_back2back_test')
_s('lattice_ip', 'apb_inter', 'tb_top', 'apb',
   tb='lattice_ip/apb_inter/sim/tb_top.sv',
   rtl='lattice_ip/apb_inter/rtl/apb_inter.v',
   tests='lattice_apb_inter_m00_test lattice_apb_inter_m01_test lattice_apb_inter_crossbank_test '
         'lattice_apb_inter_random_test lattice_apb_inter_stress_test lattice_apb_inter_error_resp_test '
         'lattice_apb_inter_back2back_test lattice_apb_inter_unmapped_test')
_s('vivado_ip', 'ahblite_axi_bridge_0', 'tb_top', 'ahb axi',
   tb='vivado_ip/ahblite_axi_bridge_0/sim/tb_top.sv',
   inc='vivado_ip/common vivado_ip/ahblite_axi_bridge_0/sim',
   xil=True,
   tests='vivado_ahb2axi_smoke_test vivado_ahb2axi_rw_test vivado_ahb2axi_burst_test vivado_ahb2axi_err_test '
         'vivado_ahb2axi_narrow_test vivado_ahb2axi_rand_test vivado_ahb2axi_stress_test '
         'vivado_ahb2axi_error_resp_test')
_s('vivado_ip', 'axi_ahblite_bridge_0', 'tb_top', 'axi ahb',
   tb='vivado_ip/axi_ahblite_bridge_0/sim/tb_top.sv',
   inc='vivado_ip/common vivado_ip/axi_ahblite_bridge_0/sim',
   xil=True,
   tests='vivado_axi2ahb_smoke_test vivado_axi2ahb_rw_test vivado_axi2ahb_err_test vivado_axi2ahb_narrow_test '
         'vivado_axi2ahb_rand_test vivado_axi2ahb_stress_test vivado_axi2ahb_error_resp_test')
_s('vivado_ip', 'axi_apb_bridge_0', 'tb_top', 'axi apb',
   tb='vivado_ip/axi_apb_bridge_0/sim/tb_top.sv',
   inc='vivado_ip/common vivado_ip/axi_apb_bridge_0/sim',
   xil=True,
   tests='vivado_axi2apb_smoke_test vivado_axi2apb_rw_test vivado_axi2apb_slverr_test vivado_axi2apb_wait_test '
         'vivado_axi2apb_rand_test vivado_axi2apb_stress_test vivado_axi2apb_error_resp_test')
_s('vivado_ip', 'axi_crossbar_0', 'tb_top', 'axi',
   tb='vivado_ip/axi_crossbar_0/sim/tb_top.sv',
   inc='vivado_ip/common vivado_ip/axi_crossbar_0/sim',
   xil=True,
   tests='vivado_axi_smoke_test vivado_axi_rw_test vivado_axi_rand_test vivado_xbar_decerr_test '
         'vivado_axi_stress_test vivado_axi_error_resp_test')
_s('vivado_ip', 'axi_data_fifo_0', 'tb_top', 'axi',
   tb='vivado_ip/common/tb_axi_path.sv',
   inc='vivado_ip/common vivado_ip/axi_data_fifo_0/sim',
   define='XIL_DUT=axi_data_fifo_0',
   xil=True,
   tests='vivado_axi_smoke_test vivado_axi_rw_test vivado_axi_rand_test vivado_axi_regression_test '
         'vivado_axi_stress_test vivado_axi_error_resp_test')
_s('vivado_ip', 'axi_dwidth_converter_0', 'tb_top', 'axi',
   tb='vivado_ip/common/tb_axi_path.sv',
   inc='vivado_ip/common vivado_ip/axi_dwidth_converter_0/sim',
   define='XIL_DUT=axi_dwidth_converter_0 XIL_SPLIT_CLK XIL_M_WIDTH=32 AXI_IF_DATA_WIDTH=64 AXI_MAX_DATA_WIDTH=64',
   xil=True,
   tests='vivado_axi_smoke_test vivado_axi_rw_test vivado_dwidth_narrow_test vivado_axi_rand_test '
         'vivado_axi_stress_test vivado_axi_error_resp_test')
_s('vivado_ip', 'axi_mmu_0', 'tb_top', 'axi',
   tb='vivado_ip/common/tb_axi_path.sv',
   inc='vivado_ip/common vivado_ip/axi_mmu_0/sim',
   define='XIL_DUT=axi_mmu_0 XIL_NO_REGION',
   xil=True,
   tests='vivado_axi_smoke_test vivado_axi_rw_test vivado_axi_rand_test vivado_axi_regression_test '
         'vivado_mmu_decerr_test vivado_axi_stress_test vivado_axi_error_resp_test')
_s('vivado_ip', 'axi_register_slice_0', 'tb_top', 'axi',
   tb='vivado_ip/common/tb_axi_path.sv',
   inc='vivado_ip/common vivado_ip/axi_register_slice_0/sim',
   define='XIL_DUT=axi_register_slice_0',
   xil=True,
   tests='vivado_axi_smoke_test vivado_axi_rw_test vivado_axi_rand_test vivado_axi_regression_test '
         'vivado_axi_stress_test vivado_axi_error_resp_test')
