#!/bin/bash
# Workspace A, left to right: Claude | Keyboard Maestro Editor | Obsidian (only if
# one is already on A) | every other tiled window, stacked in one accordion column.
# Never moves a window to or from A: send Obsidian to A or N yourself.
# With NOWAIT=1 (on focus of A) it does nothing when the layout is already right.
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
AS=/opt/homebrew/bin/aerospace
[ -x "$AS" ] || AS=$(command -v aerospace)

# Column widths in points (LG is 3440 wide); the stack takes what is left.
W_CLAUDE=1000; W_KM=1100; W_OBS=700
W_CLAUDE_NOOBS=1200; W_KM_NOOBS=1300

if [ -n "$NOWAIT" ]; then
  mkdir /tmp/worksp_layout_A.lock 2>/dev/null || exit 0
  trap 'rmdir /tmp/worksp_layout_A.lock' EXIT
  sleep 0.4
fi

# tiled windows on A: id|bundle-id|parent-layout|title
WINS=$("$AS" list-windows --workspace A --format '%{window-id}|%{app-bundle-id}|%{window-parent-container-layout}|%{window-title}' |
       awk -F'|' '$3!="floating" && $3!~/^macos/')
pick() { awk -F'|' -v b="$1" '$2==b{print $1; exit}' <<<"$WINS"; }
CL=$(pick com.anthropic.claudefordesktop)
KM=$(pick com.stairways.keyboardmaestro.editor)
# two Obsidian windows on A: the obsidian_claude vault gets the column
OB=$(awk -F'|' '$2=="md.obsidian" && /obsidian_claude - Obsidian/{print $1; exit}' <<<"$WINS")
[ -z "$OB" ] && OB=$(pick md.obsidian)
HEAD=(); for id in $CL $KM $OB; do HEAD+=("$id"); done
REST=(); while IFS='|' read -r id _; do
  [ -z "$id" ] && continue
  case " ${HEAD[*]} " in *" $id "*) ;; *) REST+=("$id") ;; esac
done <<<"$WINS"
[ ${#HEAD[@]} -eq 0 ] && { echo "No Claude, KM Editor or Obsidian on A"; exit 0; }

# already right? head windows tiled in root, rest in the accordion, left-to-right order
layout_ok() {
  local id p
  for id in "${HEAD[@]}"; do
    p=$(awk -F'|' -v i="$id" '$1==i{print $3}' <<<"$WINS"); [ "$p" = h_tiles ] || return 1
  done
  if [ ${#REST[@]} -gt 1 ]; then
    for id in "${REST[@]}"; do
      p=$(awk -F'|' -v i="$id" '$1==i{print $3}' <<<"$WINS"); [ "$p" = v_accordion ] || return 1
    done
  fi
  osascript -l JavaScript - "${HEAD[*]}" "${REST[*]}" <<'JS' | grep -q yes
ObjC.import('CoreGraphics')
function run(a) {
  const info = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(0, 0)))
  const x = {}; info.forEach(w => x[w.kCGWindowNumber] = w.kCGWindowBounds.X)
  const ids = s => s.split(' ').filter(Boolean)
  const h = ids(a[0]).map(i => x[i]), r = ids(a[1]).map(i => x[i])
  const ordered = h.every((v, n) => n == 0 || h[n-1] < v)
  return ordered && r.every(v => v > h[h.length-1]) ? 'yes' : 'no'
}
JS
}
[ -n "$NOWAIT" ] && layout_ok && exit 0

"$AS" flatten-workspace-tree --workspace A
"$AS" layout --workspace A --root h_tiles >/dev/null 2>&1 ||
  "$AS" layout --window-id "${HEAD[0]}" h_tiles >/dev/null 2>&1

to_left() { for _ in $(seq 1 25); do "$AS" move --window-id "$1" left --boundaries-action fail >/dev/null 2>&1 || break; done; }
# last moved ends leftmost
for ((i=${#HEAD[@]}-1; i>=0; i--)); do to_left "${HEAD[i]}"; done

# gather the rest, now all to the right of the head windows, into one accordion
if [ ${#REST[@]} -gt 1 ]; then
  # spatial order of the rest is unknown after the moves: push each to the far
  # right in turn, so REST ends up left-to-right in array order
  for id in "${REST[@]}"; do
    for _ in $(seq 1 25); do "$AS" move --window-id "$id" right --boundaries-action fail >/dev/null 2>&1 || break; done
  done
  "$AS" join-with --window-id "${REST[1]}" left >/dev/null
  for ((i=2; i<${#REST[@]}; i++)); do "$AS" move --window-id "${REST[i]}" left >/dev/null; done
  "$AS" layout --window-id "${REST[0]}" v_accordion >/dev/null
fi

"$AS" balance-sizes --workspace A
[ -z "$OB" ] && { W_CLAUDE=$W_CLAUDE_NOOBS; W_KM=$W_KM_NOOBS; }
if [ ${#REST[@]} -gt 0 ]; then
  for _ in 1 2 3; do
    [ -n "$CL" ] && "$AS" resize --window-id "$CL" width "$W_CLAUDE" >/dev/null 2>&1
    [ -n "$KM" ] && "$AS" resize --window-id "$KM" width "$W_KM" >/dev/null 2>&1
    [ -n "$OB" ] && "$AS" resize --window-id "$OB" width "$W_OBS" >/dev/null 2>&1
  done
fi
echo "A layout restored: ${#HEAD[@]} columns + ${#REST[@]} stacked"
exit 0
