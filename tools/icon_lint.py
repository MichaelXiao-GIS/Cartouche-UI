"""Static lint for Cartouche icons: XML parses, root attrs/viewBox, only ink #1F2328 + accent #2F6FED,
allowed elements only (no text/style/gradients/filters/href), stroke-width 1.6/1.4, simple transforms.
Status icons may also use the three status placeholders #C4322A (danger), #A35A00 (warning), #16784A (success).

    tools/qpy.sh tools/icon_lint.py [ICON_DIR] [MANIFEST] [--keys k1,k2,...]
"""
import os, re, sys, json
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ONLY = None
_args = []
_it = iter(sys.argv[1:])
for _a in _it:
    if _a == '--keys':
        ONLY = {k.strip() for k in next(_it, '').split(',') if k.strip()}
    else:
        _args.append(_a)
D = _args[0] if len(_args) > 0 else os.path.join(ROOT, "plugin", "cartouche_ui", "icons")
MAN = json.load(open(_args[1] if len(_args) > 1 else os.path.join(ROOT, "plugin", "cartouche_ui", "icon_manifest.json")))
keys = [m['key'] for m in MAN]
files = sorted(f[:-4] for f in os.listdir(D) if f.endswith('.svg'))
if ONLY is not None:
    files = [k for k in files if k in ONLY]
ALLOWED_TAGS = {'svg','path','circle','ellipse','rect','line','polyline','polygon','g'}
ALLOWED_COL = {'#1f2328','#2f6fed','#c4322a','#a35a00','#16784a','none'}
issues = {}
def add(k, s): issues.setdefault(k, []).append(s)
NUM = re.compile(r'-?\d*\.?\d+(?:e-?\d+)?')
for k in files:
    p = os.path.join(D, k + '.svg')
    s = open(p).read()
    try:
        root = ET.fromstring(s)
    except Exception as e:
        add(k, f'XML error {e}'); continue
    ns = '{http://www.w3.org/2000/svg}'
    if root.tag != ns+'svg': add(k, 'root not svg/ns')
    a = root.attrib
    exp = {'viewBox':'0 0 24 24','fill':'none','stroke':'#1F2328','stroke-width':'1.6','stroke-linecap':'round','stroke-linejoin':'round'}
    for kk,vv in exp.items():
        if a.get(kk) != vv: add(k, f'root {kk}={a.get(kk)!r}')
    extra = set(a) - set(exp)
    if extra: add(k, f'root extra attrs {extra}')
    for el in root.iter():
        tag = el.tag.replace(ns,'')
        if tag not in ALLOWED_TAGS: add(k, f'tag {tag}')
        for an, av in el.attrib.items():
            if an in ('fill','stroke','color','stop-color','flood-color'):
                if av.lower() not in ALLOWED_COL: add(k, f'colour {an}={av}')
            if an == 'style' or an == 'class': add(k, f'attr {an}')
            if an == 'transform':
                if not re.fullmatch(r'\s*((translate|rotate)\([^)]*\)\s*)+', av): add(k, f'transform {av}')
            if an == 'stroke-width' and tag != 'svg':
                if av not in ('1.6','1.4'): add(k, f'stroke-width {av}')
            if an in ('href','{http://www.w3.org/1999/xlink}href'): add(k, 'href')
            if an == 'fill-opacity':
                if av not in ('0.12','0.18','.12','.18'): add(k, f'fill-opacity {av}')
            if an == 'opacity' or an=='stroke-opacity': add(k, f'{an}={av}')
    for bad in ('<text','<style','Gradient','filter','url(','<image','<use'):
        if bad in s: add(k, f'contains {bad}')
missing = [k for k in keys if k not in files] if ONLY is None else sorted(ONLY - set(files))
extra = [k for k in files if k not in keys] if ONLY is None else []
print(json.dumps({'n_files':len(files),'missing':missing,'not_in_manifest':extra,'issues':issues}, indent=1))
