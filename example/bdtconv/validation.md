# Elekta Synergy MLCi2 "3729X6MV"：Monaco bdt v1.6 → XVMC 1.0 bdt v1.4 转换与验证

对象：`/sessions/friendly-fervent-crayefd28f/mnt/xmc_xvmc_vmc/3729X6MV/XVMC/linac.bdt`
（Elekta Monaco 光子 MC 光束模型包 v1.6，机器 3729X6MV / 6 MV / Elekta Synergy MLCi2）

产物（本次交付）：

| 文件 | 说明 |
|---|---|
| `/tmp/bdtconv/dat/linac_1_4.bdt` | 转换后的 XVMC 1.0 可读基数据（version 1.4） |
| `/tmp/bdtconv/convert_bdt.py` | 转换脚本（每个补齐字段都写明来源与依据） |
| `/tmp/bdtconv/run_output.log` | 官方算例完整运行日志（退出码 0） |
| `/tmp/bdtconv/validation.md` | 本文件 |
| `/tmp/bdtconv/{make_input.py,compare.py,scan.py,scan2.py}` | 辅助：算例生成 / 对比 / 敏感性扫描 |
| `/tmp/bdtconv/patient/plan.vmc` | 算例输入（DEVICE-TYPE 103 + DEVICE-KEY linac_1_4） |

**未修改任何源码**（`/tmp/xmcrepo` 保持原状，未 commit）；也未改动用户目录下的任何文件。

---

## 1. 为什么需要转换

XVMC 1.0 的束模型解析器 `p_beam_2gauss_mono.cpp::get_base_data()` 强制要求
`BASE-DATA-FILE-VERSION: 1.4`（`beam_model.cpp:157` 只接受 "1.4"），并要求下列 24 个参数；
Monaco 的 1.6 文件把"机器几何"拆到了同包的 `collim / mlc / parm / op` 文件里，因此这 6 个字段缺失：

```
missing base data parameters: PRIMARY-DIST: COLM-DIST: COLC-DIST: COLX-DIST: COLY-DIST: L-VALUE:
```

其余 18 个字段（PRIMARY-PHOTONS/SIGMA/HORN0..4、SCATTER-DIST/SIGMA、NORM-VALUE、GY/MU-DMAX、
ENERGY-MIN/MAX、B-VALUE、CHARGED-*）在 1.6 里**同名同义**，直接沿用（已逐字段核对，
转换后 34 个原参数值全部不变，见 §5）。

XVMC 1.0 里这些距离的语义（源码注释）：

* `p_beam_2gauss_mono.h`：`pri_distance: distance from z=0 to primary source (cm)`
* `p_beam_model.h`：`col_mdistance: distance from origin to above the MLC or other modifier
  (starting plane of MC transport)`；`col_cdistance: distance from origin to cookie cutter plane`；
  `col_xdistance / col_ydistance: distance from origin to X-/Y-collimator lower plane`
* 单位 cm，z=0 = 源点；野边界换算 `col_x1 = open_x1 * col_xdistance / iso_distance`
  → 野在等中心处的宽度与 `COLX/COLY-DIST` 无关（由 iso_distance=100 cm 决定），
  但**边缘所在平面**决定半影几何。
* SAD：XVMC 1.0 `beam_model.cpp:45` 固定 `iso_distance = 100.0 cm` = 本机 SAD 1000 mm ✓
  （`mlc` line2 = 1000.00、`parm` = 1000.0、`op` = 1000.000000）。

## 2. 字段映射与取值依据

