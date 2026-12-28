#!/usr/bin/env python3
"""Stage-1 VBIC probe: one full-chain transient (env as div16.py, A/C via RL1), prints stage-1 internal metrics.
usage: FCLK_GHZ DBM [label] ; env MODEL=vbic S1XA=2 S1FA=2 S1LA=2 IEE1 RL1 RL2.. CDC2 CPAR CLK_SE (see README)"""
import sys, os, subprocess, tempfile, shutil
import numpy as np
f_ghz = float(sys.argv[1]); dbm = float(sys.argv[2]); label = sys.argv[3] if len(sys.argv) > 3 else ''
amp = (10**(dbm/10) * 1e-3 * 100) ** 0.5
os.environ['FCLK'] = f"{f_ghz*1e9:g}"; os.environ['ACLK'] = f"{amp:.6g}"
sys.argv = [sys.argv[0], 'lock']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import div16 as V, divider as D
T = 1 / D.FCLK; pts = 25; ncyc = int(os.environ.get('NCYC', '240'))
nodes = ['mop','mon','sop','son','mfp','mfn','sfp','sfn','Mer','Mel','Mt','Ser','Sel','St','clk','c2p','c2n','bufp2','bufn2','b2op','b2on']
ctl = (f".options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear\n{V.ic(0.15)}.control\nset noaskquit\ntran {T/pts:.4g} {ncyc*T:.4g} 0 {T/pts:.4g}\nwrdata RAW "
       + ' '.join(f"v({n})" for n in nodes) + " i(vcc)\n.endc")
d = tempfile.mkdtemp(); raw = os.path.join(d, 'r.raw'); p = os.path.join(d, 'c.cir')
open(p, 'w').write(V.netlist(ctl.replace('RAW', raw)))
subprocess.run(['nice','-n','19',D.NGS,'-b',p], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'), timeout=300)
a = np.loadtxt(raw); t = a[:,0]; X = {n: a[:,1+2*i] for i,n in enumerate(nodes)}; icc = -a[:,1+2*len(nodes)]
m = t > t[-1]*0.5; pp = lambda x: (x[m].max()-x[m].min())*1e3
mn = lambda x: x[m].min()
rt = (D.VCLK - D.VBE) / (float(os.environ.get('IEE1','0')) or D.IEE)   # tail resistor
iM = X['Mt']/rt*1e3; iS = X['St']/rt*1e3
qm = X['mop']-X['mon']; qs = X['sop']-X['son']; fs = X['sfp']-X['sfn']; c2 = X['c2p']-X['c2n']
def per(sig):
    q = sig - 0.5*(sig[m].max()+sig[m].min()); i = np.where((q[:-1]<0)&(q[1:]>=0))[0]; i = i[t[i]>0.5*t[-1]]
    cr = t[i]-q[i]*(t[i+1]-t[i])/(q[i+1]-q[i]); return np.diff(cr)/T
def spec(sig):
    n = len(t); tt = np.linspace(t[n//2], t[-1], 8192, endpoint=False); s = np.interp(tt, t, sig); s = s - s.mean()
    F = np.abs(np.fft.rfft(s*np.hanning(len(s)))); fr = np.fft.rfftfreq(len(s), tt[1]-tt[0])
    g = lambda f0: F[np.argmin(abs(fr-f0))-3:np.argmin(abs(fr-f0))+4].max()
    return g(D.FCLK/2), g(D.FCLK), g(D.FCLK*1.5)
pr = per(qs); r1 = np.mean(pr) if len(pr)>3 else float('nan'); jit = np.std(pr) if len(pr)>3 else float('nan')
sp = spec(fs)
def per2(sig, thr):
    q = sig - thr; i = np.where((q[:-1]<0)&(q[1:]>=0))[0]; i = i[t[i]>0.5*t[-1]]
    cr = t[i]-q[i]*(t[i+1]-t[i])/(q[i+1]-q[i]); return np.diff(cr)/T
thr_p = 0.5*(np.percentile(qs[m],2)+np.percentile(qs[m],98))
rz = per2(qs, thr_p); r1p = np.mean(rz) if len(rz)>3 else float('nan')
r2in = per2(c2, 0.5*(np.percentile(c2[m],2)+np.percentile(c2[m],98))); r2i = np.mean(r2in) if len(r2in)>3 else float('nan')
print('#', 'max/min/p2/p98 qs mV', round(qs[m].max()*1e3), round(qs[m].min()*1e3), round(np.percentile(qs[m],2)*1e3), round(np.percentile(qs[m],98)*1e3), 'n_cross_mid', len(per(qs)), 'n_cross_pct', len(rz), file=sys.stderr)
vbe_ck = X['clk']-X['Mt']
tt = np.linspace(t[len(t)//2], t[-1], 8192, endpoint=False); ss = np.interp(tt, t, qs); ss -= ss.mean()
FF = np.abs(np.fft.rfft(ss*np.hanning(len(ss)))); fr = np.fft.rfftfreq(len(ss), tt[1]-tt[0]); FF[fr<0.2*D.FCLK]=0
dom = fr[np.argmax(FF)]/D.FCLK
print(f"{label},{f_ghz:g},{dbm:.2f},{amp:.4f},dom_fclk={dom:.3f},r1={r1:.4f},r1pct={r1p:.4f},r_c2in={r2i:.4f},jit={jit:.4f},Mq_pp={pp(qm):.0f},Sq_pp={pp(qs):.0f},Sfol_pp={pp(fs):.0f},c2_pp={pp(c2):.0f},bufp2_pp={pp(X['bufp2']-X['bufn2']):.0f},"
      f"Mcol_min={mn(X['mop']):.3f}/{mn(X['mon']):.3f},Mt_pp={pp(X['Mt']):.0f},Mt_mean={X['Mt'][m].mean():.3f},iMt_pk={iM[m].max():.2f},iMt_min={iM[m].min():.2f},iSt_pk={iS[m].max():.2f},"
      f"Mer_min={mn(X['Mer']):.3f},clk_vbe_max={vbe_ck[m].max():.3f},clk_vbe_min={vbe_ck[m].min():.3f},fol_spec_f2/f/1.5f_mV={sp[0]*1e3/4096:.3f}/{sp[1]*1e3/4096:.3f}/{sp[2]*1e3/4096:.3f},P={np.mean(icc[m])*D.VCC*1e3:.2f}")
shutil.rmtree(d, ignore_errors=True)
