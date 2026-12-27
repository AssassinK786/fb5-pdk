#!/usr/bin/env python3
"""FB5 ECL divider: 16:1 chain of four 2:1 toggle stages (fclk/fout = 16), built on divider.py (stage 1 + models) and the step-6 coupling.
stage 1 (RL 250, IEE 1 mA) -> [follower buffer, IBUF] -> 100 fF DC block + 10 k bias to VCLK -> stage 2 (RL2, IEE2 0.6 mA) -> same coupling -> stage 3 -> stage 4;
stage 4 slave followers drive CPAD (100 fF) + RLOAD (50 ohm to VTERM) on both outputs (LOAD=1). BUF=1 (default here) puts an emitter-follower buffer between stages.
usage: div16.py lock | sens [f1,f2,..] | so | gen [file] ; env as divider.py/cascade.py (CPAR 10e-15 and CLK_SE=1 are the defaults of 'sens'/'lock' runs) plus
  IEE2 IEE3 IEE4 (A, 0.6e-3), RL2 RL3 RL4 (250), CDC RB1 BUF (1) IBUF LOAD CPAD RLOAD VTERM NCYC (480) PTS (25) DECOUPLE (1: stage k+1 clock bases held at DC, buffer loaded by DCAP instead; used by 'so' to get each stage's own f_SO in its loading)
  NST (4: number of stages, 2-4)"""
import sys, os, subprocess, re, math, tempfile
if len(sys.argv) > 1 and sys.argv[1] in ('sens', 'gen', 'so'): sys.argv_orig = list(sys.argv); sys.argv[1] = 'lock'
import divider as D
E = os.environ.get
NST = int(E('NST', '4'))
IEEk = {2: float(E('IEE2', '0.6e-3')), 3: float(E('IEE3', '0.6e-3')), 4: float(E('IEE4', '0.6e-3'))}
RLk = {2: float(E('RL2', '250')), 3: float(E('RL3', '250')), 4: float(E('RL4', '250'))}
CDC = float(E('CDC', '100e-15')); RB1 = float(E('RB1', '10e3')); BUF = int(E('BUF', '1')); IBUF = float(E('IBUF', '0.5e-3'))
CDCk = {k: float(E(f'CDC{k}', E('CDC', '100e-15'))) for k in (2, 3, 4)}; RBk = {k: float(E(f'RB{k}', E('RB1', '10e3'))) for k in (2, 3, 4)}
S1CKA = float(E('S1CKA', '1'))      # area of the four stage-1 clock-switch transistors (default = D.AE, unchanged)
CKBUF = float(E('CKBUF', '0'))      # A: emitter follower between the clock source and the stage-1 clock bases (0 = none, committed default)
CKRS = float(E('CKRS', '0'))        # ohm: series source resistance into each stage-1 clock base (0 = ideal source, committed default)
CKAF = float(E('CKAF', '1'))        # area of the stage-1 clock follower(s)
S1LA = float(E('S1LA', '1'))      # step 4: area of the stage-1 reading (data) pairs QMR1/2, QSR1/2
S1XA = float(E('S1XA', '1'))      # area of the stage-1 cross-coupled (latching) pairs QML1/2, QSL1/2
S1FA = float(E('S1FA', '1'))      # area of the stage-1 feedback followers QMFP/FN, QSFP/FN
IFOL1 = float(E('IFOL1', '0'))    # A: stage-1 follower current (0 = default D.IFOL, unchanged); stage 2-4 followers keep D.IFOL
IEE1 = float(E('IEE1', '0'))      # A: stage-1 tail current (0 = D.IEE); RL1 likewise
RL1 = float(E('RL1', '0'))
OBUF = float(E('OBUF', '0'))   # A: extra follower between stage 4 slaves and the pad/50 ohm load (0 = none, committed default)
LOAD = int(E('LOAD', '1')); CPAD = float(E('CPAD', '100e-15')); RLOAD = float(E('RLOAD', '50')); VTERM = float(E('VTERM', f'{D.VFOL:.3f}'))
DECOUPLE = int(E('DECOUPLE', '0')); DCAP = float(E('DCAP', '45e-15'))
VCC = D.VCC
DTN = lambda n: ('dt_' + n + ' ') if D.MODEL.endswith('_v') else ''

def fol(k):   # slave follower nodes of stage k (outputs that feed the next stage)
    return ('sfp', 'sfn') if k == 1 else (f'b{k}fp', f'b{k}fn')
def core(k):  # slave collector nodes (stage output Q)
    return ('sop', 'son') if k == 1 else (f'b{k}op', f'b{k}on')

