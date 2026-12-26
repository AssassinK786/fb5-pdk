# gen_cells.py - FB5 native standard cells (fb5n), CMOS part of the FB5 SiGe BiCMOS PDK.
# Drawn from the SCMOS SUBM lambda rules, lambda = 0.3 um (klayout/fb5.drc, source lines cited in RULES below).
# usage: klayout -b -zz -r gen_cells.py [-rd out=DIR]      (writes fb5n_cells.gds, fb5n_cells.spice, fb5n_cells.lef)
# Ported from the FP35 native generator (lambda 0.2 um): geometry is authored on a design grid of 0.2 um per lambda
# and every coordinate is multiplied by SCALE = L/0.2 = 1.5 when written, so all lambda rules scale exactly.
# Own design from the rule constants below; no third-party geometry is read or copied.
import pya, os, re
L = 0.2          # design grid lambda (um); physical lambda = L*SCALE = 0.3 um
SCALE = 1.5
# ---- rule constants (design grid um; physical = x SCALE, lambda 0.3 um) -----------------------------------------
# RULES: name -> (lambda multiple, FB5 rule id, line in klayout/fb5.drc).  Constants below are built from this table.
RULES = dict(
    POLY_W=(2, 'P.1/P.3 poly width = gate length', 24), POLY_SP=(3, 'P.2 poly space', 25),
    GATE_EXT=(2, 'P.6 poly end cap beyond active', 30), SD_EXT=(3, 'P.5 active beyond gate', 29),
    CONT=(2, 'C.1 contact size', 37), CONT_SP=(3, 'C.2 contact space', 38),
    ACT_ENC=(1, 'C.3 active enclosure of contact', 39), POLY_ENC=(1, 'C.4 poly enclosure of contact', 40),
    CONT_GATE=(2, 'C.8 active contact to gate', 43), M1_ENC=(1, 'C.9 metal1 enclosure of contact', 44),
    M1_W=(3, 'M1.1 metal1 width', 45), M1_SP=(3, 'M1.2 metal1 space', 46),
    SEL_ENC=(2, 'S.2/S.2n select enclosure of active', 33), ACT_W=(3, 'A.1 active width', 20), ACT_SP=(3, 'A.2 active space', 21),
    WELL_ENC_SD=(6, 'W.3/W.4 nwell vs p+/n+ active', 17), WELL_MINW=(12, 'W.1 nwell width', 15), WELL_SP=(6, 'W.2 nwell space', 16),
    PCON_ACT=(2, 'C.7 poly contact to active', 42), V1_SP=(3, 'V1.2 via1 space', 47), V1_ENC2=(1, 'V1.4 metal2 enclosure of via1', 48),
    V1_CONT=(2, 'V1.5 via1 to contact', 49), FIELD_POLY_ACT=(1, 'P.4 field poly to active', 27))
POLY_W   = 2*L    # P.1/P.3
GATE_EXT = 2*L    # P.6
SD_EXT   = 3*L    # P.5 (we use CONT_GATE + CONT + ACT_ENC = 5 L)
CONT     = 2*L    # C.1
CONT_GATE= 2*L    # C.8
ACT_ENC  = 1*L    # C.3
POLY_ENC = 1*L    # C.4
M1_ENC   = 1*L    # C.9
M1_W     = 3*L    # M1.1
SEL_ENC  = 2*L    # S.2
WELL_ENC_SD  = 6*L   # W.3/W.4
WELL_ENC_TAP = 3*L   # (tap well enclosure: not in the FB5 deck, SCMOS 2.4 = 3 L; we draw >= 6 L anyway)
WELL_MINW    = 12*L  # W.1
CUT_PITCH    = CONT + 3*L   # C.2 space 3 L
# ---- cell frame -----------------------------------------------------------------------------------------------
SITE_W, H = 1.6, 20.0
RAIL = 1.2                      # metal1 rail width, centred on cell edge y=0 (gnd) / y=H (vdd)
WELL_Y0, WELL_Y1 = 10.0, 21.0   # WELL_Y0 default; cells may override via new(..., well_y0=)
N_Y0, N_Y1 = 4.0, 6.0           # NMOS active  (W 2 um X1 finger)
P_Y0, P_Y1 = 12.0, 16.0         # PMOS active  (W 4 um X1 finger)
TAP = 0.8                       # tap active size (min 4 L = 3 L width + contact enclosure)
TAP_X0 = 0.4

ly = pya.Layout(); ly.dbu = 0.001
LY = {k: ly.layer(g, 0) for k, g in dict(nwell=42, active=43, psel=44, nsel=45, poly=46, pcon=47, acon=48,
      m1=49, v1=50, m2=51).items()}
spice = []; meta = {}; obs = {}
def sp_add(txt):
    # schematics are authored for the 0.2 um design grid (l=0.4u, w in um): scale to physical 0.3 um lambda
    txt = re.sub(r'w=([\d.]+)u l=0.4u', lambda m: 'w=%gu l=%gu' % (round(float(m.group(1))*SCALE, 4), 0.4*SCALE), txt)
    spice.append(txt)
def box(c, lay, x0, y0, x1, y1):
    c.shapes(LY[lay]).insert(pya.DBox(round(x0*SCALE, 4), round(y0*SCALE, 4), round(x1*SCALE, 4), round(y1*SCALE, 4)))
def label(c, text, x, y):
    c.shapes(LY['m1']).insert(pya.DText(text, pya.DTrans(pya.DVector(x*SCALE, y*SCALE))))
def cuts(c, lay, x0, y0, x1, y1):
    """cut array of 2L cuts, pitch 5L, centred in box [x0,x1]x[y0,y1] (box = legal cut region)"""
    nx = int((x1-x0-CONT)/CUT_PITCH + 1e-6) + 1; ny = int((y1-y0-CONT)/CUT_PITCH + 1e-6) + 1
    ox = x0 + (x1-x0-(CONT+(nx-1)*CUT_PITCH))/2; oy = y0 + (y1-y0-(CONT+(ny-1)*CUT_PITCH))/2
    for i in range(nx):
        for j in range(ny):
            box(c, lay, ox+i*CUT_PITCH, oy+j*CUT_PITCH, ox+i*CUT_PITCH+CONT, oy+j*CUT_PITCH+CONT)
WELL_OVH_X = WELL_ENC_SD - 0.4   # well sticks out 0.8 um sideways: p+ S/D active sits 0.4 inside the cell edge, rule 2.3b needs 1.2
def frame(c, W, well_ovh_x=WELL_OVH_X, well_y0=WELL_Y0):
    """rails, n-well, substrate / well ties (inside the cell, centred on the rails)"""
    box(c, 'm1', 0, -RAIL/2, W, RAIL/2); box(c, 'm1', 0, H-RAIL/2, W, H+RAIL/2)
    label(c, 'gnd', 0.2, 0.0); label(c, 'vdd', 0.2, H)
    box(c, 'nwell', -well_ovh_x, well_y0, W+well_ovh_x, WELL_Y1)
    x0, x1 = TAP_X0, TAP_X0+TAP
    for yc, sel in ((0.0, 'psel'), (H, 'nsel')):                    # ptap on gnd rail, ntap on vdd rail
        box(c, 'active', x0, yc-TAP/2, x1, yc+TAP/2)
        box(c, sel, x0-SEL_ENC, yc-TAP/2-SEL_ENC, x1+SEL_ENC, yc+TAP/2+SEL_ENC)
        box(c, 'acon', x0+ACT_ENC, yc-CONT/2, x0+ACT_ENC+CONT, yc+CONT/2)
def new(name, W, **kw):
    c = ly.create_cell(name); frame(c, W, **kw); meta[name] = dict(W=W, pins=[]); return c
def pin(name, cell, text, x0, y0, x1, y1, d):
    label(cell, text, (x0+x1)/2, (y0+y1)/2); meta[name]['pins'].append((text, d, (x0, y0, x1, y1)))

