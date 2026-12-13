# XVMC 1.0 最小可运行示例（经典卡片格式输入）

一个**真正跑通**的 XVMC 1.0（Matthias Fippel, DKFZ Tübingen）示例：

* 10 x 10 x 10 个 1 cm 水体素（密度默认 1.0 g/cm³）
* 一束 6 MeV 单能光子束（等中心处 6 x 6 cm 野、GANTRY 0°、机架 0°）
* 400 万个历史（history），约 3.2 s CPU（4 线程）

```
xvmc_example/
├── patient/plan.vmc      <- 输入文件（经典卡片格式）
├── run.sh                <- 运行脚本
├── run_output.log        <- 一次完整成功运行的输出
├── README.md             <- 本文件
├── make_input.py         <- 生成 plan.vmc 的脚本（保证列位置正确）
├── dat/                  <- XVMC 1.0 运行数据（本例自行合成，见第 5 节）
│   ├── water.data  compton.data  pair.data  tot_pair.data
├── tools/
│   ├── gen_dat.py        <- 生成上面 4 个数据文件的脚本
│   ├── esp.csv           <- ESTAR 电子阻止本领原始数据
│   └── fcs.csv           <- EPDL 光电/康普顿/对产生的 μ 数据
└── debug/asan_water_data_overflow.log   <- 用 ASan 定位原 dat 包数据错误的记录
```

## 1. 运行

```sh
cd /tmp/xvmc_example
./run.sh                     # 或： XVMC_HOME=/tmp/xvmc_example XVMC_WORK=/tmp/xvmc_example \
                             #     /tmp/xmcrepo/build/xvmc patient plan
```

环境变量（见 `init_xvmc.cpp`）：

| 变量 | 作用 | 备注 |
|------|------|------|
| `XVMC_HOME` | **必须设置**，指向含 `dat/` 的目录 | 未设置直接报错退出（`init_xvmc.cpp:226`）；程序读 `$XVMC_HOME/dat/{water,compton,pair,tot_pair}.data`（`init_xvmc.cpp:245-269`） |
| `XVMC_WORK` | 输入/输出根目录 | 不设则用当前目录；输入为 `$XVMC_WORK/patient/plan.vmc`，输出写到同一 `patient/` 目录 |

## 2. 输入文件全文（`patient/plan.vmc`）

```
*PHANTOM        |
-VOXELSIZE      | 1.0 1.0 1.0
-DIMENSION      | 10 10 10
*GLOBAL-DATA    |
-E-CUTOFF       | 0.5
-ESTEPE         | 0.12
-P-CUTOFF       | 0.05
-WRITE-3D-DOSE  | 2
-XY-PLANE       | 5.0
-Z-PROFILE      | 5.0 5.0
-DOSE-TYPE      | 0
-NUM-FRACTIONS  | 1
-REFERENCE-POINT| 5.0 5.0 5.0
-RANDOM-SET     | 12 34 56 78
*BEAM-PARAMETERS|
-BEAM-WEIGHT    | 1
-DEVICE-TYPE    | 100
-EVENT-NUMBER   | 4000000 1 1 4
-NOMINAL-ENERGY | 6
-ISOCENTER      | 5.0 5.0 5.0
-GANTRY-ANGLE   | F 0
-TABLE-ANGLE    | 0
-COLL-ANGLE     | 0
-COLL-WIDTH-X   | 6
-COLL-WIDTH-Y   | 6
*END-INPUT      |
```

### 卡片语法（`io_routines.cpp::read_inp_file`）

* 第 0 列：`*` = 块（block）开始，`-` = 关键字卡片
* 第 1..16 列：块名 / 关键字名，**必须左对齐、右侧空格填满、第 16 列为 `|`**（比较时是 16 字节精确匹配）
* 第 17 列起：数值
* `*END-INPUT      |` 是**强制结束符**；文件没有它会报
  `unexpected end of input file, no *END-INPUT | block found`（`io_routines.cpp` 里已有的本地未提交改动新增的报错）
* 未知块/关键字只打印 warning，不会终止

### 逐卡片说明

