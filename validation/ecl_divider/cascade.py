#!/usr/bin/env python3
"""FB5 ECL divider validation step 6: cascade of two 2:1 stages (fclk/fout = 4).
stage 1 (RL 250, IEE 1 mA) slave followers -> 100 fF DC-block caps -> stage-2 clock switch bases (own bias at the VCLK level via RB1)
stage 2 (RL 250, IEE2 0.6 mA) -> its slave followers -> output pad model: CPAD to ground + RLOAD to VTERM (LOAD=1), or nothing (LOAD=0).
Reuses divider.py (stage netlist, models); divider.py itself is unchanged.
usage: cascade.py lock       one lock check (CSV line); env as divider.py (RL IEE CPAR ... FCLK ACLK) plus
          IEE2 (A, 0.6e-3) RL2 (ohm, 250) CDC (F, 100e-15) RB1 (ohm, 10e3) LOAD (1|0) CPAD (F, 100e-15) RLOAD (ohm, 50) VTERM (V, auto = follower DC level)
          STAGE2 (full|cap|none) CIN2 (F) S1PAD (1) BUF (1) IBUF (A) -- task 1/2 knobs, see below; LOADN (1: the complementary output is loaded identically, 0: left open) NCYC (160) PTS (25)
       cascade.py sens [f1,f2,...]   bisect of the minimum clock amplitude per frequency (cascade_sens.csv columns)
       cascade.py so                 free-running f_SO of stage 1 / 2 in this loading (CLK_ON=0 is set)
       cascade.py gen [file]         write the netlist"""
import sys, os, subprocess, re, math, tempfile
if len(sys.argv) > 1 and sys.argv[1] in ('sens', 'gen', 'so'): sys.argv_orig = list(sys.argv); sys.argv[1] = 'lock'   # divider.py picks the 'so' bias plan for 'lock'
import divider as D
E = os.environ.get
IEE2 = float(E('IEE2', '0.6e-3')); RL2 = float(E('RL2', '250')); CDC = float(E('CDC', '100e-15')); RB1 = float(E('RB1', '10e3'))
LOAD = int(E('LOAD', '1')); CPAD = float(E('CPAD', '100e-15')); RLOAD = float(E('RLOAD', '50')); LOADN = int(E('LOADN', '1'))
VTERM = float(E('VTERM', f'{D.VFOL:.3f}'))
VCC = D.VCC
# task 1/2 knobs (defaults keep the step-6 behaviour): STAGE2 = full | cap | none (stage 2 removed; cap = CIN2 to ground on each stage-1 follower output);
# S1PAD=1 puts CPAD + RLOAD (to VTERM) on each stage-1 follower output (stage-1-alone pad load); BUF=1 emitter-follower buffer (IBUF) before the DC block
STAGE2 = E('STAGE2', 'full'); CIN2 = float(E('CIN2', '0')); S1PAD = int(E('S1PAD', '0')); BUF = int(E('BUF', '0')); IBUF = float(E('IBUF', '0.5e-3'))
DTN = lambda n: ('dt_' + n + ' ') if D.MODEL.endswith('_v') else ''   # VBIC instances need the thermal node
CRIT = 3 if STAGE2 == 'full' else 4          # result column used as the lock criterion (3 = divide by 4 at stage 2, 4 = stage 1 divides by 2)

