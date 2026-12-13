#!/usr/bin/env python3
"""
Generate the XVMC 1.0 runtime data files needed by the 1.0 source tree:

    dat/water.data     photon + electron transport table for water
    dat/compton.data   differential (scattered energy) Klein-Nishina table
    dat/pair.data      differential pair production table (equal energy split)
    dat/tot_pair.data  total pair production cross section for water

The data package shipped with the *newer* XVMC (dat/media.data, dat/element.data, ...)
does NOT contain these 1.0 files, so they are synthesised here from public data:

  * electron stopping powers  : ESTAR (NIST)      -> tools/esp.csv
  * photoelectric / pair mu   : EPDL based        -> tools/fcs.csv
  * Compton                    : exact Klein-Nishina (integrated numerically here)

Run:  python3 tools/gen_dat.py [output_dir]
"""

import math
import os
import sys
import csv

# ---------------------------------------------------------------- constants
R_E = 2.8179403262e-13          # classical electron radius [cm]
MC2 = 0.5110034                # electron rest mass energy [MeV]
NA = 6.02214076e23             # Avogadro
Z_W, A_W = 8.0, 18.01528       # water (effective Z, A)
ELE_PER_G = 3.3427e23          # electrons per gram of water  [1/g]
HBARC = 0.19732698             # hbar*c [MeV*fm]

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- helpers
def logspace(a, b, n):
    return [a * (b / a) ** (i / float(n - 1)) for i in range(n)]


def read_esp(path):
    """ESTAR table: E [MeV] -> (S_col, S_rad) in MeV*cm^2/g"""
    rows = []
    for r in csv.DictReader(open(path)):
        rows.append((float(r['E_MeV']),
                     float(r['S_col_MeV_per_cm']),
                     float(r['S_rad_MeV_per_cm'])))
    rows.sort()
    return rows


def read_fcs(path):
    """EPDL based: E [MeV] -> (photoelectric, compton, pair_triplet) in cm^2/g"""
    rows = []
    for r in csv.DictReader(open(path)):
        rows.append((float(r['E']),
                     float(r['photoelectric']),
                     float(r['compton']),
                     float(r['pair_triplet'])))
    rows.sort()
    return rows


def interp_log(xs, ys, x):
    """log-log interpolation (values > 0), linear otherwise"""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    x0, x1 = xs[lo], xs[hi]
    y0, y1 = ys[lo], ys[hi]
    if y0 > 0 and y1 > 0:
        t = math.log(x / x0) / math.log(x1 / x0)
        return y0 * (y1 / y0) ** t
    t = (x - x0) / (x1 - x0)
    return y0 + t * (y1 - y0)


def kn_dsigma_du(E, u):
    """exact Klein-Nishina differential cross section d(sigma)/du,
    u = E'/E, per electron [cm^2]  (Thomson limit: sigma -> sigma_T)"""
    alpha = E / MC2
    if u <= 0 or u >= 1:
        return 0.0
    c = 1.0 - (1.0 - u) / (alpha * u)
    c = max(-1.0, min(1.0, c))
    tt = 1.0 / u                       # = 1 + alpha(1-cos)
    bracket = tt * tt + 2.0 * tt + 1.0 / (1.0 + alpha) ** 2
    dsdo = (R_E ** 2 / 8.0) * (1.0 + c * c) * bracket
    # dOmega = 2 pi d(cos),  du/dcos = alpha u^2
    return dsdo * 2.0 * math.pi * alpha * u * u


def mu_en_compton(E):
    """Compton energy absorption coefficient of water [cm^2/g]"""
    u_min = 1.0 / (1.0 + 2.0 * E / MC2)
    n = 4000
    du = (1.0 - u_min) / n
    s = 0.0
    for i in range(n + 1):
        u = u_min + i * du
        s += (1.0 - u) * kn_dsigma_du(E, u) * du
    return s * ELE_PER_G


def scattering_power(E):
    """Bethe scattering power of water  X = <theta^2>/(2x)  [1/cm]
    (unscreened Bethe expression; XVMC caps the electron step by the
     energy-loss criterion anyway, so this column is not critical)"""
    p2 = E * (E + 2.0 * MC2)
    beta2 = p2 / (p2 + MC2 * MC2)
    if beta2 <= 0.0:
        return 10.0
    p = math.sqrt(p2)
    arg = 2.0 * p * p / HBARC
    log_arg = math.log(arg) if arg > 1.0 else 0.01
    pref = 0.5 * math.pi * (Z_W + 1.0) * (Z_W / A_W) * R_E ** 2 * NA
    X = pref * (MC2 ** 2) / (p2 * beta2) * log_arg
    return min(max(X, 1e-4), 10.0)


