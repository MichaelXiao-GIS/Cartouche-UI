"""Print a table of <label>.ribbon.json files: python3 tools/ribbon_summary.py a.json [b.json ...]"""
import json
import sys

for path in sys.argv[1:]:
    d = json.load(open(path))
    print(f"## {d['label']}  font {d.get('font', '?').split(',')[:2]}  style {d.get('style')}  errors {len(d['errors'])}  python {len(d['pythonErrors'])}  failures {len(d['failures'])}")
    for err in d["errors"][:2]:
        print(err)
    for name, widths in d["windows"].items():
        for width, at in widths.items():
            print(f" {name} {width} (window {at['actualWidth']})")
            for tab, m in at["pages"].items():
                bar = f"bar {m['hMax']}" if m["hBarShown"] else "-"
                print(f"   {tab:10} wants {m['contentMin']:3}  has {m['contentH']:3} in {m['viewportH']:3} of {m['pageH']:3}  up/down {m['vMax']:2}  moved {len(m['movedVertically'])}  {bar:8} {'; '.join(m['problems'][:2])}")
