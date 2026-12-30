# Chạy trên Xcelium

Thư mục này chạy trên Xcelium (Linux) toàn bộ regression và các thí nghiệm của bài báo. Kết quả ghi vào `regression/xcelium/`; kho đã có sẵn kết quả dùng trong bài. Kết quả QuestaSim của phiên bản trước trong `regression/` được giữ để đối chiếu.

Suite `amba`, `lattice_ip` và `vivado_ip` cần RTL do Lattice Radiant và Vivado sinh ra, không kèm trong kho (xem README ở thư mục gốc).

## 1. Chuẩn bị

Cần có `xrun`, `imc` (để gộp coverage) và Python từ 3.6 trở lên, không cần cài thêm thư viện.

```bash
git clone https://github.com/hieupham1206/VIP_AMBA_paper.git && cd VIP_AMBA_paper
xrun -version ; imc -version ; python3 --version
export XRUN_BUILD=/đường/dẫn/build         # tùy chọn: thư mục build, nên đặt trên ổ đĩa cục bộ không bị dọn tự động
```

Kiểm tra server trước khi chạy. Script này tìm `xrun`, `imc`, UVM, Python, license và chạy thử một test UVM nhỏ:

```bash
bash xcelium/check_env.sh
```

| Biến môi trường | Ý nghĩa | Mặc định |
|---|---|---|
| `XRUN`, `IMC` | lệnh gọi simulator và công cụ coverage | `xrun`, `imc` |
| `XRUN_UVM` | giá trị của `-uvmhome` | `CDNS-1.1d` |
| `XRUN_BUILD` | thư mục build | `<repo>/build_xrun` |
| `XRUN_ELAB_OPTS`, `XRUN_RUN_OPTS` | tùy chọn thêm khi elaborate, khi chạy | trống |

Nếu bản cài đặt không có `CDNS-1.1d`, xem các thư viện UVM hiện có bằng `ls $(dirname $(which xrun))/../methodology/UVM` rồi đặt lại `XRUN_UVM`.

## 2. Chạy tất cả bằng một script

`run_all.sh` chạy lần lượt mọi phần, tính lại các con số của bài báo và đóng gói thành một file. Tham số cuối là số mô phỏng chạy song song, mỗi mô phỏng dùng một license.

Chạy thử trước. Lần chạy này đi qua mọi bước với ít test và ít seed, nên lỗi về tùy chọn lệnh sẽ lộ ra sớm:

```bash
bash xcelium/run_all.sh --quick 4          # kết quả: xcelium_quick.tgz
```

Ở lần chạy thử, `paper_data.txt` ghi `THIEU` ở những mục chưa chạy, đó là bình thường.

Khi mọi bước đều đạt thì chạy đầy đủ:

```bash
nohup bash xcelium/run_all.sh 8 > run_all.log 2>&1 &
tail -f run_all.log                        # kết quả: xcelium_paper_data.tgz
```

Nếu bị ngắt giữa chừng, gọi lại đúng lệnh cũ: các bước đã xong được bỏ qua, và regression chỉ chạy lại những test FAIL. File kết quả luôn được tạo, kể cả khi có bước lỗi, và có sẵn log để tìm nguyên nhân.

Cũng có thể chạy riêng từng phần:

| Lệnh `python3 xcelium/...` | Nội dung | Kết quả trong `regression/xcelium/` |
|---|---|---|
| `run_regression.py --jobs 8` | 364 lần chạy, coverage | `results/` |
| `run_perf_validation.py` | so bộ đo hiệu năng với phép đo tham chiếu từ VCD, 81 phép đo | `perfval/summary.txt` |
| `run_perf_stats.py --jobs 8` | 10 thí nghiệm hiệu năng trên hai SoC, 10 seed | `perfstats/` |
| `run_paper_exp.py b1`, `run_paper_exp.py c1` | nguyên nhân stall ở `axi_rs`; CPU0 nối thẳng vào bộ nhớ | `paper_exp/` |
| `run_rb_stall.py` | số chu kỳ stall theo từng kênh AXI trên mọi bus của hai SoC | `paper_exp/rb_stall.txt` |
| `run_fault_injection.py --jobs 8` | chèn 20 lỗi vào RTL | `fault_injection/` |
| `run_sim_cost.py` | chi phí mô phỏng của từng thành phần, chạy khi máy rảnh | `simcost/summary.txt` |

`run_fault_injection.py` chạy các test trên RTL nguyên bản trước, test nào không PASS ở bước này thì không được dùng để kết luận. Mô phỏng bị hỏng giữa chừng, ví dụ do hết license, được ghi là `SIM_ERROR` chứ không tính là phát hiện được lỗi.

`run_paper_exp.py` đối chiếu với kết quả của `run_perf_stats.py` nên phải chạy sau. Các tùy chọn `--only`, `--test`, `--seeds`, `--rerun-failed` được ghi ở đầu từng script.

## 3. Đọc kết quả

- `paper_data.txt`: mọi con số của bài báo có nguồn từ mô phỏng, giá trị trong bài đặt cạnh giá trị đo được. `paper_data.csv` chứa cùng nội dung.
- `env.txt`: phiên bản simulator, UVM, máy chạy.
- `results/summary.txt`: số test PASS và FAIL theo nhóm.
- `results/results.csv`: từng lần chạy, kèm các lỗi đã khai báo mà test phát hiện được.
- `results/compare_questa.txt`: những test có kết quả khác với QuestaSim.
- `results/*cov_*.txt`: coverage do IMC báo cáo; `*_uncovered.txt` liệt kê từng dòng chưa đạt.

Hai simulator có bộ sinh số ngẫu nhiên khác nhau, nên cùng một seed vẫn cho hai chuỗi kích thích khác nhau. Vì vậy các số đo hiệu năng lệch nhẹ so với QuestaSim, và bài báo lấy toàn bộ số liệu từ Xcelium. Cách tính statement, branch và expression coverage của hai công cụ cũng khác nhau, không so trực tiếp được. Các phần loại trừ trong `cov_exclude.do` chưa áp dụng cho IMC, nên coverage RTL ở đây là số trước loại trừ.

Muốn biết một test có phụ thuộc seed hay không, chạy lại với seed gốc khác. Kết quả được ghi riêng vào `results_seed7/`:

```bash
python3 xcelium/run_regression.py --base-seed 7 --jobs 8
```

## 4. Khi có lỗi

Khi elaborate lỗi, script in 5 dòng lỗi đầu và đường dẫn tới log `elab_*.log` trong thư mục build. Mọi log cần để tìm lỗi đều có trong file `.tgz`.

Nếu chỉ báo cáo coverage bị lỗi thì không cần mô phỏng lại, database vẫn còn trong thư mục build:

```bash
python3 xcelium/run_regression.py --cov-only
```