def netlist(analysis=''):
    s = D.netlist('').rsplit('.end', 1)[0]
    if S1CKA != 1:
        for n in ('QMCR', 'QMCR2', 'QSCR', 'QSCR2'): s = re.sub(rf'^({n} .*area=)\S+', rf'\g<1>{S1CKA:g}', s, flags=re.M)
    for nm, ar in (('QMR1 QMR2 QSR1 QSR2', S1LA), ('QML1 QML2 QSL1 QSL2', S1XA), ('QMFP QMFN QSFP QSFN', S1FA)):
        if ar != 1:
            for n in nm.split(): s = re.sub(rf'^({n} .*area=)\S+', rf'\g<1>{ar:g}', s, flags=re.M)
    if IFOL1:
        for n in ('RMFP', 'RMFN', 'RSFP', 'RSFN'): s = re.sub(rf'^({n} \S+ 0 )\S+', rf'\g<1>{D.VFOL/IFOL1:.6g}', s, flags=re.M)
    if IEE1:
        for n in ('RMT', 'RST'): s = re.sub(rf'^({n} \S+ 0 )\S+', rf'\g<1>{(D.VCLK-D.VBE)/IEE1:.6g}', s, flags=re.M)
    if RL1:
        for n in ('RMLP', 'RMLN', 'RSLP', 'RSLN'): s = re.sub(rf'^({n} \S+ \S+ )\S+', rf'\g<1>{RL1:g}', s, flags=re.M)
    if CKBUF or CKRS:
        off = D.VBE if CKBUF else 0.0; v0 = D.VCLK + off
        s = re.sub(r'^VCKP .*\n', '', s, flags=re.M); s = re.sub(r'^VCKN .*\n', '', s, flags=re.M)
        s += f"VCKP ckip 0 dc {v0:g} " + ('sin(%g %g %g)' % (v0, D.ACLK, D.FCLK) if D.CLK_ON else '') + "\n"
        s += f"VCKN ckin 0 dc {v0:g} " + ('sin(%g %g %g 0 0 180)' % (v0, D.ACLK, D.FCLK) if (D.CLK_ON and not D.CLK_SE) else '') + "\n"
        for x, nm in (('p', 'clk'), ('n', 'clkb')):
            src = f'cki{x}' if not CKRS else f'ckr{x}'
            if CKRS: s += f"RCKS{x} cki{x} {src} {CKRS:g}\n"
            if CKBUF: s += f"QCKB{x} vcc {src} {nm} 0 {D.MODEL} area={CKAF:g}\nRCKB{x} {nm} 0 {D.VCLK/CKBUF:.6g}\n"
            else: s += f"RCKW{x} {src} {nm} 0.001\n"
    for k in range(2, NST + 1):
        save = (D.RL, D.RTAIL); D.RL = RLk[k]; D.RTAIL = (D.VCLK - D.VBE) / IEEk[k]
        A, B = f'A{k}', f'B{k}'; cp, cn = f'c{k}p', f'c{k}n'
        s += f"* ---- stage {k} ----\n"
        s += D.latch(A, f'b{k}fn', f'b{k}fp', f'a{k}op', f'a{k}on', f'a{k}fp', f'a{k}fn', (cp, cn), None)
        s += D.latch(B, f'a{k}fp', f'a{k}fn', f'b{k}op', f'b{k}on', f'b{k}fp', f'b{k}fn', (cn, cp), None)
        D.RL, D.RTAIL = save
        a, b = fol(k - 1)
        if BUF:
            s += (f"QBUFP{k} vcc {a} bufp{k} 0 {DTN(f'QBUFP{k}')}{D.MODEL} area={D.AE}\nQBUFN{k} vcc {b} bufn{k} 0 {DTN(f'QBUFN{k}')}{D.MODEL} area={D.AE}\n"
                  f"RBUFP{k} bufp{k} 0 {(D.VFOL-D.VBE)/IBUF:.6g}\nRBUFN{k} bufn{k} 0 {(D.VFOL-D.VBE)/IBUF:.6g}\n")
            a, b = f'bufp{k}', f'bufn{k}'
        s += f"VB{k} vb{k} 0 dc {D.VCLK:g}\n"
        if DECOUPLE:   # stage k clock bases at DC; the buffer output sees DCAP (stand-in for the stage-k clock-switch base capacitance) through the DC block
            s += f"CDC{k}P {a} x{k}p {CDC:g}\nCDC{k}N {b} x{k}n {CDC:g}\nCX{k}P x{k}p 0 {DCAP:g}\nCX{k}N x{k}n 0 {DCAP:g}\nRX{k}P vb{k} x{k}p {RB1:g}\nRX{k}N vb{k} x{k}n {RB1:g}\n"
            s += f"RC{k}P vb{k} {cp} 1\nRC{k}N vb{k} {cn} 1\n"
        else:
            s += f"CDC{k}P {a} {cp} {CDCk[k]:g}\nCDC{k}N {b} {cn} {CDCk[k]:g}\nRB{k}P vb{k} {cp} {RBk[k]:g}\nRB{k}N vb{k} {cn} {RBk[k]:g}\n"
        if D.CPAR:
            for n in [f'a{k}op', f'a{k}on', f'b{k}op', f'b{k}on', f'a{k}fp', f'a{k}fn', f'b{k}fp', f'b{k}fn', f'A{k}er', f'A{k}el', f'B{k}er', f'B{k}el']:
                s += f"CP_{n} {n} 0 {D.CPAR:g}\n"
    if LOAD:
        fp, fn = fol(NST)
        if OBUF:
            s += (f"QOBP vcc {fp} obp 0 {DTN('QOBP')}{D.MODEL} area={D.AE}\nQOBN vcc {fn} obn 0 {DTN('QOBN')}{D.MODEL} area={D.AE}\n"
                  f"ROBP obp 0 {(D.VFOL-D.VBE)/OBUF:.6g}\nROBN obn 0 {(D.VFOL-D.VBE)/OBUF:.6g}\n")
            fp, fn = 'obp', 'obn'
        s += f"VTERM vterm 0 dc {VTERM:g}\nCPADP {fp} 0 {CPAD:g}\nRLDP {fp} vterm {RLOAD:g}\nCPADN {fn} 0 {CPAD:g}\nRLDN {fn} vterm {RLOAD:g}\n"
    return s + analysis + "\n.end\n"