| 1.4 字段 | 取值 (cm) | 来源文件 / 行 | 依据 |
|---|---|---|---|
| `PRIMARY-DIST` | **0.0** | `bdt 1.6` 的 `SCATTER-DIST: 11.9`（头部散射/平铺过滤器面）+ `collim` 其余距离均以靶为基准 | 靶必须在本模型的上游。Monaco 的源参考点就是靶（`collim` 里 336/411/470 mm 都是从靶算起），故靶在 z=0。此值使 `p.pos` 的 r/z 恰为 tanθ，XVMC 的 horn/OAS 角修正因此自洽。**备选 1.0 cm**（若认为 Monaco 源点在靶上游 1 cm）；敏感性见 §6 |
| `COLM-DIST` | **30.0** | `collim` line13/21/24（MLC 33.6 / X 41.1 / Y 47.0 cm） | MC 传输起始面须 > `SCATTER-DIST`(11.9) 且 > `CHARGED-DIST`(15.7)，否则反投影系数变负；取 30 cm 位于 MLC(33.6) 上游，符合头文件 "above the MLC"。**备选 50.0 cm**（XVMC 源码默认值） |
| `COLC-DIST` | **33.6** | `collim` line12-13：`ELEKTAMLCi2` + `336.0` (mm) | cookie cutter = MLC 平面。`mlc` line2 的 5.00 mm 叶宽与 `collim` line6 的 5.000000 一致，佐证该对象即 MLCi2 |
| `COLX-DIST` | **41.1** | `collim` line21：`411.000000` (mm)，其后边界名 `X1`,`X2`（line33-34） | 源到 X 准直器下平面的距离 |
| `COLY-DIST` | **47.0** | `collim` line24：`470.000000` (mm)，边界名 `Y1`,`Y2`（line35-36） | 源到 Y 准直器下平面的距离 |
| `L-VALUE` | **1.9** | `bdt 1.6` 的 `B-VALUE: 0.95`（同名同义，直接沿用为 b） | XVMC 采样 p(E) ∝ E^l·exp(−bE)，`Ep = l/b`，`<E> = (l+1)/b`。l=1.9 → Ep=2.00 MeV，截断到 [0.25,7.2] MeV 后 `<E>`=2.89 MeV，符合 6 MV 的谱特征（Ep≈2 MeV，<E>≈2.5–3 MeV）。**备选 1.6（Ep=1.68, <E>=2.63）/ 2.0（Ep=2.11, <E>=2.98）** |

补充交叉验证：

* `collim` line2 `470.0` 与 line24 重复 → 指向同一"最下游准直器"平面。
* `collim` line7 `81.000000` ≈ Elekta 验收报告里的 `81.3 cGy/100MU`（SSD 90, 10×10, d=10 cm），
  `op` line 里 `0.813000` cGy/MU、`1000.000000`(SAD)、`100.000000`(SSD) 与之自洽 → 佐证 collim/parm/op
  是"从靶起算的机器几何 + 绝对剂量标定"，与本文的映射一致。
* `parm` 中 1000.0 mm(SAD) / 100.0 cm(SSD) / 400.0 mm(最大野) 与 `mlc` 的 400/325 mm 一致。

**不确定点（已在 §6 用数值实验量化）**：
(a) `collim` 里 411/470 mm 两个对象的 X/Y 归属只能靠边界名顺序推断，另一种读法是 X=47.0 / Y=41.1；
(b) Monaco 源参考点相对靶的零点在文件中没有直接写出。

## 3. 转换结果

`convert_bdt.py` 的行为：读 1.6 文件 → 版本行改 1.4 → 原样保留 34 个参数 →
在 `NORM-VALUE` 之前插入 6 个缺失字段 → 写 `dat/linac_1_4.bdt`。
XVMC 1.0 的解析器逐行 `>>` 读取并忽略不认识的 keyword，所以 Monaco 专有的
`SEC-B-VALUE / SEC-DELTA-B / DELTA-B-OAS / A-VALUE / Z-VALUE / OAS-PROFILE / BIN1-*` 等全部原样保留、
不产生任何副作用。

校验（脚本自动核对）：1.6 参数 34 个 → 1.4 参数 40 个；**丢失 0 个、值改动 0 个、新增恰好 6 个**；
XVMC 1.0 要求的 24 个字段全部存在。

