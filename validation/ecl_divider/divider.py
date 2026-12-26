#!/usr/bin/env python3
"""FB5 validation circuit 2: static ECL 2:1 master-slave toggle flip-flop (stage of a SiGe static frequency divider).
Topology after Soenmez et al., GeMiC 2005 (0.8 um SiGe HBT static divider): two ECL D-latches in a ring, each latch =
reading pair + latching (cross-coupled) pair, a clocked current switch below them, collector load resistors RL, one feedback
emitter follower per latch, resistor current sources (no mirrors).  Component values are chosen here, not taken from the paper.
Step 0: netlist generator + DC operating point only.  research PDK.

usage: divider.py lock        steps 3/4: lock check, clock at FCLK, amplitude ACLK (CLK_SE=1: single-ended drive, complement at DC), VCLK as in 'so'; prints one CSV line
       divider.py so          step 2: free-running oscillation (clock off), prints one CSV line (RL,IEE_mA,CPAR_fF,status,f_SO_GHz,ncross,Qpp_mV,SEpp_mV,I_mA,P_mW,jitter_%,amp_early,amp_late,VCLK,RTAIL); env TSTOP DT KICK SO_TMP
       divider.py tran        step 1: transient, prints f(Q), swing, CM, per-device VCE/VBC extremes, supply power (tran.txt, tran_q.csv)
       divider.py gen [out.cir]    write the netlist (default: netlists/divider.cir)
       divider.py op              generate netlist with .op and run ngspice, print the operating-point table
env:   RL (ohm, 250) IEE (A per latch, 1e-3) IFOL (A per follower, 0.5e-3) VCC (3.3; 4.0 option) CPAR (F per node, 0)
       AE (emitter area multiplier, 1) MODEL (gp = fb5npn_hp (default) | vbic = fb5npn_hp_v | a model name such as fb5npn_hb, fb5npn_hb_v) VCLK (clock DC level, auto)
       FCLK (Hz, 10e9) ACLK (single-ended-equivalent peak amplitude per phase, V, 0.2) CLK_ON (1 = sine, 0 = DC only)
       RESCORNER (res_typ | res_low | res_high)
       tran: NCYC (clock cycles, 40) PTS (points per clock period, 50) KICK (V initial imbalance on master outputs, 0.15)"""
import sys, os, subprocess, re
HERE = os.path.dirname(os.path.abspath(__file__)); FB5 = os.path.abspath(os.path.join(HERE, '..', '..'))
NGS = os.environ.get('NGSPICE') or 'ngspice'
E = os.environ.get
RL = float(E('RL', '250')); IEE = float(E('IEE', '1e-3')); IFOL = float(E('IFOL', '0.5e-3'))
VCC = float(E('VCC', '3.3')); CPAR = float(E('CPAR', '0')); AE = float(E('AE', '1'))
MODEL = {'gp': 'fb5npn_hp', 'vbic': 'fb5npn_hp_v'}.get(E('MODEL', 'fb5npn_hp').lower(), E('MODEL', 'fb5npn_hp'))  # MODEL=gp|vbic or a model name
FCLK = float(E('FCLK', '10e9')); ACLK = float(E('ACLK', '0.2'))
CLK_ON = int(E('CLK_ON', '1')); CLK_SE = int(E('CLK_SE', '0')); CORNER = E('RESCORNER', 'res_typ')
VBE = 0.85                                   # design estimate of Vbe at ~1 mA/unit (checked by .op)
SWING = RL * IEE                             # single-ended collector swing (V)
SWING_NOM = 0.25 if (len(sys.argv) > 1 and sys.argv[1] in ('so', 'lock')) else SWING   # so mode: bias levels fixed at a nominal 250 mV swing (decoupled from RL)
VFOL = VCC - SWING_NOM / 2 - VBE                 # follower output level (high-side-low average)
VDEM = VFOL - VBE                            # data-pair emitter level
VCLK = float(E('VCLK', f'{VDEM - 0.35:.3f}'))  # clock-switch base DC level: leaves ~0.35 V VCE on the clock switch (not saturated)
RTAIL = (VCLK - VBE) / IEE                   # resistor current source of each latch
RFOL = VFOL / IFOL                           # follower resistor current source