def netlist(analysis=''):
    s = D.netlist('').rsplit('.end', 1)[0]
    save = (D.RL, D.RTAIL)
    if STAGE2 == 'full':
        D.RL = RL2; D.RTAIL = (D.VCLK - D.VBE) / IEE2
        s += "* ---- stage 2 ----\n"
        s += D.latch('A', 'bfn', 'bfp', 'aop', 'aon', 'afp', 'afn', ('c2p', 'c2n'), None)
        s += D.latch('B', 'afp', 'afn', 'bop', 'bon', 'bfp', 'bfn', ('c2n', 'c2p'), None)
        D.RL, D.RTAIL = save
        s += f"* DC-block caps stage 1 followers -> stage 2 clock bases, bias resistors to VB2 (= VCLK level)\n"
        a, b = ('sfp', 'sfn')
        if BUF:
            s += f"QBUFP vcc sfp bufp 0 {DTN('QBUFP')}{D.MODEL} area={D.AE}\nQBUFN vcc sfn bufn 0 {DTN('QBUFN')}{D.MODEL} area={D.AE}\nRBUFP bufp 0 {(D.VFOL-D.VBE)/IBUF:.6g}\nRBUFN bufn 0 {(D.VFOL-D.VBE)/IBUF:.6g}\n"
            a, b = ('bufp', 'bufn')
        s += f"VB2 vb2 0 dc {D.VCLK:g}\nCDC1 {a} c2p {CDC:g}\nCDC2 {b} c2n {CDC:g}\nRB1P vb2 c2p {RB1:g}\nRB1N vb2 c2n {RB1:g}\n"
        if D.CPAR:
            for n in ['aop', 'aon', 'bop', 'bon', 'afp', 'afn', 'bfp', 'bfn', 'Aer', 'Ael', 'Ber', 'Bel']:
                s += f"CP_{n} {n} 0 {D.CPAR:g}\n"
    else:
        s += "* ---- stage 2 removed (dummy nodes so that the lock script can probe them) ----\n"
        for n in ['aop', 'aon', 'bop', 'bon', 'afp', 'afn', 'bfp', 'bfn', 'c2p', 'c2n']: s += f"RDUM_{n} {n} 0 1k\n"
        if STAGE2 == 'cap' and CIN2 > 0: s += f"CIN2P sfp 0 {CIN2:g}\nCIN2N sfn 0 {CIN2:g}\n"
    if S1PAD:
        s += f"VTERM1 vterm1 0 dc {VTERM:g}\nCPS1P sfp 0 {CPAD:g}\nRLS1P sfp vterm1 {RLOAD:g}\nCPS1N sfn 0 {CPAD:g}\nRLS1N sfn vterm1 {RLOAD:g}\n"
    if LOAD and STAGE2 == 'full':
        s += f"VTERM vterm 0 dc {VTERM:g}\nCPADP bfp 0 {CPAD:g}\nRLDP bfp vterm {RLOAD:g}\n"
        if LOADN: s += f"CPADN bfn 0 {CPAD:g}\nRLDN bfn vterm {RLOAD:g}\n"
    return s + analysis + "\n.end\n"

def gen(path=None):
    path = path or os.path.join(D.HERE, 'netlists', 'cascade.cir'); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(netlist('')); return path

