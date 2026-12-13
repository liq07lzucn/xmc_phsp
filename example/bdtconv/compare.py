#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare the XVMC 1.0 calculation (converted 3729X6MV bdt) with the
Elekta RFA300 measurements in 3729X6MV/meas.

  * PDD   : measured 6xpdd_1.asc (10x10 cm, SSD 900)  vs  plan.pz0
  * prof : measured 6xpro_{1,2,3}.asc (Y) / {5,6,7}.asc (X)
           vs plan.py0..2 / plan.px0..2

Units: XVMC writes 10^-10 Gy cm^2 per incident photon, the chamber data are
cGy (absolute, 100 MU equivalent). Only *shapes* are comparable, see
validation.md.
"""
import os, sys

MEAS = "/sessions/friendly-fervent-crayefd28f/mnt/xmc_xvmc_vmc/3729X6MV/meas"
WORK = "/tmp/bdtconv/patient"


def load_asc(fn):
    pts = []
    for line in open(fn, errors="replace"):
        if line.startswith("="):
            p = line.split()
            pts.append((float(p[1]), float(p[2]), float(p[3]), float(p[4])))
    return pts


def load_xvmc_profile(fn):
    z, d = [], []
    for line in open(fn):
        if line.startswith("#") or not line.strip():
            continue
        p = line.split()
        z.append(float(p[0])); d.append(float(p[1]))
    return z, d


def interp(x, xs, ys):
    """linear interpolation, ys at xs"""
    import bisect
    if xs[0] > xs[-1]:
        xs = xs[::-1]; ys = ys[::-1]
    i = bisect.bisect_left(xs, x)
    if i <= 0: return ys[0]
    if i >= len(xs): return ys[-1]
    x0, x1 = xs[i-1], xs[i]
    if x1 == x0: return ys[i]
    t = (x - x0) / (x1 - x0)
    return ys[i-1] + t * (ys[i] - ys[i-1])


def pdd_measured():
    pts = load_asc(os.path.join(MEAS, "6xpdd_1.asc"))
    # BDS convention for this scanner: z (mm) increases with depth, surface at
    # z = 0  (dmax found at z = 15 mm).  Convert mm -> cm.
    d = sorted([(p[2] / 10.0, p[3]) for p in pts])
    xs = [a for a, _ in d]; ys = [b for _, b in d]
    return xs, ys


def pdd_calc():
    z, dose = load_xvmc_profile(os.path.join(WORK, "plan.pz0"))
    return z, dose


def prof_measured(fn, axis):
    pts = load_asc(os.path.join(MEAS, fn))
    # axis 'y' -> scan coordinate is y (index 1); 'x' -> index 0
    idx = 1 if axis == "y" else 0
    p = sorted([(q[idx] / 10.0, q[3]) for q in pts])   # mm -> cm
    return [a for a, _ in p], [b for _, b in p]


def prof_calc(fn, centre=15.0):
    z, dose = load_xvmc_profile(os.path.join(WORK, fn))
    return [a - centre for a in z], dose


def penumbra(xs, ys, axis_sign=1):
    """10-90% width (cm) of the positive-x edge; returns None if not found"""
    ymax = max(ys)
    y10 = ymax * 0.10; y90 = ymax * 0.90
    # walk from the far edge inwards
    order = range(len(xs) - 1, -1, -1) if axis_sign > 0 else range(len(xs))
    prev = None
    for i in order:
        if prev is not None:
            a, b = ys[i], ys[prev]
            if (a - y10) * (b - y10) <= 0 and a != b:
                t = (y10 - a) / (b - a)
                x10 = xs[i] + t * (xs[prev] - xs[i])
                break
        prev = i
    else:
        return None, None
    prev = None
    for i in order:
        if prev is not None:
            a, b = ys[i], ys[prev]
            if (a - y90) * (b - y90) <= 0 and a != b:
                t = (y90 - a) / (b - a)
                x90 = xs[i] + t * (xs[prev] - xs[i])
                break
        prev = i
    else:
        return None, None
    return abs(x90 - x10), (x10, x90)


def main():
    print("=" * 78)
    print("1) DEPTH DOSE  (10x10 cm, SSD 900 mm)")
    print("=" * 78)
    mx, my = pdd_measured()
    cx, cy = pdd_calc()
    # normalise each to its own maximum
    mmax = max(my); cmax = max(cy)
    print("   measured: max=%.4f cGy at depth %.2f cm" % (mmax, mx[my.index(mmax)]))
    print("   calc    : max=%.5f (1e-10 Gy cm^2) at depth %.2f cm" % (cmax, cx[cy.index(cmax)]))
    print()
    print("   depth[cm]  measured[%]  calc[%]   diff[%]   (rel.diff vs measured)")
    hdr = "%9s %12s %10s %10s %10s"
    print(hdr % ("depth", "meas", "calc", "diff", "rel.diff%"))
    rows = []
    for d in [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 7.5, 10.0, 15.0, 20.0, 25.0, 30.0]:
        mv = interp(d, mx, my) / mmax * 100.0
        cv = interp(d, cx, cy) / cmax * 100.0
        diff = cv - mv
        rel = diff / mv * 100.0 if mv else float('nan')
        rows.append((d, mv, cv, diff, rel))
        print(hdr % ("%.1f" % d, "%.2f" % mv, "%.2f" % cv, "%+.2f" % diff, "%+.1f" % rel))
    # D10 / Dmax style ratios
    for dd in (10.0, 20.0, 30.0):
        print("   D%.0f/Dmax : measured %.3f   calc %.3f" %
              (dd, interp(dd, mx, my) / mmax, interp(dd, cx, cy) / cmax))

    print()
    print("=" * 78)
    print("2) CROSS PROFILES  (10x10 cm, SSD 900 mm)")
    print("=" * 78)
    pairs = [("Y", "6xpro_1.asc", "plan.py0", 1.5),
             ("Y", "6xpro_2.asc", "plan.py1", 5.0),
             ("Y", "6xpro_3.asc", "plan.py2", 10.0),
             ("X", "6xpro_5.asc", "plan.px0", 1.5),
             ("X", "6xpro_6.asc", "plan.px1", 5.0),
             ("X", "6xpro_7.asc", "plan.px2", 10.0)]
    print("%4s %8s %10s %10s %10s %10s" %
          ("dir", "depth", "offaxis", "meas%", "calc%", "diff%"))
    for direction, mfn, cfn, depth in pairs:
        mx_, my_ = prof_measured(mfn, direction.lower())
        cx_, cy_ = prof_calc(cfn)
        mm = max(my_); cm = max(cy_)
        for off in (0.0, 2.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 8.0):
            mv = interp(off, mx_, my_) / mm * 100.0
            cv = interp(off, cx_, cy_) / cm * 100.0
            print("%4s %8.1f %10.1f %10.2f %10.2f %10.2f" %
                  (direction, depth, off, mv, cv, cv - mv))
        pw_m = penumbra(mx_, my_)[0]
        pw_c = penumbra(cx_, cy_)[0]
        print("     -> 10-90%% penumbra (positive edge): measured %s cm, calc %s cm" %
              ("%.2f" % pw_m if pw_m else "n/a", "%.2f" % pw_c if pw_c else "n/a"))
        print()


if __name__ == "__main__":
    main()
