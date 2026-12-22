#!/bin/zsh
# Launch QGIS against an isolated test profile that lives inside this project,
# so the user's real QGIS profile is never read or written.
#
#   tools/run_qgis.sh snap <label> [extra snapshot args...]   # screenshot + quit
#   tools/run_qgis.sh cycle <label>                           # on/off/unload reversibility test
#   tools/run_qgis.sh behave <label>                          # review-fix behaviour test (Cartouche on)
#   tools/run_qgis.sh windows <label>                         # capture dialogs, Processing, menus (Cartouche on)
#   tools/run_qgis.sh docks <label> [width]                   # docked panels: fit, cues, on/off (stock first)
#   tools/run_qgis.sh ribbon <label>                          # ribbon pages never scroll up/down (main + designer)
#   tools/run_qgis.sh designer <label>                        # build a layout, open the layout designer, dump + capture
#   tools/run_qgis.sh open                                    # interactive session
#
# Env: QGIS_APP (default /Applications/QGIS.app), PROFILE (default cartouche-dev),
#      QGIS_ARGS (extra QGIS options, e.g. QGIS_ARGS=--noplugins)
set -euo pipefail
ROOT="${0:A:h:h}"
QGIS_APP="${QGIS_APP:-/Applications/QGIS.app}"
EXE="$QGIS_APP/Contents/MacOS/$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$QGIS_APP/Contents/Info.plist")"
PROFILES="$ROOT/test-profiles"
PROFILE="${PROFILE:-cartouche-dev}"
mkdir -p "$PROFILES" "$ROOT/screenshots"
export CARTOUCHE_TOOLS="$ROOT/tools"  # --code scripts have no __file__

mode="${1:-open}"; shift || true
case "$mode" in
  snap)
    label="${1:-snapshot}"; shift || true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_snapshot.py" --py-args "$ROOT/screenshots" "$label" quit "$@" --
    ;;
  cycle)
    label="${1:-cycle}"; shift || true
    # start with Cartouche off so the harness can capture true stock QGIS first
    python3 "$ROOT/tools/set_profile_value.py" "$PROFILES/profiles/$PROFILE/qgis.org/QGIS4.ini" cartouche_ui enabled false
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck \
      --code "$ROOT/tools/qgis_cycle.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  docks)
    # starts with Cartouche off (stock), then on, off, on: see tools/qgis_docks.py
    label="${1:-docks}"; shift || true
    python3 "$ROOT/tools/set_profile_value.py" "$PROFILES/profiles/$PROFILE/qgis.org/QGIS4.ini" cartouche_ui enabled false
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_docks.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  ribbon)
    label="${1:-ribbon}"; shift || true
    python3 "$ROOT/tools/set_profile_value.py" "$PROFILES/profiles/$PROFILE/qgis.org/QGIS4.ini" cartouche_ui enabled true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_ribbon_scroll.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  behave)
    label="${1:-behave}"; shift || true
    python3 "$ROOT/tools/set_profile_value.py" "$PROFILES/profiles/$PROFILE/qgis.org/QGIS4.ini" cartouche_ui enabled true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck \
      --code "$ROOT/tools/qgis_behaviour.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  windows)
    label="${1:-windows}"; shift || true
    python3 "$ROOT/tools/set_profile_value.py" "$PROFILES/profiles/$PROFILE/qgis.org/QGIS4.ini" cartouche_ui enabled true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_windows.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  designer)
    label="${1:-designer}"; shift || true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_designer_probe.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  edge)
    label="${1:-edge}"; shift || true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck ${=QGIS_ARGS:-} \
      --code "$ROOT/tools/qgis_designer_edge.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  zip)
    # PROFILE=cartouche-zip tools/run_qgis.sh zip <label> <path/to.zip | installed>
    label="${1:-zip}"; shift || true
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck \
      --code "$ROOT/tools/qgis_install_zip.py" --py-args "$ROOT/screenshots" "$label" "$@" --
    ;;
  open)
    exec "$EXE" --profiles-path "$PROFILES" --profile "$PROFILE" --nologo --noversioncheck "$@"
    ;;
  *) echo "unknown mode $mode" >&2; exit 2 ;;
esac
