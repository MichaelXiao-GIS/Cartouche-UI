"""Compare the designer layout QGIS saved in two designer probe runs.

    python3 tools/designer_state_compare.py screenshots/<stock>.designer.json screenshots/<cartouche>.designer.json

Both runs must use the probe's "fresh" option (same starting point). Prints, per
close, whether the saved app/LayoutDesigner/state and /geometry are identical,
and the toolbar rows each one holds (decoded with plugin/cartouche_ui/state.py).
Exit status 0 only when every recorded close is byte-identical.
"""

import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("cartouche_state", os.path.join(ROOT, "plugin", "cartouche_ui", "state.py"))
state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state)


def main(a, b):
    ra, rb = (json.load(open(p))["savedState"] for p in (a, b))
    ok = True
    for tag in sorted(set(ra) | set(rb)):
        for key in ("LayoutDesigner/state", "LayoutDesigner/geometry", "Windows/QgsLayoutDesignerBase/geometry"):
            if key not in ra.get(tag, {}) and key not in rb.get(tag, {}):
                continue  # recorded by newer probe runs only
            va, vb = ra.get(tag, {}).get(key), rb.get(tag, {}).get(key)
            same = va == vb
            ok &= same
            line = f"{tag:12s} {key:24s} {'identical' if same else 'DIFFERENT'}"
            if key.endswith("state") and va and vb:
                ta, tb = state.toolbar_names(bytes.fromhex(va)), state.toolbar_names(bytes.fromhex(vb))
                line += f"  rows {len(ta or [])} vs {len(tb or [])}"
                if ta != tb:
                    line += f"\n    stock:   {ta}\n    cartouche: {tb}"
                elif not same:
                    # same toolbar rows: show where the bytes differ
                    ba, bb = bytes.fromhex(va), bytes.fromhex(vb)
                    diff = [i for i in range(min(len(ba), len(bb))) if ba[i] != bb[i]]
                    line += f"\n    lengths {len(ba)} vs {len(bb)}, first differing bytes at {diff[:12]}"
            print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