def lock():
    """CSV: FCLK_GHz,ACLK_V,dBm,lock4,lock_stage1,lock_pad,ratio4,ratio1,Q2pp_mV,pad_se_pp_mV,pad_diff_pp_mV,clk2_pk_mV(per phase),Q1pp_mV,maxVBC_fol_V,P_mW"""
    import numpy as np, shutil
    ncyc = int(E('NCYC', '160')); pts = int(E('PTS', '25')); kick = float(E('KICK', '0.15')); T = 1 / D.FCLK
    d = os.path.join(E('SO_TMP', tempfile.gettempdir()), f"casc_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 'c.cir'); raw = os.path.join(d, 'c.raw')
    nodes = ['mop', 'mon', 'sop', 'son', 'sfp', 'sfn', 'c2p', 'c2n', 'bop', 'bon', 'bfp', 'bfn', 'afp', 'afn', 'mfp', 'mfn', 'clk', 'aop', 'aon']
    ic = (f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-D.SWING:g} "
          f"v(aop)={VCC:g} v(aon)={VCC-kick:g} v(bop)={VCC:g} v(bon)={VCC-RL2*IEE2:g}\n")
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic}.control\nset noaskquit\n"
           f"tran {T/pts:.4g} {ncyc*T:.4g} 0 {T/pts:.4g}\nwrdata {raw} " + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', D.NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    try: a = np.loadtxt(raw)
    except Exception: print(f"{D.FCLK/1e9:g},{D.ACLK:.5g},nan,0,0,0,nan,nan,0,0,0,0,0,nan,nan"); return
    t = a[:, 0]; V = {n: a[:, 1 + 2 * i] for i, n in enumerate(nodes)}; icc = -a[:, 1 + 2 * len(nodes)]
    m = t > t[-1] * 0.5
    def periods(sig):
        qq = sig - 0.5 * (sig[m].max() + sig[m].min())
        i = np.where((qq[:-1] < 0) & (qq[1:] >= 0))[0]; i = i[t[i] > 0.5 * t[-1]]
        cr = t[i] - qq[i] * (t[i + 1] - t[i]) / (qq[i + 1] - qq[i]); return np.diff(cr)
    def chk(sig, div, pp, ppmin):
        df = periods(sig); n = len(df) + 1
        if n < 12 or pp < ppmin: return 0, float('nan')
        r = np.mean(df) / T; dev = np.max(np.abs(df / (div * T) - 1))
        return int(abs(r - div) < 0.005 * div and dev < 0.1), r
    pp = lambda x: x[m].max() - x[m].min()
    q2 = V['bop'] - V['bon']; q1 = V['sop'] - V['son']; pd_ = V['bfp'] - V['bfn']
    l4, r4 = chk(q2, 4, pp(q2), 0.1); l1, r1 = chk(q1, 2, pp(q1), 0.1); lp, _ = chk(pd_, 4, pp(pd_), 0.05)
    # ratio columns: raw mean period / T even if not locked (for diagnosis)
    df2 = periods(q2); df1 = periods(q1)
    r4 = np.mean(df2) / T if len(df2) > 3 else float('nan'); r1 = np.mean(df1) / T if len(df1) > 3 else float('nan')
    vbcf = -9
    for l in netlist().splitlines():
        w = l.split()
        if w and re.match(r'Q[MSAB]F', w[0]):
            g = lambda x: np.zeros_like(t) + (VCC if x == 'vcc' else 0) if x in ('vcc', '0') else V[x]
            vbcf = max(vbcf, (g(w[2]) - g(w[1]))[m].max())
    c2 = pp(V['c2p'] - V['c2n']) / 4        # per-phase peak of the differential pp
    dbm = 10 * np.log10(D.ACLK ** 2 / 100 * 1e3)
    print(f"{D.FCLK/1e9:g},{D.ACLK:.5g},{dbm:.2f},{l4},{l1},{lp},{r4:.4f},{r1:.4f},{pp(q2)*1e3:.0f},{pp(V['bfp'])*1e3:.0f},{pp(pd_)*1e3:.0f},{c2*1e3:.0f},{pp(q1)*1e3:.0f},{vbcf:.3f},{np.mean(icc[m])*VCC*1e3:.2f}")
    shutil.rmtree(d, ignore_errors=True)

