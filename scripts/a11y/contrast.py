import re, sys, colorsys
src = open(sys.argv[1]).read()
blocks = re.findall(r'\[data-theme="([a-z-]+)"\] \{([^}]*)\}', src)
def hx(h):
    h = h.strip().lstrip('#')
    if len(h) == 3: h = ''.join(c*2 for c in h)
    return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))
def L(rgb):
    c = [x/12.92 if x <= 0.03928 else ((x+0.055)/1.055)**2.4 for x in rgb]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a, b):
    a, b = L(a), L(b); return (max(a, b)+.05)/(min(a, b)+.05)
def tohex(rgb): return '#%02x%02x%02x' % tuple(round(x*255) for x in rgb)
TARGET = 4.6
out = []
for name, body in blocks:
    if name == 'viperball': continue
    v = dict(re.findall(r'--([a-z-]+):\s*(#[0-9a-fA-F]{3,6})', body))
    if 'bg' not in v: continue
    bgs = [hx(v['bg']), hx(v['bg-alt']), hx(v.get('row-hover', v['bg-alt']))]
    dark = L(bgs[0]) < 0.2
    fixes = {}
    for key in ('fg', 'fg-dim', 'accent', 'green', 'red', 'yellow', 'blue', 'cyan'):
        if key not in v: continue
        rgb = hx(v[key])
        if min(cr(rgb, b) for b in bgs) >= TARGET: continue
        h, l, s = colorsys.rgb_to_hls(*rgb)
        for i in range(200):
            l = min(1, l + 0.005) if dark else max(0, l - 0.005)
            c = colorsys.hls_to_rgb(h, l, s)
            if min(cr(c, b) for b in bgs) >= TARGET: break
        fixes[key] = tohex(c)
    acc = hx(fixes.get('accent', v['accent']))
    on = '#ffffff' if cr(acc, (1, 1, 1)) >= 4.5 else '#16181d' if cr(acc, hx('#16181d')) >= 4.5 else '#000000'
    line = ' '.join(f'--{k}: {c};' for k, c in fixes.items())
    out.append(f'[data-theme="{name}"] {{ {line} --on-accent: {on}; }}' if line else f'[data-theme="{name}"] {{ --on-accent: {on}; }}')
    print(name, {k: (v[k], c) for k, c in fixes.items()}, on, file=sys.stderr)
print('\n'.join(out))