| 卡片 | 含义 | 本例取值 | 源码位置 |
|------|------|----------|----------|
| `*PHANTOM` | 体模块；块内出现时程序会自动生成 `patient/patient.hed` + `.dmx`（密度网格） | – | `io_routines.cpp:105` |
| `-VOXELSIZE` | 体素边长 (cm)，XYZ | 1.0 1.0 1.0 | `io_routines.cpp:121` |
| `-DIMENSION` | 体素数 XYZ | 10 10 10 | `io_routines.cpp:129` |
| `-CHANGE-DENSITY` | 逐体素改密度（体素个数 → 密度列表） | 未用 | `io_routines.cpp:150` |
| `*GLOBAL-DATA` | 全局参数块 | – | `io_routines.cpp:106` |
| `-E-CUTOFF` | 电子输运截断能 (MeV) | 0.5 | `io_routines.cpp:181` |
| `-ESTEPE` | 电子每步最大相对能量损失 | 0.12 | `io_routines.cpp:187` |
| `-P-CUTOFF` | 光子截断能 (MeV) | 0.05 | `io_routines.cpp:192` |
| `-P-CUTOFF-KERMA` / `-P0-CUTOFF-KERMA` / `-P1-CUTOFF-KERMA` | KERMA 计算的截断 | 默认 1.0 / 2.0 | `io_routines.cpp:197` |
| `-WRITE-3D-DOSE` | 1=写 3D 剂量, 2=同时写误差 | 2 | `io_routines.cpp:213` |
| `-XY-PLANE` | 要输出的 z 截面 (cm) | 5.0 | `io_routines.cpp:250` |
| `-XZ-PLANE` / `-YZ-PLANE` | 要输出的 y / x 截面 | 未用 | `io_routines.cpp:281,312` |
| `-Z-PROFILE` | 沿 z 的剂量曲线（取 x,y 两个位置） | 5.0 5.0 | `io_routines.cpp:405` |
| `-X-PROFILE` / `-Y-PROFILE` | 沿 x / y 的曲线 | 未用 | `io_routines.cpp:343,374` |
| `-PORTAL-DOSE` | portal 剂量虚拟体 | 未用 | `io_routines.cpp:437` |
| `-DOSE-TYPE` | 0=水剂量, 1=膜剂量, 2=电离室(空气) | 0 | `io_routines.cpp:480` |
| `-NUM-FRACTIONS` | 分次数（影响 MU 换算） | 1 | `io_routines.cpp:514` |
| `-REFERENCE-POINT` | 参考剂量点 (cm) | 5 5 5 | `io_routines.cpp:519` |
| `-RANDOM-SET` | 随机数种子（4 个整数） | 12 34 56 78 | `io_routines.cpp:524` |
| `*BEAM-PARAMETERS` | 束参数块（每个块 = 一条束） | – | `io_routines.cpp:108` |
| `-BEAM-WEIGHT` | 束权重（MU 或 %） | 1 | `io_routines.cpp:537` |
| `-DEVICE-TYPE` | 设备/模型类型，见第 4 节 | 100 | `io_routines.cpp:549` |
| `-DEVICE-KEY` | 加速器基数据文件名（不含 `.bdt`）→ `$XVMC_HOME/dat/<key>.bdt` | 未用 | `io_routines.cpp:634`, `beam_model.cpp:102` |
| `-APPLICATOR` | 电子束限束器/应用器 id 字符串 | 未用 | `io_routines.cpp:655` |
| `-EVENT-NUMBER` | `n_history n_repeat n_rotate n_batch` | 4000000 1 1 4 | `io_routines.cpp:676` |
| `-NOMINAL-ENERGY` | 标称能量 (MeV) | 6 | `io_routines.cpp:693` |
| `-ISOCENTER` | 等中心坐标 (cm) | 5 5 5 | `io_routines.cpp:698` |
| `-GANTRY-ANGLE` | `F <角>` 固定机架角；`T <起> <止>` 角度扫描 | F 0 | `io_routines.cpp:705` |
| `-TABLE-ANGLE` | 床角 (°) | 0 | `io_routines.cpp:722` |
| `-COLL-ANGLE` | 准直器旋转角 (°) | 0 | `io_routines.cpp:727` |
| `-COLL-WIDTH-X` / `-COLL-WIDTH-Y` | 以等中心为中心的对称野宽 (cm) | 6 / 6 | `io_routines.cpp:732,740` |
| `-COLL-LEFT-X` / `-COLL-RIGHT-X` / `-COLL-LEFT-Y` / `-COLL-RIGHT-Y` | 非对称野（左右边界，cm） | 未用 | `io_routines.cpp:746-780` |
| `-IRREGULAR-FIELD` | 不规则野（多边形） | 未用 | `io_routines.cpp:768` |