def q(name, c, b, e, m=None):
    m = m or MODEL
    return f"{name} {c} {b} {e} 0 {'dt_'+name+' ' if m.endswith('_v') else ''}{m} area={AE}\n"

def latch(n, inp, inn, outp, outn, fp, fn, clk_read, clk_hold):
    """one ECL D-latch. inp/inn: data (from previous follower pair), outp/outn: collector nodes, fp/fn: follower outputs
    (fed to the latching pair of the same latch and, outside, to the next stage). clk_read: transparent phase."""
    s = f"* latch {n}\n"
    s += q(f"Q{n}R1", outn, inp, f"{n}er", ) + q(f"Q{n}R2", outp, inn, f"{n}er")      # reading pair
    s += q(f"Q{n}L1", outn, fp, f"{n}el") + q(f"Q{n}L2", outp, fn, f"{n}el")          # latching pair (cross-coupled via followers)
    s += q(f"Q{n}CR", f"{n}er", clk_read[0], f"{n}t") + q(f"Q{n}CR2", f"{n}el", clk_read[1], f"{n}t")  # clocked current switch
    s += f"R{n}T {n}t 0 {RTAIL:.6g}\n"
    s += f"R{n}LP vcc {outp} {RL:.6g}\nR{n}LN vcc {outn} {RL:.6g}\n"
    s += q(f"Q{n}FP", 'vcc', outp, fp) + f"R{n}FP {fp} 0 {RFOL:.6g}\n"                 # one feedback emitter follower per latch (per side)
    s += q(f"Q{n}FN", 'vcc', outn, fn) + f"R{n}FN {fn} 0 {RFOL:.6g}\n"
    return s

def netlist(analysis='.op'):
    s = f"""* FB5 ECL 2:1 static master-slave toggle FF: RL={RL:g} IEE={IEE:g} VCC={VCC:g} AE={AE:g} {MODEL} CPAR={CPAR:g}
.include {FB5}/models/fb5_hbt.lib
.include {FB5}/models/fb5_hbt_vbic.lib
.lib {FB5}/passives/fb5_passives.lib {CORNER}
VCC vcc 0 {VCC:g}
* differential clock placeholder (sine around VCLK); CLK_ON=0 gives DC only
VCKP clk 0 dc {VCLK:g} {'sin(%g %g %g)' % (VCLK, ACLK, FCLK) if CLK_ON else ''}
VCKN clkb 0 dc {VCLK:g} {'sin(%g %g %g 0 0 180)' % (VCLK, ACLK, FCLK) if (CLK_ON and not CLK_SE) else ''}
"""
    # master M: transparent when clk high; slave S: transparent when clkb high. Toggle: S followers crossed back into M data.
    s += latch('M', 'sfn', 'sfp', 'mop', 'mon', 'mfp', 'mfn', ('clk', 'clkb'), None)
    s += latch('S', 'mfp', 'mfn', 'sop', 'son', 'sfp', 'sfn', ('clkb', 'clk'), None)
    if CPAR:
        for n in ['mop', 'mon', 'sop', 'son', 'mfp', 'mfn', 'sfp', 'sfn', 'Mer', 'Mel', 'Ser', 'Sel']:
            s += f"CP_{n} {n} 0 {CPAR:g}\n"
    return s + analysis + "\n.end\n"

def devices():
    return [l.split()[0] for l in netlist().splitlines() if re.match(r'Q[MS]', l)]

def op_analysis():
    d = devices()
    nodes = ['mop', 'mon', 'sop', 'son', 'mfp', 'mfn', 'sfp', 'sfn', 'Mer', 'Mel', 'Mt', 'Ser', 'Sel', 'St', 'clk']
    return ".control\nset noaskquit\nop\n" + "print " + ' '.join(f"v({n})" for n in nodes) + "\n" + \
           "print " + ' '.join(f"@{x.lower()}[ic]" for x in d) + "\n" + \
           "print " + ' '.join(f"@{x.lower()}[ib]" for x in d) + "\n" + "print -i(vcc)\n.endc"

def gen(path=None):
    path = path or os.path.join(HERE, 'netlists', 'divider.cir'); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(netlist('')); return path