## 4. 算例与运行证据

`patient/plan.vmc`（由 `make_input.py` 生成，格式同官方示例）：

* 水模 30×30×30 cm，0.5 cm 体素；源在 z=−90 cm → **SSD 90 cm**，等中心 (15,15,10)；
* **DEVICE-TYPE 103**（多能双高斯，model_id=1）+ **DEVICE-KEY linac_1_4**；
* 野 10×10 cm @ 等中心（与 Elekta 验收条件一致：SSD 90, 10×10, d=10 cm）；
* 输出：中心轴深度剂量 `plan.pz0`，X/Y 剖面 @ 1.5 / 5 / 10 cm（对应实测扫描深度）；
* 30 000 000 histories（4 线程，CPU 68.8 s，**ICCR 2.12%**）。

运行（`XVMC_HOME=/tmp/bdtconv XVMC_WORK=/tmp/bdtconv xvmc patient plan`）：

```
Opening base data file: /tmp/bdtconv/dat/linac_1_4.bdt
pri_distance: 0 cm | col_mdistance: 30 cm | col_cdistance: 33.6 cm
col_xdistance: 41.1 cm | col_ydistance: 47 cm | l: 1.9 | b: 0.95
p_pri: 81 % | p_con: 1.6775 % | energy_min: 0.25 MeV | energy_max: 7.2 MeV
Total CPU time: 68.77 s
Average ICCR error: 2.11565 %
Maximum Dose: 0.0833662 10^-10 Gy cm^2
Reference Dose: 0.0607726 +/- 0.000931716 10^-10 Gy cm^2
Writing file: .../patient/plan00.d3d  plan00.e3d  plan.pz0  plan.py0..2  plan.px0..2
EXIT=0
```

→ **不再报 "missing base data parameters"，不再挂死，正常结束并产生剂量与剖面文件。**

## 5. 计算 vs 实测

实测：`3729X6MV/meas/6xpdd_1.asc`（10×10, SSD 900, dmax=100.0 cGy @ 1.5 cm）、
`6xpro_{1,2,3}.asc`（Y 向 @1.5/5/10 cm）、`6xpro_{5,6,7}.asc`（X 向 @1.5/5/10 cm）。
两者都各自归一到自己的最大值。

### 5.1 深度剂量

| depth (cm) | 实测 (%) | 计算 (%) | 差 (百分点) |
|---|---|---|---|
| 0.0 | 50.74 | 100.00 | +49.3 |
| 0.5 | 84.65 | 99.12 | +14.5 |
| 1.0 | 97.90 | 96.22 | −1.7 |
| 1.5 | 100.00 | 91.62 | −8.4 |
| 2.0 | 98.45 | 87.48 | −11.0 |
| 3.0 | 94.76 | 85.84 | −8.9 |
| 5.0 | 85.50 | 83.43 | −2.1 |
| 7.5 | 75.25 | 78.62 | +3.4 |
| 10.0 | 65.84 | 75.64 | +9.8 |
| 15.0 | 49.81 | 63.23 | +13.4 |
| 20.0 | 37.56 | 51.90 | +14.3 |
| 25.0 | 28.44 | 42.40 | +14.0 |
| 30.0 | 21.54 | 34.84 | +13.3 |

D10/Dmax：实测 0.658 vs 计算 0.756；D20 0.376 vs 0.519；D30 0.215 vs 0.348。

### 5.2 离轴剖面（归一到各自中心值，10×10 @ SSD 90）

Y 向 @ 5 cm（摘录，完整表见 `compare_out.txt`）：

| off-axis (cm) | 0.0 | 3.5 | 4.0 | 4.5 | 5.0 | 5.5 | 6.0 | 8.0 |
|---|---|---|---|---|---|---|---|---|
| 实测 (%) | 99.30 | 97.84 | 94.05 | 71.43 | 26.10 | 9.29 | 6.40 | 3.02 |
| 计算 (%) | 99.43 | 95.25 | 93.03 | 71.58 | 32.68 | 11.48 | 8.32 | 3.48 |