def so():
    """free-running (CLK_ON=0): f_SO of stage 1 (and stage 2 if present) in this loading. CSV: f1_GHz,Q1pp_mV,f2_GHz,Q2pp_mV"""
    import numpy as np, shutil
    tstop = float(E('TSTOP', '60e-9')); dt = float(E('DT', '1e-12')); kick = float(E('KICK', '0.15'))
    d = os.path.join(E('SO_TMP', tempfile.gettempdir()), f"cso_{os.getpid()}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, 's.cir'); raw = os.path.join(d, 's.raw')
    ic = (f".ic v(mop)={VCC:g} v(mon)={VCC-kick:g} v(sop)={VCC:g} v(son)={VCC-D.SWING:g} v(aop)={VCC:g} v(aon)={VCC-kick:g} v(bop)={VCC:g} v(bon)={VCC-RL2*IEE2:g}\n")
    ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{ic}.control\nset noaskquit\ntran {dt:.4g} {tstop:.4g} 0 {dt:.4g}\nwrdata {raw} v(sop) v(son) v(bop) v(bon)\n.endc")
    open(p, 'w').write(netlist(ctl))
    subprocess.run(['nice', '-n', '19', D.NGS, '-b', p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=1500)
    a = np.loadtxt(raw); t = a[:, 0]; m = t > 0.5 * t[-1]; out = []
    for sig in (a[:, 1] - a[:, 3], a[:, 5] - a[:, 7]):
        pp_ = sig[m].max() - sig[m].min(); qq = sig - 0.5 * (sig[m].max() + sig[m].min())
        i = np.where((qq[:-1] < 0) & (qq[1:] >= 0))[0]; i = i[t[i] > 0.5 * t[-1]]
        cr = t[i] - qq[i] * (t[i + 1] - t[i]) / (qq[i + 1] - qq[i])
        f = 1 / np.mean(np.diff(cr)) / 1e9 if len(cr) > 3 and pp_ > 0.1 else float('nan'); out += [f"{f:.3f}", f"{pp_*1e3:.0f}"]
    print(','.join(out)); shutil.rmtree(d, ignore_errors=True)

def run(f, a):
    env = dict(os.environ, FCLK=f"{f*1e9:g}", ACLK=f"{a:.6g}", OMP_WAIT_POLICY='passive'); env.setdefault('CPAR', '10e-15'); env.setdefault('CLK_SE', '1')
    o = subprocess.run(['python3', os.path.abspath(__file__), 'lock'], capture_output=True, text=True, env=env).stdout.strip().splitlines()
    return o[-1].split(',')

def bis(f, col):
    """bisect the minimum amplitude for which result column col (3 = divide-by-4, 4 = stage 1 divides by 2) is 1; None if no lock at 0.4 V"""
    hi, lo = 0.4, 0.001
    if run(f, hi)[col] != '1': return float('nan')
    if run(f, lo)[col] == '1': return lo
    for _ in range(7):
        mid = math.sqrt(lo * hi)
        if run(f, mid)[col] == '1': hi = mid
        else: lo = mid
    return hi

def sens(fs):
    print('fclk_GHz,Amin_pk_V,Amin_dBm,note,ratio4_at_min,stage1_locked_at_min,pad_locked_at_min,clk2_pk_mV,pad_se_pp_mV,pad_diff_pp_mV,Q2pp_mV,lock_at_3x,pad_se_pp_at_0p3V_mV,stage1_Amin_dBm_in_cascade')
    for f in fs:
        hi, lo = 0.4, 0.001; r = run(f, hi)
        if r[CRIT] != '1':
            print(f"{f:g},nan,nan,no-divide-at-0.4V,{r[6]},{r[4]},{r[5]},{r[11]},{r[9]},{r[10]},{r[8]},,,", flush=True); continue
        r0 = run(f, lo)
        if r0[CRIT] == '1': best = r0; hi = lo; note = 'floor(<=1mV)'
        else:
            note = 'ok'; best = r
            for _ in range(7):
                mid = math.sqrt(lo * hi); r = run(f, mid)
                if r[CRIT] == '1': hi = mid; best = r
                else: lo = mid
        a1 = hi if CRIT == 4 else bis(f, 4); r3 = run(f, min(0.4, 3 * hi)); r03 = run(f, 0.3)
        print(f"{f:g},{hi:.5g},{10*math.log10(hi*hi/100*1e3):.2f},{note},{best[6]},{best[4]},{best[5]},{best[11]},{best[9]},{best[10]},{best[8]},{r3[CRIT]},{r03[9]},{10*math.log10(a1*a1/100*1e3):.2f}", flush=True)

if __name__ == '__main__':
    cmd = getattr(sys, 'argv_orig', sys.argv)[1]
    if cmd == 'gen': print(gen(getattr(sys, 'argv_orig')[2] if len(sys.argv_orig) > 2 else None))
    elif cmd == 'lock': lock()
    elif cmd == 'so': so()
    elif cmd == 'sens':
        fs = [float(x) for x in sys.argv_orig[2].split(',')] if len(sys.argv_orig) > 2 else [2,4,6,8,10,12,14,15,16,16.25,16.5,16.75,17,17.25,17.5,17.75,18,18.25,18.5,19,20,22,24]
        sens(fs)