def op():
    d = os.path.join(HERE, 'netlists'); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'divider_op.cir')
    open(p, 'w').write(netlist(op_analysis()))
    env = dict(os.environ, OMP_WAIT_POLICY='passive')
    r = subprocess.run(['nice', '-n', '19', NGS, '-b', p], capture_output=True, text=True, env=env, timeout=600)
    out = r.stdout + r.stderr; open(os.path.join(d, 'divider_op.log'), 'w').write(out)
    val = {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r'^(\S+)\s*=\s*(\S+)\s*$', out, re.M)
           if re.match(r'[-+0-9.eE]+$', m.group(2))}
    print(f"VCC={VCC} RL={RL} IEE={IEE*1e3:.3f} mA AE={AE} {MODEL}; design: swing {SWING*1e3:.0f} mV, VCLK {VCLK:.3f}, RTAIL {RTAIL:.0f}, RFOL {RFOL:.0f}")
    def v(n): return val.get(f"v({n.lower()})", float('nan'))
    for x in devices():
        c = val.get(f"@{x.lower()}[ic]", float('nan')); b = val.get(f"@{x.lower()}[ib]", float('nan'))
        print(f"{x:7s} Ic {c*1e3:7.3f} mA  Ib {b*1e6:7.1f} uA")
    for n in ['mop', 'mon', 'sop', 'son', 'mfp', 'mfn', 'sfp', 'sfn', 'Mer', 'Mel', 'Mt', 'Ser', 'Sel', 'St', 'clk']:
        print(f"v({n}) = {v(n):.4f}")
    print(f"Icc total = {val.get('-i(vcc)', -val.get('i(vcc)', float('nan')))*1e3:.3f} mA")
    if 'error' in out.lower() and 'v(mop)' not in val: print(out[-1500:])

def tran():
    ncyc = int(E('NCYC', '40')); pts = int(E('PTS', '50')); kick = float(E('KICK', '0.15')); T = 1 / FCLK
    d = os.path.join(HERE, 'netlists'); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'divider_tran.cir')
    nodes = ['mop', 'mon', 'sop', 'son', 'mfp', 'mfn', 'sfp', 'sfn', 'Mer', 'Mel', 'Mt', 'Ser', 'Sel', 'St', 'clk', 'clkb']
    raw = os.path.join(E('TMPDIR_RAW', '/tmp'), 'divider_tran.raw.txt')
    # startup kick: initial condition with unequal master collector voltages (symmetric state is a metastable fixed point)
    ic = f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-SWING:g}\n"
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic}.control\nset noaskquit\n"
           f"tran {T/pts:.4g} {ncyc*T:.4g} 0 {T/pts:.4g}\n"
           f"wrdata {raw} " + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    env = dict(os.environ, OMP_WAIT_POLICY='passive')
    r = subprocess.run(['nice', '-n', '19', NGS, '-b', p], capture_output=True, text=True, env=env, timeout=1500)
    open(os.path.join(d, 'divider_tran.log'), 'w').write(r.stdout + r.stderr)
    import numpy as np
    a = np.loadtxt(raw); t = a[:, 0]; V = {n: a[:, 1 + 2 * i] for i, n in enumerate(nodes)}; icc = -a[:, 1 + 2 * len(nodes)]
    m = t > t[-1] * 0.5                                    # second half = settled
    q = V['sop'] - V['son']; out = []
    def cross(sig, tt):                                    # rising zero crossings (linear interp)
        i = np.where((sig[:-1] < 0) & (sig[1:] >= 0))[0]; return tt[i] - sig[i] * (tt[i + 1] - tt[i]) / (sig[i + 1] - sig[i])
    cr = cross(q, t); cr = cr[cr > t[-1] * 0.4]; ck = cross(V['clk'] - V['clkb'], t); ck = ck[ck > t[-1] * 0.4]
    fq = 1 / np.mean(np.diff(cr)) if len(cr) > 2 else float('nan'); fc = 1 / np.mean(np.diff(ck))
    out.append(f"VCC={VCC} RL={RL} IEE={IEE*1e3:.3f} mA IFOL={IFOL*1e3:.2f} mA AE={AE} {MODEL} CPAR={CPAR:g} FCLK={FCLK/1e9:g} GHz ACLK={ACLK} V/phase KICK={kick}")
    out.append(f"clock f = {fc/1e9:.3f} GHz; Q crossings in settled half: {len(cr)}; f(Q) = {fq/1e9:.3f} GHz; ratio fclk/fQ = {fc/fq:.3f}")
    for n, a_, b_ in [('Q (sop-son)', 'sop', 'son'), ('master (mop-mon)', 'mop', 'mon')]:
        dv = V[a_] - V[b_]; out.append(f"{n}: differential p-p {(dv[m].max()-dv[m].min())*1e3:.0f} mV; single-ended p-p {(V[a_][m].max()-V[a_][m].min())*1e3:.0f} mV; CM mean {np.mean((V[a_][m]+V[b_][m])/2):.3f} V")
    out.append(f"high level {max(V['sop'][m].max(),V['son'][m].max()):.3f} V, low level {min(V['sop'][m].min(),V['son'][m].min()):.3f} V (design swing RL*IEE = {SWING*1e3:.0f} mV)")
    out.append("device       VCEmin  VCEmax  VBCmin  VBCmax  (V, settled half)")
    worst = (9, None)
    for l in netlist().splitlines():
        w = l.split()
        if w and re.match(r'Q[MS]', w[0]):
            g = lambda n: np.zeros_like(t) + (VCC if n == 'vcc' else 0) if n in ('vcc', '0') else V[n]
            vce = g(w[1]) - g(w[3]); vbc = g(w[2]) - g(w[1])
            out.append(f"{w[0]:8s} {vce[m].min():8.3f}{vce[m].max():8.3f}{vbc[m].min():8.3f}{vbc[m].max():8.3f}")
    out.append(f"supply current: mean {np.mean(icc[m])*1e3:.3f} mA, power {np.mean(icc[m])*VCC*1e3:.2f} mW (VCC {VCC:g} V)")
    txt = '\n'.join(out); print(txt); open(os.path.join(HERE, 'tran.txt'), 'w').write(txt + '\n')
    k = np.where(m)[0]; k = k[:int(8 * pts)]                 # 8 settled clock cycles, decimated, small CSV
    with open(os.path.join(HERE, 'tran_q.csv'), 'w') as f:
        f.write('t_ns,clk_diff,q_diff,master_diff\n')
        for i in k[::2]: f.write(f"{t[i]*1e9:.4f},{V['clk'][i]-V['clkb'][i]:.4f},{q[i]:.4f},{V['mop'][i]-V['mon'][i]:.4f}\n")

