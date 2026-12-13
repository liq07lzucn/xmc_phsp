#!/usr/bin/env python3
"""Generate a classic XVMC 1.0 card-format input file.

Card layout expected by io_routines.cpp::read_inp_file:
  rline[0]      : '*' (block) or '-' (keyword)
  rline[1..16]  : 16-char name field, right-padded, terminated by '|'
  rline[17..]   : values (keyword cards only)
"""

def card(kind, name, values=None):
    assert len(name) <= 15, name
    field = name.ljust(15) + '|'
    assert len(field) == 16
    line = kind + field
    if values is not None:
        line += ' ' + ' '.join(str(v) for v in values)
    assert len(line) <= 256
    return line

def block(name):
    return card('*', name)

def key(name, *values):
    return card('-', name, values)

lines = []
lines.append(block('PHANTOM'))
lines.append(key('VOXELSIZE', 1.0, 1.0, 1.0))
lines.append(key('DIMENSION', 10, 10, 10))

lines.append(block('GLOBAL-DATA'))
lines.append(key('E-CUTOFF', 0.5))
lines.append(key('ESTEPE', 0.12))
lines.append(key('P-CUTOFF', 0.05))
lines.append(key('WRITE-3D-DOSE', 2))
lines.append(key('XY-PLANE', 5.0))
lines.append(key('Z-PROFILE', 5.0, 5.0))
lines.append(key('DOSE-TYPE', 0))
lines.append(key('NUM-FRACTIONS', 1))
lines.append(key('REFERENCE-POINT', 5.0, 5.0, 5.0))
lines.append(key('RANDOM-SET', 12, 34, 56, 78))

lines.append(block('BEAM-PARAMETERS'))
lines.append(key('BEAM-WEIGHT', 1))
lines.append(key('DEVICE-TYPE', 100))
lines.append(key('EVENT-NUMBER', 4000000, 1, 1, 4))
lines.append(key('NOMINAL-ENERGY', 6))
lines.append(key('ISOCENTER', 5.0, 5.0, 5.0))
lines.append(key('GANTRY-ANGLE', 'F', 0))
lines.append(key('TABLE-ANGLE', 0))
lines.append(key('COLL-ANGLE', 0))
lines.append(key('COLL-WIDTH-X', 6))
lines.append(key('COLL-WIDTH-Y', 6))

lines.append(block('END-INPUT'))

with open('/tmp/xvmc_example/patient/plan.vmc', 'w') as f:
    f.write('\n'.join(lines) + '\n')
print('\n'.join(lines))