# ---- FILL ------------------------------------------------------------------------------------------------------
def fill(k):
    W = SITE_W*k
    new(f'FILL{k}' if k > 1 else 'FILL', W)
    sp_add(f".subckt {'FILL' if k==1 else f'FILL{k}'} vdd gnd\n.ends")
# ---- single-device 'half cell' building blocks ------------------------------------------------------------------
def mos(c, kind, x0, y0, y1, fingers, gx_pad=None):
    """fingers of one MOS between y0..y1 starting at active x0: S G D G S ... ; returns (src_x list, drn_x list, gate_x list, x_end)"""
    sel = 'nsel' if kind == 'n' else 'psel'
    pitch = 2*(CONT_GATE+CONT+CONT_GATE) - 2*0  # unused
    xs = x0 + ACT_ENC                      # first contact left edge  (active starts at x0)
    x = xs; srcs, drns, gates = [], [], []
    contacts = [(x, 'S')]; x += CONT
    for f in range(fingers):
        gx = x + CONT_GATE; gates.append(gx); x = gx + POLY_W
        cx = x + CONT_GATE; contacts.append((cx, 'D' if f % 2 == 0 else 'S')); x = cx + CONT
        if f < fingers-1: x += 0                                    # next gate follows after the contact gap
    # re-walk: contact gap between gates is CONT_GATE + CONT + CONT_GATE
    x_end = x + ACT_ENC
    box(c, 'active', x0, y0, x_end, y1)
    box(c, sel, x0-SEL_ENC, y0-SEL_ENC, x_end+SEL_ENC, y1+SEL_ENC)
    for cx, t in contacts:
        cuts(c, 'acon', cx, y0+ACT_ENC, cx+CONT, y1-ACT_ENC)
    for gx in gates:
        box(c, 'poly', gx, y0-GATE_EXT, gx+POLY_W, y1+GATE_EXT)
    return contacts, gates, x_end