## 3. 输出与剂量合理性

一次成功运行写出（均在 `patient/`）：

| 文件 | 内容 |
|------|------|
| `patient.hed` / `patient.dmx` | 体模尺寸与密度网格（由 `*PHANTOM` 自动生成） |
| `plan00.hed` / `plan00.d3d` / `plan00.e3d` | 计划总剂量、剂量、剂量误差（二进制 float，10×10×10） |
| `plan01.*` | 第 0 条束单独的剂量/误差 |
| `plan.xy0` | z = 5 cm 处的 2D 剂量平面（文本） |
| `plan.pz0` | 沿 z 的中心轴剂量曲线（文本） |

`run_output.log` 关键行（400 万历史，4 线程）：

```
XVMC> Average beam area on the calculation cube surface: 32.49 cm^2
XVMC>   Effective beam width: 5.7 cm
XVMC> Total minimum step size: 0.0681243 cm
XVMC> Total maximum step size: 0.0681243 cm
XVMC> Total CPU time: 3.24 s
XVMC> Reference dose: 0.0995816 +/- 0.00153934 10^-10 Gy cm^2
XVMC> Average ICCR error:       1.56739 %
XVMC> Maximum Dose:   0.10918 10^-10 Gy cm^2
```

* **量纲**：剂量文件里的数值单位是 `10^-10 Gy·cm²`，且是**按入射光子归一（每束流光子）**的：
  4 000 000 与 8 000 000 个历史给出的参考点剂量分别是 0.0995816 与 0.0997756，统计上一致 → 与历史数无关。
  若按 6 MV 加速器每 MU 约 1e9–2e9 个光子（10×10 野、SSD 100）折算，本例对应约
  1–2 cGy·cm²/MU，与真实 6 MV 的 "1 MU ≈ 1 cGy·cm² @ dmax" 同量级（单能 6 MeV 比真实 6 MV 谱更硬，比值偏大属正常）。
* **深度剂量**（`plan.pz0`，z 从 0 进入，单位 1e-10 Gy·cm²）：

  | z (cm) | 0.5 | 1.5 | 2.5 | 3.5 | 4.5 | 5.5 | 6.5 | 7.5 | 8.5 | 9.5 |
  |--------|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|
  | dose | 0.0515 | 0.0993 | **0.1065** | 0.1030 | 0.1010 | 0.0982 | 0.0961 | 0.0931 | 0.0891 | 0.0860 |

  单能 6 MeV 的电子平衡深度 dmax ≈ 2.5 cm，之后缓慢衰减；10 cm 深处仍剩 81 %
  （μ_tot(6 MeV) ≈ 0.028 cm²/g → exp(-0.28) ≈ 0.76，量级一致）。
* **侧向剂量**（`plan.xy0`，z = 5 cm，y = 4.5 cm，沿 x）：
  1.5 cm → 0.0117，2.5~7.5 cm → 0.087~0.099（平台），8.5 cm → 0.0123，9.5 cm → 0.0008，
  即 6×6 cm 野边缘在 x = 2 cm / 8 cm 处有正确的半影。

## 4. `DEVICE-TYPE` / `DEVICE-KEY` 的取值含义

`DEVICE-TYPE`（`io_routines.cpp:549`）：≥100 为光子束，<100 为电子束；随后映射到内部 `model_id`
（`init_beam.cpp:106-200`）：

| DEVICE-TYPE | 类型 | model_id | 是否需要 `.bdt` 基数据 |
|--------------|------|----------|------------------------|
| 100 | 光子：单能点源 | 0 | **不需要**（本例所用） |
| 101 | 光子：多能点源 | – | 代码直接报错 “not implemented” |
| 102 | 光子：双高斯源、单能 | -1 | 需要（`p_beam_2gauss_mono`） |
| 103 | 光子：双高斯源、多能 | 1 | 需要 |
| 121 | 光子：点源 + 能量谱 | 21 | 需要（`p_beam_1point_spec`） |
| 131 | 光子：相空间文件 | 31 | 代码里被注释掉，会走 default → 报错 |
| 0 / 1 | 电子：点源 单能 / 多能 | 0 / 1 | – |
| 2 / 3 | 电子：三重源 单能 / 多能 | -3 / 1… | – |
| -4 / 4 | 电子：三重源（带凹凸修正） | -4 / 4 | – |