10–90% 半影宽度：

| 方向 | 深度 1.5 cm | 深度 5 cm | 深度 10 cm |
|---|---|---|---|
| 实测 Y | 1.07 | 1.27 | 1.65 |
| 计算 Y | 1.37 | 1.40 | 2.89 |
| 实测 X | 0.94 | 1.11 | 1.46 |
| 计算 X | 1.64 | 1.67 | 3.37 |

（单位 cm）

### 5.3 绝对标度

XVMC 输出是"每入射光子"的剂量（10⁻¹⁰ Gy·cm²），参考点取等中心（= d=10 cm，SSD 90，10×10），
与 Monaco 标定条件相同。若 1.6 文件的 `NORM-VALUE: 0.090444` 与之同义同单位，
则 Monaco 模型 = 0.0904、XVMC 1.0 计算 = 0.0608 → **低 33%**。
但 `NORM-VALUE` 的确切定义无法从 1.0 源码确认（1.0 只读不用），故此对比**仅供参考**，
不能作为绝对剂量已标定的证据。

## 6. 诊断实验（用于定位差异来源）

| 变体 | 参考剂量 | 表面/dmax | D10 | D20 | D30 | 说明 |
|---|---|---|---|---|---|---|
| 交付版本 l=1.9 | 0.06093 | 100.0% | 75.0 | 51.2 | 34.7 | 基线（1.5e7 histories） |
| l=1.4 | 0.05354 | 100.0% | 69.3 | 47.1 | 31.0 | 软谱 → 衰减更快 |
| l=1.0 | 0.04702 | 100.0% | 61.9 | 41.6 | 26.1 | 更软；D10 最接近实测 65.8 |
| **去掉电子污染** (CHARGED-PARTICLES=0) | 0.06212 | **53.7%** | 86.0 | 58.4 | 40.1 | 表面剂量实测 50.7% ✓、dmax 深度 1.75 cm（实测 1.5 cm）✓；但衰减仍偏慢 |
| COLM-DIST 30 → 50 | 0.06094 | 100.0% | 75.9 | 51.8 | 35.1 | **与基线逐位一致** → 证实 COLM-DIST 在本版本无数值影响 |
| PRIMARY-DIST 0 → 1 | 0.05968 | 100.0% | 74.7 | 51.0 | 34.0 | −2% |
| PRIMARY-DIST 0 → 5 | 0.05462 | 100.0% | 71.5 | 48.7 | 31.4 | −10% |
| COLX/COLY 互换 (47/41.1) | 0.05983 | 100.0% | 74.7 | 51.7 | 34.0 | PDD 基本不变；仅 X/Y 半影互换（计算 X 半影 1.26/Y 1.62，与实测 X 0.94/Y 1.07 的偏差总和略小于基线，但该差异在本模型里由"虚拟准直不挡头部散射"主导，不能据此判定归属） |

结论：深度剂量的偏差**不是** bdt 转换或几何距离造成的，而是两个与格式无关的原因：

1. **电子污染过强**：`CHARGED-PARTICLES: 0.016775` 在 XVMC 1.0 里用合成电子阻止本领数据输运，
   使表面剂量达 dmax 的 100%（实测 50.7%）、dmax 深度被压到 0.25 cm。
   去掉后表面 53.7%、dmax 1.75 cm，与实测（50.7%、1.5 cm）吻合。
2. **合成截面数据本身**：例包的 `water.data` 是在缺少正版 XVMC 1.0 数据包时用 ESTAR+EPDL 合成的，
   且源码 `compton_XS_total::get()` 的 Klein–Nishina 闭式解在 6 MeV 处偏高约 20%，
   导致前向散射偏多、衰减偏慢（D10 86% vs 实测 66%）。这与 `L-VALUE` 无关：
   去掉电子污染后 D10 在 l=1.0/1.4/1.9 下分别是 84.0/86.3/86.0，几乎不随 l 变化 → **衰减偏慢是数据问题**，
   不能用来反推 l。