def so():
    """free-running (clock off) oscillation: f_SO from zero crossings of Q in the settled part, swing, power. One CSV line."""
    import numpy as np
    tstop = float(E('TSTOP', '60e-9')); dt = float(E('DT', '1e-12')); kick = float(E('KICK', '0.15'))
    d = os.path.join(E('SO_TMP', '/tmp'), f"so_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'so.cir'); raw = os.path.join(d, 'so.raw')
    ic = f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-SWING:g}\n"
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic}.control\nset noaskquit\n"
           f"tran {dt:.4g} {tstop:.4g} 0 {dt:.4g}\nwrdata {raw} v(sop) v(son) v(mop) v(mon) i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    a = np.loadtxt(raw); t = a[:, 0]; q = a[:, 1] - a[:, 3]; qm = a[:, 5] - a[:, 7]; icc = -a[:, 9]
    def amp(sig, lo, hi):
        k = (t > lo * t[-1]) & (t <= hi * t[-1]); return (sig[k].max() - sig[k].min())
    m = t > 0.5 * t[-1]; qq = q - 0.5 * (q[m].max() + q[m].min())
    i = np.where((qq[:-1] < 0) & (qq[1:] >= 0))[0]; i = i[t[i] > 0.5 * t[-1]]
    cr = t[i] - qq[i] * (t[i + 1] - t[i]) / (qq[i + 1] - qq[i])
    a1, a2 = amp(q, 0.2, 0.4), amp(q, 0.8, 1.0)
    fso = 1 / np.mean(np.diff(cr)) if len(cr) > 3 and a2 > 0.1 else float('nan')
    jit = np.std(np.diff(cr)) / np.mean(np.diff(cr)) if len(cr) > 3 else float('nan')
    status = 'osc' if (a2 > 0.1 and fso == fso) else 'no-osc'
    sw_se = (a[m, 1].max() - a[m, 1].min())
    print(f"{RL:g},{IEE*1e3:g},{CPAR*1e15:g},{status},{fso/1e9:.3f},{len(cr)},{a2*1e3:.0f},{sw_se*1e3:.0f},{np.mean(icc[m])*1e3:.3f},{np.mean(icc[m])*VCC*1e3:.2f},{jit*100:.2f},{a1*1e3:.0f},{a2*1e3:.0f},{VCLK:.3f},{RTAIL:.0f}")
    import shutil; shutil.rmtree(d, ignore_errors=True)