def ic(kick):
    s = f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-D.SWING:g} "
    for k in range(2, NST + 1):
        s += f"v(a{k}op)={VCC:g} v(a{k}on)={VCC-kick:g} v(b{k}op)={VCC:g} v(b{k}on)={VCC-RLk[k]*IEEk[k]:g} "
    return s + "\n"

def gen(path=None):
    path = path or os.path.join(D.HERE, 'netlists', 'div16.cir'); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(netlist('').replace(D.FB5, '<fb5>')); return path

def periods(t, sig, m):
    import numpy as np
    qq = sig - 0.5 * (sig[m].max() + sig[m].min())
    i = np.where((qq[:-1] < 0) & (qq[1:] >= 0))[0]; i = i[t[i] > 0.5 * t[-1]]
    cr = t[i] - qq[i] * (t[i + 1] - t[i]) / (qq[i + 1] - qq[i]); return np.diff(cr)

def lock():
    """CSV: FCLK_GHz,ACLK_V,dBm,lockall,l1,l2,l3,l4,r1,r2,r3,r4 (mean period / T, raw),Q4pp_mV,pad_diff_pp_mV,P_mW,c_pk_mV(stage-2..4 clock drive, per phase)"""
    import numpy as np, shutil
    ncyc = int(E('NCYC', '480')); pts = int(E('PTS', '25')); kick = float(E('KICK', '0.15')); T = 1 / D.FCLK
    d = os.path.join(E('SO_TMP', tempfile.gettempdir()), f"d16_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'c.cir'); raw = os.path.join(d, 'c.raw')
    nodes = []
    for k in range(1, NST + 1): nodes += list(core(k))
    nodes += list(('obp', 'obn') if OBUF and LOAD else fol(NST)); nodes += [f'c{k}{x}' for k in range(2, NST + 1) for x in 'pn']
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic(kick)}.control\nset noaskquit\n"
           f"tran {T/pts:.4g} {ncyc*T:.4g} 0 {T/pts:.4g}\nwrdata {raw} " + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', D.NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    try: a = np.loadtxt(raw)
    except Exception: print(f"{D.FCLK/1e9:g},{D.ACLK:.5g},nan,0,0,0,0,0,nan,nan,nan,nan,0,0,nan,0"); return
    t = a[:, 0]; V = {n: a[:, 1 + 2 * i] for i, n in enumerate(nodes)}; icc = -a[:, 1 + 2 * len(nodes)]
    m = t > t[-1] * 0.5; pp = lambda x: x[m].max() - x[m].min()
    ls, rs = [], []
    for k in range(1, NST + 1):
        q = V[core(k)[0]] - V[core(k)[1]]; df = periods(t, q, m); div = 2 ** k
        r = np.mean(df) / T if len(df) > 3 else float('nan'); rs.append(r)
        ok = len(df) + 1 >= 12 and pp(q) > 0.1 and abs(r - div) < 0.005 * div and np.max(np.abs(df / (div * T) - 1)) < 0.1
        ls.append(int(ok))
    while len(ls) < 4: ls.append(0); rs.append(float('nan'))
    pad = V['obp'] - V['obn'] if OBUF and LOAD else V[fol(NST)[0]] - V[fol(NST)[1]]; q4 = V[core(NST)[0]] - V[core(NST)[1]]
    ck = E('CKSTAGE', '2'); c2 = pp(V['c'+ck+'p'] - V['c'+ck+'n']) / 4
    dbm = 10 * np.log10(D.ACLK ** 2 / 100 * 1e3)
    print(f"{D.FCLK/1e9:g},{D.ACLK:.5g},{dbm:.2f},{int(all(ls[:NST]))},{ls[0]},{ls[1]},{ls[2]},{ls[3]},{rs[0]:.4f},{rs[1]:.4f},{rs[2]:.4f},{rs[3]:.4f},{pp(q4)*1e3:.0f},{pp(pad)*1e3:.0f},{np.mean(icc[m])*VCC*1e3:.2f},{c2*1e3:.0f}")
    shutil.rmtree(d, ignore_errors=True)