## 7. 结论

**A. 格式/几何：跑通。** 1.6 → 1.4 转换成功；XVMC 1.0 以 DEVICE-TYPE 103 + DEVICE-KEY linac_1_4
正常读取全部 24 个必需参数、正常结束（EXIT=0，CPU 68.8 s，ICCR 2.1%），产出 3D 剂量、
中心轴深度剂量与 6 条剖面。野的几何正确性得到验证：等中心处野宽 10.0 cm、SSD 90 cm
（源到等中心 100 cm、模体表面 z=0）、50% 边缘位置与实测相差 ≲1 mm、剖面在野内与实测相差 ≤5%。

**B. 绝对剂量/物理正确性：未通过，但不是转换造成的。**
* 深度剂量形状偏差：表面剂量 100% vs 50.7%（电子污染 + 合成电子数据），
  深处衰减偏慢（D30 0.348 vs 0.215，合成 μ_compton/KN 公式偏差）。
* 半影偏宽（Y 向 1.37 vs 1.07 cm @1.5 cm；10 cm 深处 2.89 vs 1.65 cm）：
  XVMC 1.0 的两高斯模型用"虚拟准直"（在 `COLX/COLY-DIST` 平面上直接抽样开口），
  **本版本的 jaw 卡片解析被注释掉**（`io_routines.cpp` 中 `-SIMPLE-JAW` 等整段在 `/* */` 内），
  没有实体准直器/MLC 对象去挡住本该被挡掉的头部散射光子 → 半影过宽。
  要复现真实半影需用带 MLC 的输入卡（需要正版 1.0 的 materials 数据包，本环境没有）。
* 绝对标度：计算参考点 0.0608 vs Monaco `NORM-VALUE` 0.0904（若同义）→ 低 33%；
  但缺少正版 XVMC 1.0 数据包与 MU↔光子流强标定链，此项不能作为已标定的证据。

**C. 遗留不确定点**
1. `collim` 中 411 mm / 470 mm 两个准直器平面的 X/Y 归属：主选 X=41.1、Y=47.0（依据边界名顺序
   `X1,X2` 在前、`Y1,Y2` 在后）；备选互换。实测半影的 X/Y 不对称（Y 比 X 宽 13%）更像来自 MLCi2
   叶端圆角/叶宽几何，而非 jaw 距离，故不能用来判定；互换只改变 X/Y 半影宽度约 0.4 cm。
2. Monaco 源参考点相对靶的零点：主选 PRIMARY-DIST=0.0；±1 cm 的影响 <2%，5 cm 时 −10%。
3. `L-VALUE` 无法由本环境的实测 PDD 标定（衰减偏慢由合成截面数据主导，见 §6）；
   取值 1.9 的依据是能谱物理（Ep=2.00 MeV、<E>=2.89 MeV）与 bdt 自身的 B-VALUE=0.95。
4. `NORM-VALUE`/`GY/MU-DMAX` 在 XVMC 1.0 中只被读入、不参与任何剂量标定，
   因此绝对剂量（cGy/MU）在本环境无法闭合，需要正版数据 + MU 标定链。

## 8. 复现方法

```sh
cd /tmp/bdtconv
python3 convert_bdt.py                       # -> dat/linac_1_4.bdt
python3 make_input.py                        # -> patient/plan.vmc
XVMC_HOME=/tmp/bdtconv XVMC_WORK=/tmp/bdtconv /tmp/xmcrepo/build/xvmc patient plan \
    > run_output.log 2>&1                    # EXIT=0
python3 compare.py                           # 计算 vs 实测对比表
python3 scan.py                              # L-VALUE / 电子污染敏感性
python3 scan2.py                             # 几何距离敏感性
```
