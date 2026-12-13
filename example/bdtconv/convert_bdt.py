#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_bdt.py -- Elekta Synergy MLCi2 "3729X6MV" base data:
                  Monaco/Elekta bdt v1.6  ->  XVMC 1.0 bdt v1.4

背景
----
/tmp/xmcrepo 是 Matthias Fippel 的 XVMC 1.0 源码。其束模型解析器
(p_beam_2gauss_mono.cpp::get_base_data) 只接受
    BASE-DATA-FILE-VERSION: 1.4
并且要求下面这些字段(1.6 的 Monaco 格式里没有):
    PRIMARY-DIST, COLM-DIST, COLC-DIST, COLX-DIST, COLY-DIST, L-VALUE

1.6 文件 (Elekta Monaco 光子 MC 包, 与 3729X6MV 的 XVMC/linac.bdt 完全一致)
把"机器几何"放在同级的 collim / mlc / parm 文件里, 所以这几个距离要从
those files 反推。

本脚本:
  1) 读取 3729X6MV/XVMC/linac.bdt (v1.6)
  2) 逐行保留全部原有参数 (XVMC 1.0 解析器忽略不认识的 keyword)
  3) 版本行改成 1.4
  4) 补齐 6 个缺失字段 (取值与依据见下方 DEFAULT_FIELDS 字典的注释)
  5) 输出 XVMC 1.0 可读的 1.4 文件

用法
----
    python3 convert_bdt.py                       # 默认输出 dat/linac_1_4.bdt
    python3 convert_bdt.py --l-value 1.7         # 覆盖谱指数 (敏感性扫描)
    python3 convert_bdt.py --out /tmp/x.bdt --src /path/to/linac.bdt
