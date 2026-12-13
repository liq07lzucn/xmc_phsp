#!/usr/bin/env python3
"""Generate the XVMC 1.0 card-format input for the 3729X6MV (6 MV) test case.

Geometry (mirrors the Elekta commissioning conditions):
  * 10 x 10 cm field at iso-center
  * SSD 90 cm  -> phantom surface at z = 0, iso-center at z = 10 cm
                 (source is at z = iso_z - SAD = 10 - 100 = -90 cm)
  * water phantom 30 x 30 x 30 cm, 0.5 cm voxels
  * central axis depth dose (z profile) + X/Y profiles at 1.5, 5 and 10 cm depth
  (depths match the Elekta RFA300 scans in 3729X6MV/meas)
"""
def card(kind, name, values=None):
    assert len(name) <= 15, name
    field = name.ljust(15) + '|'
    line = kind + field
    if values is not None:
        line += ' ' + ' '.join(str(v) for v in values)
    assert len(line) <= 256
    return line

def block(name): return card('*', name)
def key(name, *values): return card('-', name, values)

L = []
L.append(block('PHANTOM'))
L.append(key('VOXELSIZE', 0.5, 0.5, 0.5))
L.append(key('DIMENSION', 60, 60, 60))

L.append(block('GLOBAL-DATA'))
L.append(key('E-CUTOFF', 0.5))
L.append(key('ESTEPE', 0.12))
L.append(key('P-CUTOFF', 0.05))
L.append(key('WRITE-3D-DOSE', 2))
L.append(key('Z-PROFILE', 15.0, 15.0))          # central axis depth dose
L.append(key('Y-PROFILE', 15.0, 1.5))           # cross profiles
L.append(key('Y-PROFILE', 15.0, 5.0))
L.append(key('Y-PROFILE', 15.0, 10.0))
L.append(key('X-PROFILE', 15.0, 1.5))
L.append(key('X-PROFILE', 15.0, 5.0))
L.append(key('X-PROFILE', 15.0, 10.0))
L.append(key('DOSE-TYPE', 0))
L.append(key('NUM-FRACTIONS', 1))
L.append(key('REFERENCE-POINT', 15.0, 15.0, 10.0))
L.append(key('RANDOM-SET', 12, 34, 56, 78))

L.append(block('BEAM-PARAMETERS'))
L.append(key('BEAM-WEIGHT', 1))
L.append(key('DEVICE-TYPE', 103))              # poly-energetic 2-Gaussian
L.append(key('DEVICE-KEY', 'linac_1_4'))       # -> $XVMC_HOME/dat/linac_1_4.bdt
L.append(key('EVENT-NUMBER', 30000000, 1, 1, 4))
L.append(key('NOMINAL-ENERGY', 6))
L.append(key('ISOCENTER', 15.0, 15.0, 10.0))
L.append(key('GANTRY-ANGLE', 'F', 0))
L.append(key('TABLE-ANGLE', 0))
L.append(key('COLL-ANGLE', 0))
L.append(key('COLL-WIDTH-X', 10))
L.append(key('COLL-WIDTH-Y', 10))

L.append(block('END-INPUT'))

out = '/tmp/bdtconv/patient/plan.vmc'
with open(out, 'w') as f:
    f.write('\n'.join(L) + '\n')
print('\n'.join(L))
print('\nwrote', out)
