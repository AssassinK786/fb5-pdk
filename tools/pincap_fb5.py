#!/usr/bin/env python3
"""Measure input-pin capacitances of the FB5 OSU cells with the FB5 BSIM3 models and splice them into the liberty files.
Method = fb5n native charlib.py cap_job: a 0 -> VDD -> 0 ramp (1 ns edges) on the pin, charge integrated from the source
current (Q/V) in a rising and a falling window, cell output unloaded, side inputs at sensitizing values (from the lib function).
Netlist: OSU osu050_stdcells.sp (schematic only), nfet/pfet -> fb5n/fb5p, AS/AD/PS/PD estimated from W*1.35 um (as fb5n), models/fb5.lib corner.
Corners: tt 3.3 V, ss 3.0 V, ff 3.6 V, 25 C (the libs' nom_temperature).
Usage: pincap_fb5.py measure [corner..]  -> pincap_work/pincap_fb5_<corner>.json   (waits for the heavy-job gate before each corner)
       pincap_fb5.py splice [corner..]   -> rewrites capacitance / rise_capacitance / fall_capacitance of input pins in the libs (backup *.pre_pincap)
Per pin: rise_capacitance = mean over side vectors of Q_up/V, fall_capacitance = mean of Q_dn/V, capacitance = mean of both."""
import os, re, sys, json, itertools, subprocess, shutil, time
HERE = os.path.dirname(os.path.abspath(__file__)); FB5 = os.path.dirname(HERE)
# OSU schematic netlist osu050_stdcells.sp (from the OSU 0.5 um cell release, not shipped here): set OSU_NETLIST
NET = os.environ.get('OSU_NETLIST', '')
LIBDIR = os.path.join(FB5, 'digital/lib'); MOD = os.path.join(FB5, 'models/fb5.lib')
W = os.environ.get('PINCAP_WORK', os.path.join(HERE, 'pincap_work')); os.makedirs(W, exist_ok=True)
CORNERS = {'tt': (3.3, '3p3v'), 'ss': (3.0, '3p0v'), 'ff': (3.6, '3p6v')}; TEMP = 25; JW = 1.35
CELLS = [l.strip() for l in open(os.path.join(HERE, 'osu_core_cells.txt')) if l.strip()]
def libfile(c): return os.path.join(LIBDIR, f'fb5_osu_{c}_{CORNERS[c][1]}.lib')
def parse_net():
    txt = open(NET, errors='replace').read().replace('\r', ''); txt = re.sub(r'\n\s*\+', ' ', txt); d = {}
    for m in re.finditer(r'(?im)^\.subckt\s+(\S+)\s+([^\n]*)\n(.*?)^\.ends', txt, re.S):
        out = []
        for l in m.group(3).splitlines():
            s = l.strip()
            if not s or s[0] in '*$': continue
            if s[0].upper() == 'M':
                f = s.split(); mod = f[5].lower(); pol = 'n' if mod in ('n', 'nfet', 'nmos') else 'p'
                w = float(re.search(r'\bw\s*=\s*([0-9.eE+-]+)u', s, re.I).group(1)); l_ = re.search(r'\bl\s*=\s*([0-9.eE+-]+)u', s, re.I).group(1)
                s = ' '.join(f[:5]) + f' fb5{pol} w={w}u l={l_}u as={w*JW:.4g}p ad={w*JW:.4g}p ps={2*(w+JW):.4g}u pd={2*(w+JW):.4g}u'
            out.append(s)
        d[m.group(1)] = (m.group(2).split(), out)
    return d
def lib_inputs(c):
    t = open(libfile(c)).read(); res = {}; fn = {}
    for m in re.finditer(r'^cell \((\w+)\) \{(.*?)(?=^cell \(|\Z)', t, re.S | re.M):
        body = m.group(2); res[m.group(1)] = re.findall(r'pin\((\w+)\)\s*\{\s*direction : input;', body)
        fn[m.group(1)] = re.findall(r'direction : output;.*?function : "([^"]*)"', body, re.S)
    return res, fn
def pyexpr(f):
    f = re.sub(r'\b([A-Z]\w*)\b', r'v["\1"]', f); f = f.replace('!', ' 1-').replace('^', ' ^ ').replace('+', ' | ')
    return re.sub(r'(\)|\])\s+(?=[(v1])', r'\1 & ', f)
def sensitizing(cell, pin, ins, funcs):
    others = [p for p in ins if p != pin]
    if cell.startswith('TBUF'): return [{'EN': 1}] if pin == 'A' else [{'A': 0}, {'A': 1}]
    if cell == 'DFFSR':
        return [{'D': 0, 'CLK': 0, 'S': 1, 'R': 1}] if pin in ('D', 'CLK') else [{'D': 0, 'CLK': 0, 'S' if pin == 'R' else 'R': 1}]
    if cell == 'LATCH' or cell.startswith('DFF'): return [{p: 0 for p in others}]
    out = []
    for vals in itertools.product((0, 1), repeat=len(others)):
        s = dict(zip(others, vals)); sens = False
        for f in funcs:
            e = pyexpr(f); a = eval(e, {}, {'v': {**s, pin: 0}}) & 1; b = eval(e, {}, {'v': {**s, pin: 1}}) & 1
            sens |= a != b
        if sens: out.append(s)
    return out