"""

import argparse
import os
import re

# ---------------------------------------------------------------------------
# 机器几何 (来源: 3729X6MV/ 目录下的 collim / mlc / parm / op)
#
#  collim 文件 (Elekta Monaco collimator 描述) 里的关键行:
#      line 12 : "ELEKTAMLCi2"  -> MLC 型号 (Varian MLCi2, 5 mm 叶宽)
#      line 13 : 336.0         -> 源到 MLC (cookie cutter) 平面的距离 [mm]
#      line 21 : 411.000000    -> 源到 X 准直器 (jaw) 平面的距离 [mm]
#      line 24 : 470.000000    -> 源到 Y 准直器 (jaw) 平面的距离 [mm]
#      line 27-36: 轴/边界命名 "X","Y","X1","X2","Y2","Y1" 以及每个准直器
#                   对象的边界 "X1","X2" (411 mm 对象) / "Y1","Y2" (470 mm 对象)
#  mlc 文件: line2 = 1000.00 (SAD) , 5.00 (叶宽 mm), 400.00/325.00 (最大野)
#  parm 文件: 1000.0 = SAD [mm], 100.0 = SSD [cm], 400.0 = 最大野 [mm]
#  op  文件: 1000.000000 (SAD), 100.000000 (SSD), 0.813000 (cGy/MU @ 10x10,SSD90,d10)
#  => SAD = 1000 mm 与 XVMC 1.0 的 iso_distance 默认 100 cm 一致, 不用改。
#
#  换算: mm -> cm, 除以 10。XVMC 1.0 里这些距离都是"从源 z=0 起算" (cm)。
# ---------------------------------------------------------------------------

DEFAULT_FIELDS = {
    # ---- 源到靶 (primary focal spot) -------------------------------------
    # XVMC 1.0: p_beam_2gauss_mono.h 注释 "pri_distance: distance from z=0 to
    # primary source (cm)"。
    # 1.6 文件里 Monaco 用 SCATTER-DIST=11.9 cm 表示"源到平铺过滤器/头部散射面"
    # 的距离; 靶必然在它上游。Monaco 的源参考点就是靶 (collim 文件里其余几何
    # 距离也都是从靶算起), 因此 PRIMARY-DIST = 0.0 cm。
    # 备选: 若认为 Monaco 的源参考点在靶上游 1 cm, 则取 1.0 cm (影响 <1%)。
    "PRIMARY-DIST": 0.0,

    # ---- MC 传输起始面 (starting plane of MC transport) -------------------
    # p_beam_model.h: "col_mdistance: distance from origin to above the MLC or
    # other modifier (starting plane of MC transport)".
    # 必须 > sct_distance(11.9) 与 CHARGED-DIST(15.7), 否则反投影系数变负;
    # 取 30.0 cm: 位于 MLC(33.6) 上游 -> 符合 "above the MLC"。
    # 备选: 50.0 cm (XVMC 1.0 源码默认值)。本版本没有实体准直器对象, 两者
    #       对剂量分布无数值差别 (见 validation.md)。
    "COLM-DIST": 30.0,

    # ---- 源到 MLC (cookie cutter) 平面 ------------------------------------
    # collim 文件 line 13: 336.0 mm  (ELEKTAMLCi2)
    "COLC-DIST": 33.6,

    # ---- 源到 X 准直器下平面 ----------------------------------------------
    # collim 文件 line 21: 411.0 mm, 边界名 X1/X2
    "COLX-DIST": 41.1,

    # ---- 源到 Y 准直器下平面 ----------------------------------------------
    # collim 文件 line 24: 470.0 mm, 边界名 Y1/Y2
    "COLY-DIST": 47.0,

    # ---- 能谱指数 l (p(E) = E^l * exp(-bE)) --------------------------------
    # XVMC 1.0: p_beam_2gauss_poly.h -> Ep = l/b, <E> = (l+1)/b,
    #           采样区间 [ENERGY-MIN, ENERGY-MAX] = [0.25, 7.2] MeV。
    # b 直接取 1.6 文件里的 B-VALUE = 0.95 (同名同义)。
    # 取 l = 1.9 => Ep = 1.9/0.95 = 2.00 MeV,
    #              截断后平均能量 = 2.89 MeV (数值积分, 见 validation.md)
    # -> 满足 "6 MV 最可几 ~2 MeV、平均 2.5-3 MeV"。
    # 备选: l = 1.6 (Ep=1.68, <E>=2.63) 或 l = 2.0 (Ep=2.11, <E>=2.98)。
    "L-VALUE": 1.9,
}

KEY_RE = re.compile(r"^([A-Z0-9/\-]+):")


def parse_bdt(path):
    """把 bdt 拆成 (header_lines, [ (keyword, value_str) ... ])"""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read().splitlines()

    header = []
    params = []
    in_params = False
    for line in raw:
        s = line.strip()
        if not s:
            continue
        if s.upper().startswith("BASE-DATA-FILE-VERSION"):
            header.append(s)
            continue
        if s.upper().startswith("BEGIN-PARAMETERS"):
            in_params = True
            continue
        if s.upper().startswith("END-PARAMETERS"):
            in_params = False
            continue
        m = KEY_RE.match(s)
        if in_params and m:
            params.append((m.group(1), s[m.end():].strip()))
        else:
            # 非参数行 (记录头 "000010bd", "BASE-DATA-ENTRY" ...)
            header.append(s)
    return header, params


def build(src, out, overrides=None):
    header, params = parse_bdt(src)
    fields = dict(DEFAULT_FIELDS)
    if overrides:
        fields.update(overrides)

    existing = {kw for kw, _ in params}

    out_lines = []
    # 版本行强制改成 1.4
    ver = None
    for h in header:
        if h.upper().startswith("BASE-DATA-FILE-VERSION"):
            ver = "BASE-DATA-FILE-VERSION:    1.4"
    out_lines.append(ver if ver else "BASE-DATA-FILE-VERSION:    1.4")
    for h in header:
        if not h.upper().startswith("BASE-DATA-FILE-VERSION"):
            out_lines.append(h)
    out_lines.append("    BEGIN-PARAMETERS")

    for kw, val in params:
        out_lines.append("    %-22s %s" % (kw + ":", val))

    # 补齐缺失字段 (插在 NORM-VALUE 之前; 解析器对顺序不敏感)
    fill_order = ["PRIMARY-DIST", "COLM-DIST", "COLC-DIST",
                  "COLX-DIST", "COLY-DIST", "L-VALUE"]
    inserted = []
    for kw in fill_order:
        if kw in existing:
            continue
        inserted.append((kw, fields[kw]))

    if inserted:
        new_lines = []
        done = False
        for line in out_lines:
            if (not done) and line.strip().startswith("NORM-VALUE"):
                for kw, val in inserted:
                    new_lines.append("    %-22s %s" % (kw + ":", val))
                done = True
            new_lines.append(line)
        out_lines = new_lines

    out_lines.append("    END-PARAMETERS")

    d = os.path.dirname(os.path.abspath(out))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out_lines) + "\n")

    return inserted, fields


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="bdt 1.6 -> 1.4 converter")
    ap.add_argument("--src", default="/sessions/friendly-fervent-crayefd28f/mnt/"
                                     "xmc_xvmc_vmc/3729X6MV/XVMC/linac.bdt",
                    help="1.6 源文件 (只读)")
    ap.add_argument("--out", default=os.path.join(here, "dat", "linac_1_4.bdt"),
                    help="1.4 输出文件")
    ap.add_argument("--l-value", type=float, default=None, help="覆盖 L-VALUE")
    ap.add_argument("--primary-dist", type=float, default=None)
    ap.add_argument("--colm-dist", type=float, default=None)
    ap.add_argument("--colc-dist", type=float, default=None)
    ap.add_argument("--colx-dist", type=float, default=None)
    ap.add_argument("--coly-dist", type=float, default=None)
    args = ap.parse_args()

    ov = {}
    for name in ("l_value", "primary_dist", "colm_dist",
                 "colc_dist", "colx_dist", "coly_dist"):
        v = getattr(args, name)
        if v is not None:
            ov[name.replace("_", "-").upper()] = v

    inserted, _fields = build(args.src, args.out, ov)
    print("source : %s" % args.src)
    print("output : %s" % args.out)
    print("filled fields:")
    for kw, val in inserted:
        print("   %-14s = %s" % (kw, val))


if __name__ == "__main__":
    main()