def inv(fingers):
    name = f'INVX{fingers}'; nf = fingers
    W = SITE_W*(2 if fingers == 1 else 3)
    c = new(name, W)
    x0 = 0.4
    cn, gates, xe = mos(c, 'n', x0, N_Y0, N_Y1, fingers)
    cp, _, _ = mos(c, 'p', x0, P_Y0, P_Y1, fingers)
    # gates: horizontal poly bar + input pad (poly contact) at the left, inside the field between the devices
    py0, py1 = 7.8, 8.6
    box(c, 'poly', 0.4, py0, gates[-1]+POLY_W, py1)
    for gx in gates: box(c, 'poly', gx, N_Y0-GATE_EXT, gx+POLY_W, P_Y1+GATE_EXT)
    box(c, 'pcon', 0.6, py0+POLY_ENC, 0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', 0.4, py0, 1.2, 9.0); pin(name, c, 'A', 0.4, py0, 1.2, 9.0, 'INPUT')
    # source straps (vdd / gnd) and drain bar
    for (cx, t) in cn:
        if t == 'S': box(c, 'm1', cx-ACT_ENC, 0.0, cx+CONT+ACT_ENC, N_Y1-ACT_ENC+0.2 - 0.0)
    for (cx, t) in cp:
        if t == 'S': box(c, 'm1', cx-ACT_ENC, P_Y0+ACT_ENC-0.2, cx+CONT+ACT_ENC, H)
    dxs = [cx for cx, t in cn if t == 'D']
    for cx in dxs: box(c, 'm1', cx-ACT_ENC, N_Y0, cx+CONT+ACT_ENC, P_Y1)
    cx = dxs[0]; pin(name, c, 'Y', cx-ACT_ENC, N_Y0, cx+CONT+ACT_ENC, P_Y1, 'OUTPUT')
    if len(dxs) > 1: raise SystemExit('multi-drain not supported')
    sp_add(f".subckt {name} A Y vdd gnd\nM0 Y A vdd vdd pfet w={4*fingers}u l=0.4u\nM1 Y A gnd gnd nfet w={2*fingers}u l=0.4u\n.ends")

# ---- generic diffusion strip (step 3): ordered items, series stacks and shared contacts ---------------------------
def strip(c, kind, y0, y1, items, x0=0.4, gg=None):
    """one diffusion strip y0..y1 from active x0. items = ordered ('c', net) contacts and ('g', net) gates.
    c->g and g->c spacing = CONT_GATE; g->g (series, NO contact, diffusion only) = 2*CONT_GATE+CONT (keeps the gate
    pitch identical to a contacted pitch so N and P gates line up). Returns (contacts [(x,net)], gates [(x,net)])."""
    sel = 'nsel' if kind == 'n' else 'psel'
    x = x0 + ACT_ENC; prev = None; cs, gs = [], []
    for it in items:
        k, net = it[0], it[1]
        if len(it) > 2: x += it[2]
        if prev == 'c' and k == 'g' or prev == 'g' and k == 'c': x += CONT_GATE
        elif prev == 'g' and k == 'g': x += 2*CONT_GATE + CONT if gg is None else gg
        elif prev == 'c' and k == 'c': raise SystemExit('two adjacent contacts')
        if k == 'c': cs.append((x, net)); x += CONT
        else:        gs.append((x, net)); x += POLY_W
        prev = k
    x_end = x + ACT_ENC
    box(c, 'active', x0, y0, x_end, y1); box(c, sel, x0-SEL_ENC, y0-SEL_ENC, x_end+SEL_ENC, y1+SEL_ENC)
    for cx, _ in cs: cuts(c, 'acon', cx, y0+ACT_ENC, cx+CONT, y1-ACT_ENC)
    return cs, gs
def cm1(c, cx, y0, y1): box(c, 'm1', cx-ACT_ENC, y0, cx+CONT+ACT_ENC, y1)      # m1 bar over a contact column
def gate_bar(c, gx, y0, y1): box(c, 'poly', gx, y0, gx+POLY_W, y1)
def nand2():
    name = 'NAND2X1'; W = 3*SITE_W; c = new(name, W)
    NY0, NY1, PY0, PY1 = 4.0, 8.0, 12.0, 16.0
    cn, gn = strip(c, 'n', NY0, NY1, [('c','gnd'), ('g','A'), ('g','B'), ('c','Y')])
    cp, gp = strip(c, 'p', PY0, PY1, [('c','vdd'), ('g','A'), ('c','Y'), ('g','B'), ('c','vdd')])
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for gx, _ in gn: gate_bar(c, gx, NY0-GATE_EXT, PY1+GATE_EXT)
    cm1(c, cn[0][0], 0.0, NY1); cm1(c, cp[0][0], PY0, H); cm1(c, cp[2][0], PY0, H)       # gnd / vdd straps
    ycx = cp[1][0]; yn = cn[1][0]
    cm1(c, ycx, 10.4, PY1); box(c, 'm1', ycx-ACT_ENC, 10.4, yn+CONT+ACT_ENC, 11.0); cm1(c, yn, NY0, NY1); box(c, 'm1', yn, NY1, yn+CONT+ACT_ENC, 11.0)   # Y: P drain -> N drain
    pin(name, c, 'Y', ycx-ACT_ENC, PY0, ycx+CONT+ACT_ENC, PY1, 'OUTPUT')
    py0, py1 = 8.6, 9.4
    ax = gn[0][0]                                          # A pad: bump left of gate A
    box(c, 'poly', 0.4, py0, ax+POLY_W, py1); box(c, 'pcon', 0.6, py0+POLY_ENC, 0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', 0.4, py0, 1.2, py1); pin(name, c, 'A', 0.4, py0, 1.2, py1, 'INPUT')
    bx = gn[1][0]                                          # B pad: bump left of gate B (clear of gate A by 2 L)
    box(c, 'poly', bx-0.6, py0, bx+POLY_W, py1); box(c, 'pcon', bx-0.4, py0+POLY_ENC, bx-0.4+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', bx-0.6, py0, bx+0.2, py1); pin(name, c, 'B', bx-0.6, py0, bx+0.2, py1, 'INPUT')
    sp_add(".subckt NAND2X1 A B Y vdd gnd\nM0 Y A vdd vdd pfet w=4u l=0.4u\nM1 Y B vdd vdd pfet w=4u l=0.4u\nM2 n1 A gnd gnd nfet w=4u l=0.4u\nM3 Y B n1 gnd nfet w=4u l=0.4u\n.ends")
def nor2():
    name = 'NOR2X1'; W = 3*SITE_W; c = new(name, W, well_y0=9.2)
    NY0, NY1, PY0, PY1 = 4.0, 6.0, 10.4, 18.4          # N3a: series PMOS 5.6 -> 8.0 design (8.4 -> 12 um), = OSU NOR2X1 P width
    cn, gn = strip(c, 'n', NY0, NY1, [('c','gnd'), ('g','A'), ('c','Y'), ('g','B'), ('c','gnd')])
    cp, gp = strip(c, 'p', PY0, PY1, [('c','vdd'), ('g','A'), ('g','B'), ('c','Y')])
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for gx, _ in gn: gate_bar(c, gx, NY0-GATE_EXT, PY1+GATE_EXT)
    cm1(c, cn[0][0], 0.0, NY1); cm1(c, cn[2][0], 0.0, NY1); cm1(c, cp[0][0], PY0, H)
    yn, yp = cn[1][0], cp[1][0]
    cm1(c, yn, NY0, 8.8); box(c, 'm1', yn-ACT_ENC, 8.2, yp+CONT+ACT_ENC, 8.8); cm1(c, yp, 8.2, PY1)           # Y: N drain -> P drain
    pin(name, c, 'Y', yp-ACT_ENC, PY0, yp+CONT+ACT_ENC, PY1, 'OUTPUT')
    py0, py1 = 6.6, 7.4
    ax = gn[0][0]
    box(c, 'poly', 0.4, py0, ax+POLY_W, py1); box(c, 'pcon', 0.6, py0+POLY_ENC, 0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', 0.4, py0, 1.2, py1); pin(name, c, 'A', 0.4, py0, 1.2, py1, 'INPUT')
    bx = gn[1][0]                                          # B pad: bump right of gate B
    box(c, 'poly', bx, py0, bx+1.2, py1); box(c, 'pcon', bx+0.6, py0+POLY_ENC, bx+0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', bx+0.4, py0, bx+1.2, py1); pin(name, c, 'B', bx+0.4, py0, bx+1.2, py1, 'INPUT')
    sp_add(".subckt NOR2X1 A B Y vdd gnd\nM0 n1 A vdd vdd pfet w=8u l=0.4u\nM1 Y B n1 vdd pfet w=8u l=0.4u\nM2 Y A gnd gnd nfet w=2u l=0.4u\nM3 Y B gnd gnd nfet w=2u l=0.4u\n.ends")
def aoi21():
    name = 'AOI21X1'; W = 4*SITE_W; c = new(name, W, well_y0=9.2)
    NY0, NY1, PY0, PY1 = 4.0, 8.0, 12.6, 17.2
    cn, gn = strip(c, 'n', NY0, NY1, [('c','gnd'), ('g','A'), ('g','B'), ('c','Y'), ('g','C'), ('c','gnd')])
    cp, gp = strip(c, 'p', PY0, PY1, [('c','n1'), ('g','A'), ('c','vdd'), ('g','B'), ('c','n1'), ('g','C'), ('c','Y')])
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for gx, _ in gn: gate_bar(c, gx, NY0-GATE_EXT, PY1+GATE_EXT)
    cm1(c, cn[0][0], 0.0, NY1); cm1(c, cn[2][0], 0.0, NY1); cm1(c, cp[1][0], PY0, H)          # gnd, gnd, vdd straps
    yn, yp = cn[1][0], cp[3][0]
    cm1(c, yn, NY0, NY1); box(c, 'm1', yn+0.0, NY1, yn+0.6, 10.6)                              # Y: N drain up
    box(c, 'm1', yn, 10.0, yp+CONT+ACT_ENC, 10.6); cm1(c, yp, 10.0, PY1)                       # Y: bar to P drain column
    pin(name, c, 'Y', yp-ACT_ENC, PY0, yp+CONT+ACT_ENC, PY1, 'OUTPUT')
    n0, n1 = cp[0][0], cp[2][0]                                                                # internal PMOS node n1: m1 jumper
    cm1(c, n0, 11.2, PY1); cm1(c, n1, 11.2, PY1); box(c, 'm1', n0-ACT_ENC, 11.2, n1+CONT+ACT_ENC, 11.8)
    py0, py1 = 8.6, 9.4
    ax = gn[0][0]
    box(c, 'poly', 0.4, py0, ax+POLY_W, py1); box(c, 'pcon', 0.6, py0+POLY_ENC, 0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', 0.4, py0, 1.2, py1); pin(name, c, 'A', 0.4, py0, 1.2, py1, 'INPUT')
    bx = gn[1][0]
    box(c, 'poly', bx-0.6, py0, bx+POLY_W, py1); box(c, 'pcon', bx-0.4, py0+POLY_ENC, bx-0.4+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', bx-0.6, py0, bx+0.2, py1); pin(name, c, 'B', bx-0.6, py0, bx+0.2, py1, 'INPUT')
    cx_ = gn[2][0]                                          # C pad: bump right of gate C
    box(c, 'poly', cx_, py0, cx_+1.2, py1); box(c, 'pcon', cx_+0.6, py0+POLY_ENC, cx_+0.6+CONT, py0+POLY_ENC+CONT)
    box(c, 'm1', cx_+0.4, py0, cx_+1.2, py1); pin(name, c, 'C', cx_+0.4, py0, cx_+1.2, py1, 'INPUT')
    sp_add(".subckt AOI21X1 A B C Y vdd gnd\nM0 n1 A vdd vdd pfet w=4.6u l=0.4u\nM1 n1 B vdd vdd pfet w=4.6u l=0.4u\nM2 Y C n1 vdd pfet w=4.6u l=0.4u\nM3 n2 A gnd gnd nfet w=4u l=0.4u\nM4 Y B n2 gnd nfet w=4u l=0.4u\nM5 Y C gnd gnd nfet w=4u l=0.4u\n.ends")

def mux2(nm=False):
    """MUX2X1: Y = !(S ? A : B).  N gates B,Sb,S,A  P gates B,S,Sb,A  (Y between gates 2,3); poly space is 3 L (0.6).
    S crossing: poly jog (P-g2 stub down, bar, N-g3).  Sb crossing: metal2 jumper (also carries the S-bar inverter output)."""
    name = 'MUX2X1'; W = 8*SITE_W; c = new(name, W, well_y0=9.2)
    NY0, NY1, PY0, PY1 = 3.2, 7.2, 10.4, 18.4
    cn, gn = strip(c, 'n', NY0, NY1, [('c','gnd'), ('g','B'), ('g','Sb',0.2), ('c','Y'), ('g','S'), ('g','A',0.2), ('c','gnd')])
    cp, gp = strip(c, 'p', PY0, PY1, [('c','vdd'), ('g','B'), ('g','S',0.2), ('c','Y'), ('g','Sb'), ('g','A',0.2), ('c','vdd')])
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    g1, g2, g3, g4 = [g[0] for g in gn]
    ci, gi = strip(c, 'n', NY0, NY0+2.0, [('c','gnd'), ('g','S'), ('c','Sb')], x0=8.6)
    cj, gj = strip(c, 'p', PY1-4.0, PY1, [('c','vdd'), ('g','S'), ('c','Sb')], x0=8.6)
    gate_bar(c, g1, NY0-GATE_EXT, PY1+GATE_EXT); gate_bar(c, g4, NY0-GATE_EXT, PY1+GATE_EXT)
    gate_bar(c, g2, 1.4, 7.6); gate_bar(c, g2, 8.2, PY1+GATE_EXT)
    gate_bar(c, g3, 1.4, 8.6); gate_bar(c, g3, 9.2, PY1+GATE_EXT)
    box(c, 'poly', g2, 8.2, g3+POLY_W, 8.6)
    gx5 = gi[0][0]; gate_bar(c, gx5, NY0-GATE_EXT, PY1+GATE_EXT)
    cm1(c, cn[0][0], 0.0, NY1); cm1(c, cn[2][0], 0.0, NY1)
    cm1(c, cp[0][0], PY0, H); cm1(c, cp[2][0], PY0, H)
    cm1(c, ci[0][0], 0.0, NY0+2.0); cm1(c, cj[0][0], PY1-4.0, H)
    yx = cn[1][0]; box(c, 'm1', yx-ACT_ENC, NY0, yx+CONT+ACT_ENC, PY1)
    pin(name, c, 'Y', yx-ACT_ENC, 10.4, yx+CONT+ACT_ENC, 16.4, 'OUTPUT')
    def pcon(x, y): box(c, 'pcon', x, y, x+CONT, y+CONT)
    def via(x, y): box(c, 'v1', x, y, x+CONT, y+CONT)
    box(c, 'poly', 0.4, 8.8, g1+POLY_W, 9.6); pcon(0.6, 9.0); box(c, 'm1', 0.4, 8.8, 1.2, 9.6); pin(name, c, 'B', 0.4, 8.8, 1.2, 9.6, 'INPUT')
    box(c, 'poly', g4, 8.8, g4+1.2, 9.6); pcon(g4+0.6, 9.0); box(c, 'm1', g4+0.4, 8.8, g4+1.2, 9.6); pin(name, c, 'A', g4+0.4, 8.8, g4+1.2, 9.6, 'INPUT')
    box(c, 'poly', g2-0.8, 9.2, g2+POLY_W, 10.0); pcon(g2-0.6, 9.4); box(c, 'm1', g2-0.8, 9.2, g2, 12.3)
    pin(name, c, 'S', g2-0.8, 9.2, g2, 10.4, 'INPUT'); via(g2-0.6, 11.7)
    box(c, 'poly', gx5-0.8, 8.8, gx5+POLY_W, 9.6); pcon(gx5-0.6, 9.0); box(c, 'm1', gx5-0.8, 8.8, gx5, 12.3); via(gx5-0.6, 11.7)
    ox = ci[1][0]; box(c, 'm1', ox-ACT_ENC, NY0, ox+CONT+ACT_ENC, PY1); via(ox, 10.3)
    box(c, 'poly', g2-0.8, 1.4, g2+POLY_W, 2.2); gate_bar(c, g2, 1.4, 3.0); pcon(g2-0.6, 1.6); box(c, 'm1', g2-0.8, 1.4, yx+CONT+ACT_ENC, 2.2); via(yx, 1.6)
    box(c, 'poly', g3, 9.2, g4-0.6, 10.0); pcon(g4-1.2, 9.4); box(c, 'm1', g4-1.4, 9.2, g4-0.6, 10.9); via(g4-1.2, 10.3)
    r = [(yx-ACT_ENC, 1.4, yx+CONT+ACT_ENC, 10.9), (yx-ACT_ENC, 10.1, ox+CONT+ACT_ENC, 10.9), (g2-0.8, 11.5, gx5, 12.3)]
    for rr in r: box(c, 'm2', *rr)
    obs[name] = r
    sp_add(".subckt MUX2X1 A B S Y vdd gnd\nM0 sb S vdd vdd pfet w=4u l=0.4u\nM1 n17 B vdd vdd pfet w=8u l=0.4u\nM2 Y S n17 vdd pfet w=8u l=0.4u\nM3 n30 sb Y vdd pfet w=8u l=0.4u\nM4 vdd A n30 vdd pfet w=8u l=0.4u\nM5 gnd S sb gnd nfet w=2u l=0.4u\nM6 n10 B gnd gnd nfet w=4u l=0.4u\nM7 Y sb n10 gnd nfet w=4u l=0.4u\nM8 n30n S Y gnd nfet w=4u l=0.4u\nM9 gnd A n30n gnd nfet w=4u l=0.4u\n.ends")


def onpad(c, gx, y0, name=None, label_pin=None, d='INPUT', x_l=-0.2, x_r=0.6):
    """poly pad on the gate column: poly+m1 x gx+x_l..gx+x_r, y y0..y0+0.8, pcon centred; optional pin"""
    box(c, 'poly', gx+x_l, y0, gx+x_r, y0+0.8); box(c, 'pcon', gx, y0+0.2, gx+CONT, y0+0.6); box(c, 'm1', gx+x_l, y0, gx+x_r, y0+0.8)
    if label_pin: pin(name, c, label_pin, gx+x_l, y0, gx+x_r, y0+0.8, d)
def nand3():
    name = 'NAND3X1'; c = new(name, (5 if EXY > 0.3 else 4)*SITE_W, well_y0=9.2)
    NY0, NY1, PY0, PY1 = 2.0, 8.0, 12.0, 16.0
    cn, gn = strip(c, 'n', NY0, NY1, [('c','gnd'), ('g','A'), ('g','B'), ('g','C'), ('c','Y', EXY)])
    cp, gp = strip(c, 'p', PY0, PY1, [('c','vdd'), ('g','A'), ('c','Y'), ('g','B'), ('c','vdd'), ('g','C'), ('c','Y', EXY)])
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for gx, _ in gn: gate_bar(c, gx, NY0-GATE_EXT, PY1+GATE_EXT)
    cm1(c, cn[0][0], 0.0, NY1); cm1(c, cp[0][0], PY0, H); cm1(c, cp[2][0], PY0, H)
    ym, yl = cp[1][0], cp[3][0]
    cm1(c, ym, 10.8, PY1); box(c, 'm1', ym-ACT_ENC, 10.8, yl+CONT+ACT_ENC, 11.4); cm1(c, yl, NY0, PY1)
    pin(name, c, 'Y', yl-ACT_ENC, PY0, yl+CONT+ACT_ENC, PY1, 'OUTPUT')
    PYD = 9.4
    box(c, 'poly', 0.4, PYD, gn[0][0]+POLY_W, PYD+0.8); box(c, 'pcon', 0.6, PYD+0.2, 0.6+CONT, PYD+0.6)
    box(c, 'm1', 0.4, PYD, 1.2, PYD+0.8); pin(name, c, 'A', 0.4, PYD, 1.2, PYD+0.8, 'INPUT')
    onpad(c, gn[1][0], PYD, name, 'B'); onpad(c, gn[2][0], PYD, name, 'C')
    sp_add(".subckt NAND3X1 A B C Y vdd gnd\nM0 Y A vdd vdd pfet w=4u l=0.4u\nM1 Y B vdd vdd pfet w=4u l=0.4u\nM2 Y C vdd vdd pfet w=4u l=0.4u\nM3 n1 A gnd gnd nfet w=6u l=0.4u\nM4 n2 B n1 gnd nfet w=6u l=0.4u\nM5 Y C n2 gnd nfet w=6u l=0.4u\n.ends")
EXY = float(os.environ.get('EXY', 0.6))

def oai21():
    name = 'OAI21X1'; c = new(name, 5*SITE_W, well_y0=9.2)
    NY, PY = 3.2, 18.4
    N = [('c','Y',None,0), ('g','C',4,0.6), ('c','n2',None,0), ('g','A',4,0), ('c','gnd',None,0), ('g','B',4,0), ('c','n2',None,0)]
    P = [('c','Y',None,0), ('g','C',4,0.6), ('c','vdd',None,0), ('g','A',8,0), ('g','B',8,0), ('c','Y',None,0)]
    cn, gn, _ = dstrip(c, 'n', N, 0.4, NY); cp, gp, _ = dstrip(c, 'p', P, 0.4, PY, clip={'vdd': 12.2})
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for a, b in zip(gn, gp): gate_bar(c, a[0], a[2]-GATE_EXT, b[3]+GATE_EXT)
    x0, x1, x2, x3 = [v[0] for v in cn]; yr = cp[-1][0]
    cm1(c, x0, NY, PY)                                                         # Y: left column N drain .. P drain
    pin(name, c, 'Y', x0-ACT_ENC, 14.4, x0+CONT+ACT_ENC, PY, 'OUTPUT')
    box(c, 'm1', x0-ACT_ENC, 10.8, yr+CONT+ACT_ENC, 11.4); cm1(c, yr, 10.4, PY)   # Y: bar to right P drain
    cm1(c, x2, 0.0, NY+4.0)                                                    # gnd
    cm1(c, cp[1][0], 12.0, H)                                                  # vdd
    cm1(c, x1, NY, 8.4); cm1(c, x3, NY, 8.4); box(c, 'm1', x1-ACT_ENC, 7.8, x3+CONT+ACT_ENC, 8.4)   # n2 jumper
    PYD = 9.0
    for g in gn: onpad(c, g[0], PYD, name, g[1])
    sp_add(".subckt OAI21X1 A B C Y vdd gnd\nM0 n1 A vdd vdd pfet w=8u l=0.4u\nM1 Y B n1 vdd pfet w=8u l=0.4u\nM2 vdd C Y vdd pfet w=4u l=0.4u\nM3 gnd A n2 gnd nfet w=4u l=0.4u\nM4 n2 B gnd gnd nfet w=4u l=0.4u\nM5 Y C n2 gnd nfet w=4u l=0.4u\n.ends")

def nor3():
    name = 'NOR3X1'; c = new(name, 5*SITE_W, well_y0=9.2)
    NY, PY = 4.0, 18.4
    N = [('c','gnd',None,0), ('g','A',2,0), ('c','Y',None,0), ('g','B',2,0), ('c','gnd',None,0), ('g','C',2,0), ('c','Y',None,0.6)]
    P = [('c','vdd',None,0), ('g','A',8,0), ('g','B',8,0), ('g','C',8,0), ('c','Y',None,0.6)]
    cn, gn, _ = dstrip(c, 'n', N, 0.4, NY); cp, gp, _ = dstrip(c, 'p', P, 0.4, PY, clip={'vdd': 12.2})
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for a, b in zip(gn, gp): gate_bar(c, a[0], a[2]-GATE_EXT, b[3]+GATE_EXT)
    g0, y1c, g1, y2c = cn[0][0], cn[1][0], cn[2][0], cn[3][0]; yp = cp[1][0]
    cm1(c, g0, 0.0, 6.0); cm1(c, g1, 0.0, 6.0); cm1(c, cp[0][0], 12.0, H)       # gnd, gnd, vdd
    cm1(c, y1c, NY, 8.8); cm1(c, y2c, NY, 6.0); box(c, 'm1', y1c-ACT_ENC, 8.2, yp+CONT+ACT_ENC, 8.8)   # Y: N drains
    cm1(c, yp, 8.2, PY); box(c, 'm1', y2c-ACT_ENC, 4.0, y2c+CONT+ACT_ENC, 8.8)
    pin(name, c, 'Y', yp-ACT_ENC, 10.4, yp+CONT+ACT_ENC, PY, 'OUTPUT')
    for g in gn: onpad(c, g[0], 9.4, name, g[1])
    sp_add(".subckt NOR3X1 A B C Y vdd gnd\nM0 n1 A vdd vdd pfet w=8u l=0.4u\nM1 n2 B n1 vdd pfet w=8u l=0.4u\nM2 Y C n2 vdd pfet w=8u l=0.4u\nM3 Y A gnd gnd nfet w=2u l=0.4u\nM4 Y B gnd gnd nfet w=2u l=0.4u\nM5 Y C gnd gnd nfet w=2u l=0.4u\n.ends")

def bufx2():
    # n3c compaction: gate-A input pad moved BELOW the first-stage NMOS (poly pad + m1 at y 1.2..2.0, left of the gnd strap), so the first
    # stage drain diffusion loses its 0.6 L routing gap (drain 1.5 um instead of 2.4 um); gate-n pad shifted left over the gnd/vdd column
    # (poly 0.6 from gate A), output contact gap 0.6 -> 0.2.  Internal node n: smaller drain junctions (~ -40 %), same m1 bar.
    name = 'BUFX2'; c = new(name, 4*SITE_W, well_y0=9.2)
    NY, PY = 3.2, 18.4
    N = [('c','n',None,0), ('g','A',2,0), ('c','gnd',None,0), ('g','n',4,0), ('c','Y',None,0.2)]
    P = [('c','n',None,0), ('g','A',4,0), ('c','vdd',None,0), ('g','n',8,0), ('c','Y',None,0.2)]
    cn, gn, _ = dstrip(c, 'n', N, 0.4, NY, clip_hi={'gnd': 5.6}); cp, gp, _ = dstrip(c, 'p', P, 0.4, PY, clip={'vdd': 12.2})
    assert [round(g[0],4) for g in gn] == [round(g[0],4) for g in gp]
    for a, b in zip(gn, gp): gate_bar(c, a[0], a[2]-GATE_EXT, b[3]+GATE_EXT)
    xn, xg, xy = cn[0][0], cn[1][0], cn[2][0]
    cm1(c, xn, NY, PY); cm1(c, xg, 0.0, 5.4); cm1(c, cp[1][0], 12.0, H); cm1(c, xy, NY, PY)
    pin(name, c, 'Y', xy-ACT_ENC, 10.4, xy+CONT+ACT_ENC, PY, 'OUTPUT')
    ga = gn[0][0]                                                  # input pad below the NMOS: poly pad [ga-0.8, ga], contact + m1
    box(c, 'poly', ga-0.8, 1.2, ga+POLY_W, 2.0); box(c, 'poly', ga, 1.9, ga+POLY_W, gn[0][2]-GATE_EXT+0.1)
    box(c, 'pcon', ga-0.6, 1.4, ga-0.2, 1.8); box(c, 'm1', ga-0.8, 1.2, ga, 2.0); pin(name, c, 'A', ga-0.8, 1.2, ga, 2.0, 'INPUT')
    gb = gn[1][0]                                                  # stage-2 gate pad shifted left (net n)
    box(c, 'poly', gb-0.6, 9.0, gb+POLY_W, 9.8); box(c, 'pcon', gb-0.4, 9.2, gb, 9.6); box(c, 'm1', gb-0.6, 9.0, gb+0.2, 9.8)
    box(c, 'm1', xn-ACT_ENC, 9.0, gb+0.2, 9.8)                     # n -> gate of output inverter
    sp_add(".subckt BUFX2 A Y vdd gnd\nM0 n A vdd vdd pfet w=4u l=0.4u\nM1 Y n vdd vdd pfet w=8u l=0.4u\nM2 n A gnd gnd nfet w=2u l=0.4u\nM3 Y n gnd gnd nfet w=4u l=0.4u\n.ends")

# ---- DFFPOSX1 (work in progress, behind DFF=1) ----------------------------------------------------------------------
def dstrip(c, kind, items, x0, yref, clip=None, clip_hi=None):
    """strip with per-gate widths. items ('c',net) / ('g',net,W). kind n: bottom-aligned at yref; p: top-aligned at yref.
    contact height = max of adjacent gate widths; returns contacts [(x,net,y0,y1)], gates [(x,net,y0,y1)], x_end"""
    sel = 'nsel' if kind == 'n' else 'psel'
    def yr(w): return (yref, yref+w) if kind == 'n' else (yref-w, yref)
    x = x0 + ACT_ENC; prev = None; cs, gs = [], []; seq = []
    for i, it in enumerate(items):
        k = it[0]
        if prev == 'c' and k == 'g' or prev == 'g' and k == 'c': x += CONT_GATE
        elif prev == 'g' and k == 'g': x += 2*CONT_GATE + CONT
        if len(it) > 3: x += it[3]
        if k == 'c':
            nb = [items[j][2] for j in (i-1, i+1) if 0 <= j < len(items) and items[j][0] == 'g']
            y0, y1 = yr(max(nb)); cs.append((x, it[1], y0, y1)); seq.append((x, x+CONT, y0, y1)); x += CONT
        else:
            y0, y1 = yr(it[2]); gs.append((x, it[1], y0, y1)); seq.append((x, x+POLY_W, y0, y1)); x += POLY_W
        prev = k
    x_end = x + ACT_ENC
    # active: item boxes + gaps (gap height = gate height for c/g, min for g/g) + end caps
    box(c, 'active', x0, seq[0][2], x0+ACT_ENC, seq[0][3]); box(c, 'active', x, seq[-1][2], x_end, seq[-1][3])
    for i, (a0, a1, y0, y1) in enumerate(seq):
        box(c, 'active', a0-(ACT_ENC if items[i][0]=='c' else 0), y0, a1+(ACT_ENC if items[i][0]=='c' else 0), y1)
        if i+1 < len(seq):
            b0, b1, z0, z1 = seq[i+1]
            if items[i][0] == 'g' and items[i+1][0] == 'g': gy = (max(y0, z0), min(y1, z1))
            else: gy = (y0, y1) if items[i][0] == 'g' else (z0, z1)
            box(c, 'active', a1, gy[0], b0, gy[1])
    ys = [s[2] for s in seq]+[s[3] for s in seq]
    box(c, 'psel' if kind == 'p' else 'nsel', x0-SEL_ENC, min(ys)-SEL_ENC, x_end+SEL_ENC, max(ys)+SEL_ENC)
    for cx, nt, y0, y1 in cs: cuts(c, 'acon', cx, max(y0+ACT_ENC, (clip or {}).get(nt, -9)), cx+CONT, min(y1-ACT_ENC, (clip_hi or {}).get(nt, 99)))
    return cs, gs, x_end
def tie(high):
    name = 'TIEHI' if high else 'TIELO'; W = 2*SITE_W
    c = new(name, W)
    kind, y0, y1 = ('p', 14.0, 16.0) if high else ('n', N_Y0, N_Y1)
    cs, gates, xe = mos(c, kind, 0.4, y0, y1, 1)
    gx = gates[0]
    (sx, _), (dx, _) = cs
    # source strap to its rail, drain pin
    if high: box(c, 'm1', sx-ACT_ENC, y0+ACT_ENC-0.2, sx+CONT+ACT_ENC, H)
    else:    box(c, 'm1', sx-ACT_ENC, 0.0, sx+CONT+ACT_ENC, y1-ACT_ENC+0.2)
    box(c, 'm1', dx-ACT_ENC, y0, dx+CONT+ACT_ENC, y1); pin(name, c, 'Y', dx-ACT_ENC, y0, dx+CONT+ACT_ENC, y1, 'OUTPUT')
    # gate runs through the field to a poly contact next to the opposite rail (PMOS gate->gnd, NMOS gate->vdd)
    if high:
        pc0, pc1 = 1.2, 2.0; box(c, 'poly', gx, pc0, gx+POLY_W, y1+GATE_EXT); box(c, 'poly', gx-0.2, pc0, gx+POLY_W+0.2, pc1)
        box(c, 'pcon', gx, pc0+POLY_ENC, gx+CONT, pc0+POLY_ENC+CONT); box(c, 'm1', gx-0.2, 0.0, gx+POLY_W+0.2+0.0, pc1+0.2)
    else:
        pc0, pc1 = H-2.0, H-1.2; box(c, 'poly', gx, y0-GATE_EXT, gx+POLY_W, pc1); box(c, 'poly', gx-0.2, pc0, gx+POLY_W+0.2, pc1)
        box(c, 'pcon', gx, pc0+POLY_ENC, gx+CONT, pc0+POLY_ENC+CONT); box(c, 'm1', gx-0.2, pc0-0.2, gx+POLY_W+0.2, H)
    if high: sp_add(f".subckt {name} Y vdd gnd\nM0 Y gnd vdd vdd pfet w=2u l=0.4u\n.ends")
    else:    sp_add(f".subckt {name} Y vdd gnd\nM0 Y vdd gnd gnd nfet w=2u l=0.4u\n.ends")


# ---- DFFPOSX1 / LATCHX1 (N3c; ported from the FP35 native generator via fp5n; DFF_SPICE is the schematic) ------------------------------
def dff(variant='a'):
    """DFFPOSX1 (variant a: OSU sizes, mi inverter at the right end) / DFFPOSX1_S (small CLK inverter, same routing).
    Routing: gate pads + m1 verticals + 8 m2 trunks (see rpt/dff_plan.md)."""
    small = variant == 's'; name = 'DFFPOSX1_S' if small else 'DFFPOSX1'; NY, PY = 3.2, 18.4
    EX = 0.6
    aw, ap = (2, 4) if small else (4, 8)
    def g(n, w, ex=EX): return ('g', n, w, ex)
    def cc(n, ex=EX): return ('c', n, None, ex)
    E = [0, .6, .6, 0, 0, .6, .6, 0, 0, 0, 0, .6, .6, 0, .6, .6, .6]    # extra x before each item of chain 1 (see dff_plan.md)
    if os.environ.get('DFF_E'): E = [float(v) for v in os.environ['DFF_E'].split(',')]
    N1 = [cc('cb', 0), g('CLK', aw), cc('gnd'), g('D', 2), g('cb', 2), cc('m'), g('CLK', 2), g('mi', 2), cc('gnd'), g('mi', 2), g('CLK', 2), cc('s'), g('cb', 2), g('Q', 2), cc('gnd'), g('s', 4), cc('Q')]
    P1 = [cc('cb', 0), g('CLK', ap), cc('vdd'), g('D', 4), g('CLK', 4), cc('m'), g('cb', 4), g('mi', 4), cc('vdd'), g('mi', 4), g('cb', 4), cc('s'), g('CLK', 2), g('Q', 2), cc('vdd'), g('s', 8), cc('Q')]
    N1 = [it[:3] + (e,) for it, e in zip(N1, E)]; P1 = [it[:3] + (e,) for it, e in zip(P1, E)]
    EB = float(os.environ.get('DFF_EB', 0.6))
    N2 = [cc('mi', 0), g('m', 2, EB), cc('gnd')]; P2 = [cc('mi', 0), g('m', 4, EB), cc('vdd')]
    tmp = ly.create_cell('tmp_dff'); _, _, xe1 = dstrip(tmp, 'n', N1, 0.4, NY)
    x2 = xe1 + 3*L; _, _, xe2 = dstrip(tmp, 'n', N2, x2, NY); ly.delete_cell(tmp.cell_index())
    W = (int((xe2+0.4)/SITE_W - 1e-9) + 1)*SITE_W
    c = new(name, W, well_y0=9.2)
    cn1, gn1, _ = dstrip(c, 'n', N1, 0.4, NY); cp1, gp1, _ = dstrip(c, 'p', P1, 0.4, PY)
    cn2, gn2, _ = dstrip(c, 'n', N2, x2, NY); cp2, gp2, _ = dstrip(c, 'p', P2, x2, PY)
    cn, cp, gn, gp = cn1+cn2, cp1+cp2, gn1+gn2, gp1+gp2
    for (cx, net, y0, y1) in cn:
        if net == 'gnd': box(c, 'm1', cx-ACT_ENC, 0.0, cx+CONT+ACT_ENC, y1)
    for (cx, net, y0, y1) in cp:
        if net == 'vdd': box(c, 'm1', cx-ACT_ENC, y0, cx+CONT+ACT_ENC, H)
    bars = {}                                                       # through nets: N and P contact in the same column
    for (a, b) in zip(cn, cp):
        if a[1] == b[1] and a[1] not in ('gnd', 'vdd') and abs(a[0]-b[0]) < 1e-6: bars[a[1]] = a[0]
    # tracks (m2 centre y)
    T = dict(Q=1.6, cb_lo=6.5, CLK_lo=7.9, m=9.3, mi=10.7, cb_hi=12.1, CLK_hi=13.6, s=17.8)   # n3c: cb/m/mi/CLK_lo tracks moved 0.1 (V1.5 via1-contact, fp5.drc:47)
    def padpoly(gx, yc): box(c, 'poly', gx-0.2, yc-0.4, gx+0.6, yc+0.4); box(c, 'pcon', gx, yc-0.2, gx+CONT, yc+0.2); box(c, 'm1', gx-0.2, yc-0.4, gx+0.6, yc+0.4)
    def via(x, yc): box(c, 'v1', x, yc-0.2, x+CONT, yc+0.2); box(c, 'm1', x-0.2, yc-0.4, x+0.6, yc+0.4)
    def m1v(gx, y0, y1): box(c, 'm1', gx-0.2, y0, gx+0.6, y1)
    G = [x[0] for x in gn]                                          # column x: 0 A,1 D,2..3 cb/CLK,4 mi,5 mi,6,7,8 Q,9 s,10 m
    for i, (a, b) in enumerate(zip(gn, gp)):
        gx = a[0]
        if a[1] == b[1]: box(c, 'poly', gx, a[2]-GATE_EXT, gx+POLY_W, b[3]+GATE_EXT)
        else:
            nl = T['cb_lo'] if a[1] == 'cb' else T['CLK_lo']; ph = T['CLK_hi'] if b[1] == 'CLK' else T['cb_hi']
            box(c, 'poly', gx, a[2]-GATE_EXT, gx+POLY_W, nl+0.4); box(c, 'poly', gx, ph-0.4, gx+POLY_W, b[3]+GATE_EXT)
            padpoly(gx, nl); via(gx, nl); padpoly(gx, ph); via(gx, ph)
    # shared columns
    padpoly(G[0], 9.0); m1v(G[0], 7.6, 14.0); via(G[0], T['CLK_lo']); via(G[0], T['CLK_hi'])
    padpoly(G[1], 9.0)
    for i in (4, 5): padpoly(G[i], T['mi']); via(G[i], T['mi'])
    padpoly(G[8], 9.0); m1v(G[8], 1.2, 9.4); via(G[8], T['Q'])
    padpoly(G[9], 9.0); m1v(G[9], 8.6, 18.2); via(G[9], T['s'])
    padpoly(G[10], T['m']); via(G[10], T['m'])
    # bars
    cbx, mx, sx, qx, mix = bars['cb'], bars['m'], bars['s'], bars['Q'], bars['mi']
    for net, x in bars.items():
        y0 = 1.2 if net == 'Q' else min(v[2] for v in cn if v[0] == x); y1 = max(v[3] for v in cp if v[0] == x) if net != 's' else 18.4
        box(c, 'm1', x-ACT_ENC, y0, x+CONT+ACT_ENC, y1)
    via(cbx, T['cb_lo']); via(cbx, T['cb_hi']); via(mx, T['m']); via(sx, T['s']); via(qx, T['Q']); via(mix, T['mi'])
    # m2 trunks
    tr = {'cb_lo': (cbx, G[7]), 'CLK_lo': (G[0], G[6]), 'm': (mx, G[10]), 'mi': (G[4], mix), 'cb_hi': (cbx, G[6]), 'CLK_hi': (G[0], G[7]), 'Q': (G[8], qx), 's': (sx, G[9])}
    rects = []
    for k, (xa, xb) in tr.items():
        lo, hi = min(xa, xb), max(xa, xb); r = (lo-0.2, T[k]-0.4, hi+0.6, T[k]+0.4); box(c, 'm2', *r); rects.append(r)
    obs[name] = rects
    # lefchk: D pad raised to y 9.8 so a V1 can sit at y 9.4 clear (0.6) of the CLK metal2 trunk at 7.6-8.4
    box(c, 'm1', G[1]-0.2, 8.6, G[1]+0.6, 9.8)
    pin(name, c, 'CLK', G[0]-0.2, 7.6, G[0]+0.6, 10.0, 'INPUT'); pin(name, c, 'D', G[1]-0.2, 8.6, G[1]+0.6, 9.8, 'INPUT')
    pin(name, c, 'Q', qx-ACT_ENC, 7.6, qx+CONT+ACT_ENC, 16.4, 'OUTPUT')
    sp = DFF_SPICE.replace('DFFPOSX1', name)
    if small: sp = sp.replace('M0 vdd CLK cb vdd pfet w=8u', 'M0 vdd CLK cb vdd pfet w=4u').replace('M10 gnd CLK cb gnd nfet w=4u', 'M10 gnd CLK cb gnd nfet w=2u')
    sp_add(sp)
DFF_SPICE = """.subckt DFFPOSX1 CLK D Q vdd gnd
M0 vdd CLK cb vdd pfet w=8u l=0.4u
M1 a17 D vdd vdd pfet w=4u l=0.4u
M2 m CLK a17 vdd pfet w=4u l=0.4u
M3 a31 cb m vdd pfet w=4u l=0.4u
M4 vdd mi a31 vdd pfet w=4u l=0.4u
M5 mi m vdd vdd pfet w=4u l=0.4u
M6 a61 mi vdd vdd pfet w=4u l=0.4u
M7 s cb a61 vdd pfet w=4u l=0.4u
M8 a76 CLK s vdd pfet w=2u l=0.4u
M9 vdd Q a76 vdd pfet w=2u l=0.4u
M10 gnd CLK cb gnd nfet w=4u l=0.4u
M11 Q s vdd vdd pfet w=8u l=0.4u
M12 b17 D gnd gnd nfet w=2u l=0.4u
M13 m cb b17 gnd nfet w=2u l=0.4u
M14 b31 CLK m gnd nfet w=2u l=0.4u
M15 gnd mi b31 gnd nfet w=2u l=0.4u
M16 mi m gnd gnd nfet w=2u l=0.4u
M17 b61 mi gnd gnd nfet w=2u l=0.4u
M18 s CLK b61 gnd nfet w=2u l=0.4u
M19 b76 cb s gnd nfet w=2u l=0.4u
M20 gnd Q b76 gnd nfet w=2u l=0.4u
M21 Q s gnd gnd nfet w=4u l=0.4u
.ends"""

def latch():
    """LATCHX1: positive-level D latch (transparent for CLK=1).  Clock inverter (cb), clocked-inverter input stage D -> s (on for CLK=1), clocked keeper Q -> s (on for CLK=0), Q = INV(s).
    DFFPOSX1 slave-stage geometry (gate columns with metal2 trunks for the N/P clock mismatch), 12 transistors."""
    name = 'LATCHX1'; NY, PY = 3.2, 18.4; EX = 0.6; aw, ap = 2, 4
    def g(n, w, ex=EX): return ('g', n, w, ex)
    def cc(n, ex=EX): return ('c', n, None, ex)
    E = [0, .6, .6, 0, 0, .6, .6, 0, .6, .6, .6]
    N1 = [cc('cb', 0), g('CLK', aw), cc('gnd'), g('D', 2), g('CLK', 2), cc('s'), g('cb', 2), g('Q', 2), cc('gnd'), g('s', 4), cc('Q')]
    P1 = [cc('cb', 0), g('CLK', ap), cc('vdd'), g('D', 4), g('cb', 4), cc('s'), g('CLK', 2), g('Q', 2), cc('vdd'), g('s', 8), cc('Q')]
    N1 = [it[:3] + (e,) for it, e in zip(N1, E)]; P1 = [it[:3] + (e,) for it, e in zip(P1, E)]
    tmp = ly.create_cell('tmp_lat'); _, _, xe1 = dstrip(tmp, 'n', N1, 0.4, NY); ly.delete_cell(tmp.cell_index())
    W = (int((xe1+0.4)/SITE_W - 1e-9) + 1)*SITE_W
    c = new(name, W, well_y0=9.2)
    cn, gn, _ = dstrip(c, 'n', N1, 0.4, NY); cp, gp, _ = dstrip(c, 'p', P1, 0.4, PY)
    for (cx, net, y0, y1) in cn:
        if net == 'gnd': box(c, 'm1', cx-ACT_ENC, 0.0, cx+CONT+ACT_ENC, y1)
    for (cx, net, y0, y1) in cp:
        if net == 'vdd': box(c, 'm1', cx-ACT_ENC, y0, cx+CONT+ACT_ENC, H)
    bars = {}
    for (a, b) in zip(cn, cp):
        if a[1] == b[1] and a[1] not in ('gnd', 'vdd') and abs(a[0]-b[0]) < 1e-6: bars[a[1]] = a[0]
    T = dict(Q=1.6, cb_lo=6.4, CLK_lo=8.0, cb_hi=12.2, CLK_hi=13.6, s=17.8)
    def padpoly(gx, yc): box(c, 'poly', gx-0.2, yc-0.4, gx+0.6, yc+0.4); box(c, 'pcon', gx, yc-0.2, gx+CONT, yc+0.2); box(c, 'm1', gx-0.2, yc-0.4, gx+0.6, yc+0.4)
    def via(x, yc): box(c, 'v1', x, yc-0.2, x+CONT, yc+0.2); box(c, 'm1', x-0.2, yc-0.4, x+0.6, yc+0.4)
    def m1v(gx, y0, y1): box(c, 'm1', gx-0.2, y0, gx+0.6, y1)
    G = [x[0] for x in gn]                     # 0 CLK (inverter), 1 D, 2 N CLK / P cb, 3 N cb / P CLK, 4 Q, 5 s
    for i, (a, b) in enumerate(zip(gn, gp)):
        gx = a[0]
        if a[1] == b[1]: box(c, 'poly', gx, a[2]-GATE_EXT, gx+POLY_W, b[3]+GATE_EXT)
        else:
            nl = T['cb_lo'] if a[1] == 'cb' else T['CLK_lo']; ph = T['CLK_hi'] if b[1] == 'CLK' else T['cb_hi']
            box(c, 'poly', gx, a[2]-GATE_EXT, gx+POLY_W, nl+0.4); box(c, 'poly', gx, ph-0.4, gx+POLY_W, b[3]+GATE_EXT)
            padpoly(gx, nl); via(gx, nl); padpoly(gx, ph); via(gx, ph)
    padpoly(G[0], 9.0); m1v(G[0], 7.6, 14.0); via(G[0], T['CLK_lo']); via(G[0], T['CLK_hi'])
    padpoly(G[1], 9.0)
    padpoly(G[4], 9.0); m1v(G[4], 1.2, 9.4); via(G[4], T['Q'])
    padpoly(G[5], 9.0); m1v(G[5], 8.6, 18.2); via(G[5], T['s'])
    cbx, sx, qx = bars['cb'], bars['s'], bars['Q']
    for net, x in bars.items():
        y0 = 1.2 if net == 'Q' else min(v[2] for v in cn if v[0] == x); y1 = max(v[3] for v in cp if v[0] == x) if net != 's' else 18.4
        box(c, 'm1', x-ACT_ENC, y0, x+CONT+ACT_ENC, y1)
    via(cbx, T['cb_lo']); via(cbx, T['cb_hi']); via(sx, T['s']); via(qx, T['Q'])
    tr = {'cb_lo': (cbx, G[3]), 'CLK_lo': (G[0], G[2]), 'cb_hi': (cbx, G[2]), 'CLK_hi': (G[0], G[3]), 'Q': (G[4], qx), 's': (sx, G[5])}
    rects = []
    for k, (xa, xb) in tr.items():
        lo, hi = min(xa, xb), max(xa, xb); r = (lo-0.2, T[k]-0.4, hi+0.6, T[k]+0.4); box(c, 'm2', *r); rects.append(r)
    obs[name] = rects
    box(c, 'm1', G[1]-0.2, 8.6, G[1]+0.6, 9.8)
    pin(name, c, 'CLK', G[0]-0.2, 7.6, G[0]+0.6, 10.0, 'INPUT'); pin(name, c, 'D', G[1]-0.2, 8.6, G[1]+0.6, 9.8, 'INPUT')
    pin(name, c, 'Q', qx-ACT_ENC, 7.6, qx+CONT+ACT_ENC, 16.4, 'OUTPUT')
    sp_add(""".subckt LATCHX1 CLK D Q vdd gnd
M0 vdd CLK cb vdd pfet w=4u l=0.4u
M1 a61 D vdd vdd pfet w=4u l=0.4u
M2 s cb a61 vdd pfet w=4u l=0.4u
M3 a76 CLK s vdd pfet w=2u l=0.4u
M4 vdd Q a76 vdd pfet w=2u l=0.4u
M5 Q s vdd vdd pfet w=8u l=0.4u
M6 gnd CLK cb gnd nfet w=2u l=0.4u
M7 b61 D gnd gnd nfet w=2u l=0.4u
M8 s CLK b61 gnd nfet w=2u l=0.4u
M9 b76 cb s gnd nfet w=2u l=0.4u
M10 gnd Q b76 gnd nfet w=2u l=0.4u
M11 Q s gnd gnd nfet w=4u l=0.4u
.ends""")

# ---- N0/N1 cell list ---------------------------------------------------------------------------------------------
NCELLS = os.environ.get('NCELLS', 'INVX1').split(',')
for k in (1, 2):
    if 'FILL' + ('' if k == 1 else str(k)) in NCELLS: fill(k)
if 'TIEHI' in NCELLS: tie(True)
if 'TIELO' in NCELLS: tie(False)
if 'INVX1' in NCELLS: inv(1)
if 'INVX2' in NCELLS: inv(2)
if 'NAND2X1' in NCELLS: nand2()
if 'NOR2X1' in NCELLS: nor2()
if 'BUFX2' in NCELLS: bufx2()
if 'DFFPOSX1' in NCELLS: dff('a')
if 'LATCHX1' in NCELLS: latch()

here = os.path.dirname(os.path.abspath(globals().get('__file__', 'x')))
outd = globals().get('out', here)
HP = H*SCALE; RAILP = RAIL*SCALE
ly.write(os.path.join(outd, 'fb5n_cells.gds'))
open(os.path.join(outd, 'fb5n_cells.spice'), 'w').write('* FB5 native cells (schematic of the generated layouts)\n' + '\n'.join(spice) + '\n')
lef = ['# FB5 native cells (fb5n) - LEF skeleton from gen_cells.py (signal pins only)', 'VERSION 5.8 ;']
for n, m in meta.items():
    Wp = m['W']*SCALE
    lef += [f"MACRO {n}", "  CLASS CORE ;", f"  ORIGIN 0 0 ;", f"  SIZE {Wp:.3f} BY {HP:.3f} ;", "  SYMMETRY X Y ;", "  SITE core ;"]
    for t, d, r in m['pins']:
        r = [v*SCALE for v in r]
        lef += [f"  PIN {t}", f"    DIRECTION {d} ;", "    PORT", "      LAYER metal1 ;", f"        RECT {r[0]:.3f} {r[1]:.3f} {r[2]:.3f} {r[3]:.3f} ;", "    END", f"  END {t}"]
    for t, y, u in (('gnd', 0.0, 'GROUND'), ('vdd', HP, 'POWER')):
        lef += [f"  PIN {t}", "    DIRECTION INOUT ;", f"    USE {u} ;", "    PORT", "      LAYER metal1 ;", f"        RECT 0.000 {y-RAILP/2:.3f} {Wp:.3f} {y+RAILP/2:.3f} ;", "    END", f"  END {t}"]
    lef.append(f"END {n}\n")
open(os.path.join(outd, 'fb5n_cells.lef'), 'w').write('\n'.join(lef) + '\nEND LIBRARY\n')
print('cells:', {n: round(m['W']*SCALE, 3) for n, m in meta.items()}, 'H', HP)
_l = os.path.join(outd, 'fb5n_cells.lef'); _g = os.path.join(outd, 'fb5n_cells.gds')
if os.system(f'klayout -b -zz -r {here}/lefchk/lef_from_gds.py -rd gds={_g} -rd lef={_l} -rd out={_l}.new') == 0: os.replace(_l + '.new', _l)