`DEVICE-KEY`：基数据文件名（不含扩展名），程序拼成 `$XVMC_HOME/dat/<key>.bdt` 并读取
（`beam_model.cpp:102-190`）。该文件**必须**包含 `BASE-DATA-FILE-VERSION: 1.4`，
其它版本直接报错退出（`beam_model.cpp:157`）——随包提供的 `3729X6MV/XVMC/linac.bdt` 声明的是
`1.6`，所以在这份 1.0 源码上用不了。`APPLICATOR` 只是电子束的应用器/限束器 id 字符串。

## 5. 运行数据文件（为什么需要自己生成）

随包给的 `dat/` 是**新版 XVMC** 的数据（`media.data`、`element.data`、`photo.data`、`brems.data`、
`ct_ramp.data`、`vmc_ms.data`…），1.0 源码根本不用它们；而 1.0 必需的 `water.data` 只有 5 行
介质密度表（`Water 0.9 1.1 1 / Air …`），被 `photon_data_inp::read()` 当成传输表读入后
`num = 0` → 数组长度为 0 → **段错误**（ASan: `heap-buffer-overflow in get_index() at xvmc_util.cpp:27
← photon_data_init() at photon_data.cpp:62 ← init_beam() at init_beam.cpp:532`，
见 `debug/asan_water_data_overflow.log`）。

因此本例用 `tools/gen_dat.py` 合成了 1.0 格式的 4 个文件（`dat/`）：

| 文件 | 格式（1.0 读法） | 本例来源 |
|------|------------------|----------|
| `water.data` | 首行 `num`，随后每行 13 个逗号分隔数：`E, mu_phot, -, mu_comp, mu_pair, mu_tot, mu_en, -, -, -, -, -, -`；**同一份文件还被电子输运读作** `E, -, -, -, -, -, -, s_col, s_rad, s_tot, s_scat, s_air, s_photo`。文件单位：μ 为 m²/kg（程序 ×10→cm²/g），s 为 MeV·m²/kg（×10→MeV·cm²/g） | 电子阻止本领取 ESTAR（`tools/esp.csv`）；光电/对产生 μ 取 EPDL（`tools/fcs.csv`）；μ_en = μ_pe + 康普顿能量吸收部分（数值积分）；康普顿总量用**精确 Klein–Nishina** 数值积分（本次内核对过 Thomson 极限与 511 keV 的 0.286 barn） |
| `compton.data` | `emin emax ne_in n_bin` + `ne_in×n_bin` 个数，存 `x = ln(E'/k_min)/ln(E/k_min)`（散射能 CDF 的等分位点） | 精确 KN 差分截面的逆 CDF |
| `pair.data` | `emin emax ne_in n_bin` + 每行 n_bin 个 x（正电子能量份额）+ n_bin 个 f（CDF） | 简化为能量对半分（x = 0.5，f = 1），程序走线性插值分支 |
| `tot_pair.data` | `n_energy emin emax` + n_energy 个 μ_pair (cm²/g) | EPDL `pair_triplet` |

注意：**程序并不使用 `water.data` 里的 μ_comp / μ_pair**——μ_comp 由代码内置的 Klein–Nishina
闭式公式算出（`photon_data.cpp:62` → `compton_XS_total::get()`），μ_pair 来自 `tot_pair.data`；
从文件里真正被采用的是 μ_phot、μ_en（光子侧）和 s_col、s_rad、s_scat、s_air、s_photo（电子侧）。

重新生成：`python3 tools/gen_dat.py /tmp/xvmc_example/dat`。

## 6. 怎么改

