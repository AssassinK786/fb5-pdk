# abutment check: row0 = every cell side by side, row1 = same mirrored (MX) above (shared vdd rail); DRC with fb5.drc
# run: klayout -b -zz -r abut_test.py ; then klayout -b -zz -r ../klayout/fb5.drc -rd input=abut_test.gds -rd top=ABUT -rd report=rpt/ABUT_drc.lyrdb
import pya, re, os
D = os.path.dirname(os.path.abspath(globals().get('__file__', 'x')))
ly = pya.Layout(); ly.read(D + '/fb5n_cells.gds'); top = ly.create_cell('ABUT'); x = 0.0
W = {m[1]: float(m[2]) for m in re.finditer(r'MACRO (\S+)\n(?:.*\n)*?  SIZE ([\d.]+) BY', open(D + '/fb5n_cells.lef').read())}
H = 30.0
for n in ['INVX1', 'INVX2', 'NAND2X1', 'NOR2X1', 'BUFX2', 'TIEHI', 'TIELO', 'FILL', 'FILL2', 'INVX1']:
    c = ly.cell(n)
    top.insert(pya.DCellInstArray(c.cell_index(), pya.DTrans(pya.DTrans.R0, pya.DVector(x, 0))))
    top.insert(pya.DCellInstArray(c.cell_index(), pya.DTrans(pya.DTrans.M0, pya.DVector(x, 2*H))))
    x += W[n]
ly.write(D + '/abut_test.gds')