# ---------------------------------------------------------------- main
def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'dat')
    out_dir = os.path.abspath(out_dir)
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    esp = read_esp(os.path.join(HERE, 'esp.csv'))
    fcs = read_fcs(os.path.join(HERE, 'fcs.csv'))
    e_esp = [r[0] for r in esp]
    s_col_tab = [r[1] for r in esp]
    s_rad_tab = [r[2] for r in esp]
    e_fcs = [r[0] for r in fcs]
    mu_pe_tab = [r[1] for r in fcs]
    mu_cp_tab = [r[2] for r in fcs]
    mu_pr_tab = [r[3] for r in fcs]

    # ---------------- water.data -------------------------------------
    # one table read by BOTH photon_data_inp and electron_data_inp
    #  photon columns : E, mu_phot, -, mu_comp, mu_pair, mu_tot, mu_en, -, -, -, -, -, -
    #  electron columns: E, -, -, -, -, -, -, s_col, s_rad, s_tot, s_scat, s_air, s_photo
    #  file units: energy [MeV], mu [m^2/kg], s [MeV*m^2/kg], s_scat [0.1/cm]
    energies = logspace(0.01, 25.0, 401)

    lines = [str(len(energies))]
    for E in energies:
        s_col = interp_log(e_esp, s_col_tab, E)          # MeV cm^2/g
        s_rad = interp_log(e_esp, s_rad_tab, E)          # MeV cm^2/g
        mu_pe = interp_log(e_fcs, mu_pe_tab, E)          # cm^2/g
        mu_cp = interp_log(e_fcs, mu_cp_tab, E)          # cm^2/g
        mu_pr = interp_log(e_fcs, mu_pr_tab, E)          # cm^2/g
        mu_en = mu_pe + mu_en_compton(E)                 # cm^2/g
        X = scattering_power(E)                          # 1/cm

        vals = [
            E,                       # 1  energy (both)
            mu_pe / 10.0,            # 2  mu_phot          [m^2/kg]
            0.0,                     # 3  (Rayleigh, unused)
            mu_cp / 10.0,            # 4  mu_comp  (unused: code computes KN itself)
            mu_pr / 10.0,            # 5  mu_pair  (unused: code reads tot_pair.data)
            (mu_pe + mu_cp + mu_pr) / 10.0,   # 6 mu_tot (unused)
            mu_en / 10.0,            # 7  mu_en           [m^2/kg]
            s_col / 10.0,            # 8  s_col           [MeV m^2/kg]
            s_rad / 10.0,            # 9  s_rad           [MeV m^2/kg]
            (s_col + s_rad) / 10.0,  # 10 s_tot  (unused)
            X / 10.0,                # 11 s_scat          [0.1/cm]
            1.006 * s_col / 10.0,    # 12 s_air  (ratio s_air/s_water = 1.006)
            1.000 * s_col / 10.0,    # 13 s_photo (ratio s_film/s_water = 1.0)
        ]
        lines.append(','.join('%.8g' % v for v in vals))
    with open(os.path.join(out_dir, 'water.data'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print('water.data    : %d energy points, %.3f - %.3f MeV' %
          (len(energies), energies[0], energies[-1]))

    # ---------------- compton.data -----------------------------------
    # x = ln(E'/k_min)/ln(E/k_min) at uniform quantiles of the scattered-energy CDF
    e_min, e_max = 0.05, 10.0
    ne_in, n_bin = 120, 120
    e_tab = logspace(e_min, e_max, ne_in)
    out = []
    for E in e_tab:
        u_min = 1.0 / (1.0 + 2.0 * E / MC2)
        n = 2000
        du = (1.0 - u_min) / n
        ug = [u_min + i * du for i in range(n + 1)]
        pdf = [kn_dsigma_du(E, u) for u in ug]
        cdf = []
        acc = 0.0
        for i in range(n + 1):
            if i > 0:
                acc += 0.5 * (pdf[i - 1] + pdf[i]) * du
            cdf.append(acc)
        total = cdf[-1]
        for j in range(n_bin):
            q = j / float(n_bin - 1)
            u = ug[-1]
            for i in range(1, n + 1):
                if cdf[i] >= q * total:
                    den = cdf[i] - cdf[i - 1]
                    f = 0.0 if den <= 0 else (q * total - cdf[i - 1]) / den
                    u = ug[i - 1] + f * du
                    break
            x = math.log(u / u_min) / math.log(1.0 / u_min)
            out.append(min(max(x, 0.0), 1.0))
    with open(os.path.join(out_dir, 'compton.data'), 'w') as f:
        f.write('%.6g %.6g %d %d\n' % (e_min, e_max, ne_in, n_bin))
        for i in range(0, len(out), 10):
            f.write(' '.join('%.8g' % v for v in out[i:i + 10]) + '\n')
    print('compton.data  : %d x %d table (%.3f - %.3f MeV)' % (ne_in, n_bin, e_min, e_max))

    # ---------------- pair.data --------------------------------------
    # equal energy split of the pair, constant CDF -> the code interpolates x=0.5
    e_min, e_max = 1.022, 25.0
    ne_in, n_bin = 40, 20
    with open(os.path.join(out_dir, 'pair.data'), 'w') as f:
        f.write('%.6g %.6g %d %d\n' % (e_min, e_max, ne_in, n_bin))
        for i in range(ne_in):
            f.write(' '.join('%.6g' % 0.5 for _ in range(n_bin)) + '\n')
            f.write(' '.join('%.6g' % 1.0 for _ in range(n_bin)) + '\n')
    print('pair.data     : %d x %d table (equal split)' % (ne_in, n_bin))

    # ---------------- tot_pair.data ----------------------------------
    e_tab = logspace(1.022, 25.0, 200)
    vals = []
    for E in e_tab:
        if E <= 1.022:
            vals.append(0.0)
        else:
            vals.append(interp_log(e_fcs, mu_pr_tab, E))
    with open(os.path.join(out_dir, 'tot_pair.data'), 'w') as f:
        f.write('%d %.6g %.6g\n' % (len(e_tab), e_tab[0], e_tab[-1]))
        for i in range(0, len(vals), 8):
            f.write(' '.join('%.8g' % v for v in vals[i:i + 8]) + '\n')
    print('tot_pair.data : %d points (%.4f - %.4f MeV), mu_pair(6 MeV) = %.5f cm2/g' %
          (len(e_tab), e_tab[0], e_tab[-1], interp_log(e_fcs, mu_pr_tab, 6.0)))


if __name__ == '__main__':
    main()