| 想改什么 | 改哪张卡 | 备注 |
|----------|----------|------|
| 体模大小 | `-VOXELSIZE`、`-DIMENSION` | 体素数 × 体素边长；`-ISOCENTER` 必须落在体内 |
| 能量 | `-NOMINAL-ENERGY` (MeV) | 数据表覆盖 0.05–25 MeV；超过 25 MeV 需扩 `water.data` |
| 野大小 | `-COLL-WIDTH-X` / `-COLL-WIDTH-Y` | 对称野；非对称用 `-COLL-LEFT/RIGHT-X/Y` |
| 准直器旋转 | `-COLL-ANGLE` (°) | |
| 统计量 | `-EVENT-NUMBER` 的第 1 个数 | `n_batch` 必须是 CPU 核数（本机 4）的整数倍，否则程序自动改并给 warning |
| 加速器/能谱 | `-DEVICE-TYPE 121` + `-DEVICE-KEY <名字>` | 需要自备 `BASE-DATA-FILE-VERSION: 1.4` 的 `<名字>.bdt` |
| 剂量类型 | `-DOSE-TYPE` | 0 水 / 1 膜 / 2 电离室（空气） |
| 输出更多剖面 | `-XZ-PLANE`、`-YZ-PLANE`、`-X-PROFILE`、`-Y-PROFILE` | |

## 7. 踩坑与代码发现（未改源码）

1. **`dat/` 数据包版本不匹配**（上面第 5 节）：1.0 需要 `water.data` 等 4 个文件，包里没有，
   提供的同名文件是媒体密度表 → 段错误。本例自行合成，未改动源码。
2. **`compton_XS_total::get()`（`compton_XS_total.cpp:65-72`）的 Klein–Nishina 总截面有偏差**：
   公式里用 `kappa = EMASS/energy = mc²/E`，但该闭式解要求 `alpha = E/mc²`，最后又乘了一个
   `kappa`。与精确 KN（数值积分）比：0.1 MeV 低 4.8 %，0.511 MeV 相同，1 MeV 高 7.1 %，
   2 MeV 高 14.4 %，6 MeV 高 20.4 %（代码在 6 MeV 给 μ_comp = 0.02448 cm²/g，精确值 0.02033，
   XCOM 水在 1 MeV 的非相干散射 0.0659 也与精确值一致、与代码的 0.0706 不符）。
   这不影响“能否跑通”，但会让 6 MV 以上能谱的能量沉积偏高。
3. **电子数据上限被写死**：`init_beam.cpp:549-550` 把电子输运的 `maximum_energy = 25 MeV`、
   `average_energy = 1 MeV` 写死（与束流标称能量无关）。本例 `water.data` 因此覆盖到 25 MeV。
4. **基数据文件版本**：`beam_model.cpp:157` 只接受 `BASE-DATA-FILE-VERSION: 1.4`。
5. **`*END-INPUT      |` 必须存在**，否则报 “unexpected end of input file”（该报错来自工作区里
   已有的未提交改动 `io_routines.cpp`，本次未再改动源码，`git status` 仍只有这一处 M）。
6. **统计量**：事件数太少时（例如 2000）`Efficiency` 会打印 `inf`、`ICCR error` 到几十 %，
   深度曲线全是噪声；4×10⁶ 个历史时 ICCR ≈ 1.6 %。

---

## 5. 用真机数据跑（bdt 转换）

`bdtconv/` 子目录放的是把本机（Elekta Synergy MLCi2，机器号 3729X6MV）的 Monaco
基数据 `XVMC/linac.bdt`（格式版本 1.6）转换成 XVMC 1.0 可读的 1.4 格式的过程与结果：

- `bdtconv/convert_bdt.py` —— 转换脚本，每个补齐字段都注明来源与依据
- `bdtconv/dat/linac_1_4.bdt` —— 转换结果
- `bdtconv/patient/plan.vmc` —— 算例输入（`DEVICE-TYPE 103` + `DEVICE-KEY linac_1_4`）
- `bdtconv/validation.md` —— 字段映射表、运行日志、与 `3729X6MV/meas/` 实测数据的对比与结论

**注意两个不同的 dat 目录**（`init_xvmc.cpp`）：

| 用途 | 路径 |
|------|------|
| 输运数据 water.data / compton.data / pair.data / tot_pair.data | `$XVMC_HOME/dat/` |
| 束基数据 `<DEVICE-KEY>.bdt` | `$XVMC_WORK/dat/`（默认是当前目录的 dat/） |

两者可以不同；上面的示例把它们设成同一个目录，所以看不出来。
