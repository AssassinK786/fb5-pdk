#!/usr/bin/env python3
"""steps 3/4 driver: large-drive divide table (step3) and sensitivity bisect (step4). Single-ended clock, complement at DC, VCLK as in 'so'.
usage: sens.py step3 | sens.py step4 [freqs_GHz,...]   env as divider.py (RL IEE CPAR ...); output CSV on stdout/files"""
import sys, os, subprocess, math
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.environ
def run(f, a):
    env = dict(E, CLK_SE='1', FCLK=f"{f*1e9:g}", ACLK=f"{a:.6g}", NCYC=E.get('NCYC', '100'), PTS=E.get('PTS', '25'), OMP_WAIT_POLICY='passive')
    env.setdefault('CPAR', '10e-15'); env.setdefault('SO_TMP', '/tmp')
    o = subprocess.run(['python3', os.path.join(HERE, 'divider.py'), 'lock'], capture_output=True, text=True, env=env).stdout.strip().splitlines()
    return o[-1].split(',')
def bisect(f, lo=0.001, hi=0.4, steps=7):
    r = run(f, hi)
    if r[3] != '1': return None, r
    r2 = run(f, lo)
    if r2[3] == '1': return lo, r2                      # divides even at the floor (injection lock): report <= lo
    for _ in range(steps):
        mid = math.sqrt(lo * hi); r = run(f, mid)
        if r[3] == '1': hi = mid; best = r
        else: lo = mid
    return hi, best
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'step3':
        print('fclk_GHz,Apk_V,dBm,locked,ratio,nout,maxdev_pct,Qpp_diff_mV,SEpp_mV,maxVBC_follower_V,maxVBC_all_V,minVCE_V,P_mW')
        for f in [8,10,12,14,16,17,18,19,20,22,24]: print(','.join(run(f, float(E.get('A', '0.3')))), flush=True)
    else:
        fs = [float(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [8,10,12,14,16,17,18,19,20,22,24]
        print('fclk_GHz,Amin_pk_V,Amin_dBm,note,ratio_at_min,Qpp_diff_mV,maxVBC_follower_V')
        for f in fs:
            a, r = bisect(f)
            if a is None: print(f"{f:g},nan,nan,no-divide-at-0.4V,{r[4]},{r[7]},{r[9]}", flush=True)
            else: print(f"{f:g},{a:.5g},{10*math.log10(a*a/100*1e3):.2f},{'floor(<=1mV)' if a==0.001 else 'ok'},{r[4]},{r[7]},{r[9]}", flush=True)