def heavy():
    n = 0
    for p in os.listdir('/proc'):
        if p.isdigit():
            try: c = open(f'/proc/{p}/comm').read().strip()
            except Exception: continue
            if c.startswith(('quartus', 'nextpnr', 'openroad', 'klayout', 'ngspice')): n += 1
    return n
def gate():
    while True:
        mem = int(re.search(r'MemAvailable:\s+(\d+)', open('/proc/meminfo').read()).group(1)) / 1e6
        if heavy() <= 2 and mem > 2: return
        time.sleep(60)
def measure(corner, NETD):
    V = CORNERS[corner][0]; ins, funcs = lib_inputs(corner); res = {}
    for cell in CELLS:
        ports, body = NETD[cell]; sub = f'.subckt {cell} ' + ' '.join(ports) + '\n' + '\n'.join(body) + f'\n.ends {cell}\n'
        for pin in ins[cell]:
            sides = sensitizing(cell, pin, ins[cell], funcs[cell]); b = ''
            for k, s in enumerate(sides):
                b += f'vc{k} {pin}_n{k} 0 pwl(0 0 1n 0 2n {V} 5n {V} 6n 0)\n'
                conn = ' '.join('0' if p == 'gnd' else 'vdd' if p == 'vdd' else f'{pin}_n{k}' if p == pin else
                                ('vdd' if s.get(p) else '0') if p in ins[cell] else f'o{k}_{p}' for p in ports)
                b += f'x{k} {conn} {cell}\n'
                b += f'.meas tran qup{k} integ i(vc{k}) from=0.9n to=3n\n.meas tran qdn{k} integ i(vc{k}) from=4.9n to=7.5n\n'
            deck = f'* {cell} {pin}\n.lib "{MOD}" {corner}\n{sub}.temp {TEMP}\n.option method=gear reltol=1e-4 abstol=1e-13 vntol=1e-6\nvdd vdd 0 {V}\n{b}.tran 5p 9n\n.end\n'
            f = os.path.join(W, f'{corner}_{cell}_{pin}.cir'); open(f, 'w').write(deck)
            r = subprocess.run(['nice', '-n', '19', 'ngspice', '-b', f], capture_output=True, text=True, env=dict(os.environ, OMP_WAIT_POLICY='passive'))
            m = {a.lower(): float(v) for a, v in re.findall(r'^(\w+)\s*=\s*([-+0-9.eE]+)', r.stdout, re.M)}
            up = [abs(m[f'qup{k}']) / V * 1e12 for k in range(len(sides))]; dn = [abs(m[f'qdn{k}']) / V * 1e12 for k in range(len(sides))]
            ru, fd = sum(up) / len(up), sum(dn) / len(dn); res[f'{cell}/{pin}'] = [(ru + fd) / 2, ru, fd, len(sides)]
        print(corner, cell, flush=True)
    return res
def splice(corner):
    res = json.load(open(os.path.join(W, f'pincap_fb5_{corner}.json'))); f = libfile(corner); bak = f + '.pre_pincap'
    if not os.path.exists(bak): shutil.copy2(f, bak)
    out = []; cell = pin = None; isin = False; n = 0
    for l in open(bak).read().split('\n'):
        m = re.match(r'cell \((\w+)\) \{', l)
        if m: cell = m.group(1); pin = None
        m = re.match(r'\s*pin\((\w+)\)', l)
        if m: pin = m.group(1); isin = False
        if re.match(r'\s*direction : input;', l): isin = True
        if re.match(r'\s*direction : output;', l): isin = False
        m = re.match(r'(\s*)((?:rise_|fall_)?capacitance) : [0-9.eE+-]+;\s*$', l)
        if m and isin and f'{cell}/{pin}' in res:
            c, r_, f_, _ = res[f'{cell}/{pin}']
            l = f'{m.group(1)}{m.group(2)} : {dict(capacitance=c, rise_capacitance=r_, fall_capacitance=f_)[m.group(2)]:.5g};'; n += 1
        out.append(l)
    open(f, 'w').write('\n'.join(out)); print(corner, 'spliced lines', n)
if __name__ == '__main__':
    if sys.argv[1] == 'measure':
        if not os.path.isfile(NET): sys.exit('set OSU_NETLIST to the OSU osu050_stdcells.sp netlist')
        NETD = parse_net()
        for c in sys.argv[2:] or CORNERS:
            gate(); json.dump(measure(c, NETD), open(os.path.join(W, f'pincap_fb5_{c}.json'), 'w'), indent=0)
    elif sys.argv[1] == 'splice':
        for c in sys.argv[2:] or CORNERS: splice(c)