def lock():
    """steps 3/4: divide-by-2 lock check. CSV: FCLK_GHz,ACLK_V,dBm,locked,ratio,nout,maxdev_pct,Qpp_diff_mV,SEpp_mV,maxVBC_fol_V,maxVBC_all_V,minVCE_V,P_mW"""
    import numpy as np, shutil
    ncyc = int(E('NCYC', '90')); pts = int(E('PTS', '25')); kick = float(E('KICK', '0.15')); T = 1 / FCLK
    d = os.path.join(E('SO_TMP', '/tmp'), f"lock_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'l.cir'); raw = os.path.join(d, 'l.raw')
    nodes = ['mop', 'mon', 'sop', 'son', 'mfp', 'mfn', 'sfp', 'sfn', 'Mer', 'Mel', 'Mt', 'Ser', 'Sel', 'St', 'clk', 'clkb']
    ic = f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-SWING:g}\n"
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic}.control\nset noaskquit\n"
           f"tran {T/pts:.4g} {ncyc*T:.4g} 0 {T/pts:.4g}\nwrdata {raw} " + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    a = np.loadtxt(raw); t = a[:, 0]; V = {n: a[:, 1 + 2 * i] for i, n in enumerate(nodes)}; icc = -a[:, 1 + 2 * len(nodes)]
    m = t > t[-1] * 0.5; q = V['sop'] - V['son']
    qq = q - 0.5 * (q[m].max() + q[m].min())
    i = np.where((qq[:-1] < 0) & (qq[1:] >= 0))[0]; i = i[t[i] > 0.5 * t[-1]]
    cr = t[i] - qq[i] * (t[i + 1] - t[i]) / (qq[i + 1] - qq[i]); df = np.diff(cr)
    qpp = q[m].max() - q[m].min()
    n = len(cr)
    ratio = (1 / T) / (1 / np.mean(df)) if n > 3 else float('nan')
    dev = float(np.max(np.abs(df / (2 * T) - 1))) if n > 3 else float('nan')
    ok = n >= 12 and qpp > 0.1 and abs(ratio - 2) < 0.01 and dev < 0.1
    vbcf = -9; vbca = -9; vcemin = 9
    for l in netlist().splitlines():
        w = l.split()
        if w and re.match(r'Q[MS]', w[0]):
            g = lambda x: np.zeros_like(t) + (VCC if x == 'vcc' else 0) if x in ('vcc', '0') else V[x]
            vbc = (g(w[2]) - g(w[1]))[m].max(); vce = (g(w[1]) - g(w[3]))[m].min()
            vbca = max(vbca, vbc); vcemin = min(vcemin, vce)
            if re.match(r'Q[MS]F', w[0]): vbcf = max(vbcf, vbc)
    amp = ACLK; dbm = 10 * np.log10(amp ** 2 / 100 * 1e3)
    print(f"{FCLK/1e9:g},{amp:.5g},{dbm:.2f},{int(ok)},{ratio:.4f},{n},{dev*100:.1f},{qpp*1e3:.0f},{(V['sop'][m].max()-V['sop'][m].min())*1e3:.0f},{vbcf:.3f},{vbca:.3f},{vcemin:.3f},{np.mean(icc[m])*VCC*1e3:.2f}")
    shutil.rmtree(d, ignore_errors=True)

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'gen'
    if cmd == 'gen': print(gen(sys.argv[2] if len(sys.argv) > 2 else None))
    elif cmd == 'op': op()
    elif cmd == 'tran': tran()
    elif cmd == 'so': so()
    elif cmd == 'lock': lock()
    else: sys.exit(__doc__)