def so():
    """free-running (CLK_ON=0): f_SO and swing of every stage. CSV: f1,pp1,f2,pp2,... (GHz, mV)"""
    import numpy as np, shutil
    tstop = float(E('TSTOP', '80e-9')); dt = float(E('DT', '1e-12')); kick = float(E('KICK', '0.15'))
    d = os.path.join(E('SO_TMP', tempfile.gettempdir()), f"d16so_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 's.cir'); raw = os.path.join(d, 's.raw')
    nodes = [n for k in range(1, NST + 1) for n in core(k)]
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic(kick)}.control\nset noaskquit\ntran {dt:.4g} {tstop:.4g} 0 {dt:.4g}\nwrdata {raw} " + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', D.NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    a = np.loadtxt(raw); t = a[:, 0]; m = t > 0.5 * t[-1]; out = []
    for k in range(NST):
        sig = a[:, 1 + 4 * k] - a[:, 3 + 4 * k]; pp_ = sig[m].max() - sig[m].min(); df = periods(t, sig, m) if pp_ > 0.05 else []
        out += [f"{(1/np.mean(df)/1e9 if len(df) > 3 else float('nan')):.3f}", f"{pp_*1e3:.0f}"]
    icc = -a[:, 1 + 2 * len(nodes)]; out.append(f"P_mW={np.mean(icc[m])*VCC*1e3:.2f}")
    print(','.join(out)); shutil.rmtree(d, ignore_errors=True)

def run(f, a):
    env = dict(os.environ, FCLK=f"{f*1e9:g}", ACLK=f"{a:.6g}", OMP_WAIT_POLICY='passive'); env.setdefault('CPAR', '10e-15'); env.setdefault('CLK_SE', '1')
    o = subprocess.run(['python3', os.path.abspath(__file__), 'lock'], capture_output=True, text=True, env=env).stdout.strip().splitlines()
    return o[-1].split(',')

def sens(fs):
    print('fclk_GHz,Amin_pk_V,Amin_dBm,note,r1,r2,r3,r4_at_min,stage_locks_at_min(1234),Q4pp_mV,pad_diff_pp_mV,P_mW,clk_pk_mV,lock_at_3x,stage1_only_Amin_dBm_in_chain')
    for f in fs:
        hi, lo = 0.4, 0.001; r = run(f, hi)
        if r[3] != '1':
            print(f"{f:g},nan,nan,no-divide-at-0.4V,{r[8]},{r[9]},{r[10]},{r[11]},{r[4]}{r[5]}{r[6]}{r[7]},{r[12]},{r[13]},{r[14]},{r[15]},,", flush=True); continue
        r0 = run(f, lo)
        if r0[3] == '1': best = r0; hi = lo; note = 'floor(<=1mV)'
        else:
            note = 'ok'; best = r
            for _ in range(7):
                mid = math.sqrt(lo * hi); r = run(f, mid)
                if r[3] == '1': hi = mid; best = r
                else: lo = mid
        r3 = run(f, min(0.4, 3 * hi))
        print(f"{f:g},{hi:.5g},{10*math.log10(hi*hi/100*1e3):.2f},{note},{best[8]},{best[9]},{best[10]},{best[11]},{best[4]}{best[5]}{best[6]}{best[7]},{best[12]},{best[13]},{best[14]},{best[15]},{r3[3]},", flush=True)

if __name__ == '__main__':
    cmd = getattr(sys, 'argv_orig', sys.argv)[1]
    if cmd == 'gen': print(gen(sys.argv_orig[2] if len(sys.argv_orig) > 2 else None))
    elif cmd == 'lock': lock()
    elif cmd == 'so': so()
    elif cmd == 'sens':
        fs = [float(x) for x in sys.argv_orig[2].split(',')] if len(sys.argv_orig) > 2 else [4,8,12,14,15,16,17,18,20,22]
        sens(fs)
