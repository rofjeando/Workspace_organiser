#!/bin/bash
# SketchyBar "stack companion": one app icon per window in an accordion (stacked)
# container of the focused AeroSpace workspace, then one per floating window
# (tinted). The front one is highlighted; clicking an icon brings that window to
# the top. Inactive macOS tabs are off screen and get no icon.
#   sketchybar_stack.sh setup   -> create the bar items (called from sketchybarrc)
#   sketchybar_stack.sh         -> refresh (SketchyBar calls this)
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
export LC_ALL=en_US.UTF-8
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
AS=/opt/homebrew/bin/aerospace; [ -x "$AS" ] || AS=$(command -v aerospace)
SB=$(command -v sketchybar)
MAX=14

if [ "$1" = setup ]; then
  "$SB" --add event aerospace_focus_change
  # on the left, between the workspace labels and the front-window title, so the
  # first icon always starts at the same place
  for ((i=0; i<MAX; i++)); do
    "$SB" --add item stack.$i left --set stack.$i drawing=off icon.drawing=off \
      background.height=22 background.corner_radius=5 background.color=0x66ffffff \
      background.image.scale=0.7 padding_left=$((i ? 2 : 24)) padding_right=2
    "$SB" --move stack.$i before frontwin 2>/dev/null
  done
  "$SB" --add item stackctl right \
    --set stackctl drawing=off updates=on update_freq=3 script="$SELF" \
    --subscribe stackctl aerospace_workspace_change aerospace_focus_change front_app_switched
  exit 0
fi

WS=$("$AS" list-workspaces --focused | head -1)
# sorted by window id, so icons keep their place when the front window changes
ALL=$("$AS" list-windows --workspace "$WS" --format '%{window-id}|%{window-parent-container-layout}|%{app-bundle-id}|%{app-name}|%{window-title}' |
      sort -t'|' -k1,1n)
STACK=$(awk -F'|' '$2 ~ /accordion/' <<<"$ALL")
[ "$(grep -c . <<<"$STACK")" -lt 2 ] && STACK=""
# floating windows: only those on screen (an inactive tab is not), even a single one
FLOAT=$(awk -F'|' '$2=="floating" && $3!="com.stairways.keyboardmaestro.engine"' <<<"$ALL")
if [ -n "$FLOAT" ]; then
  SHOWN=$(osascript -l JavaScript -e 'ObjC.import("CoreGraphics")
    ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(1, 0))).map(w => w.kCGWindowNumber).join(" ")')
  FLOAT=$(awk -F'|' -v s=" $SHOWN " 'index(s, " " $1 " ")' <<<"$FLOAT")
fi
WINS=$(printf '%s\n%s\n' "$STACK" "$FLOAT" | grep .)
COUNT=$(grep -c . <<<"$WINS")

# front window of the stack = first of its ids in the on-screen front-to-back order
FRONT=""
if [ "$COUNT" -gt 0 ]; then
  FRONT=$(osascript -l JavaScript - $(cut -d'|' -f1 <<<"$WINS") <<'JS'
ObjC.import('CoreGraphics')
function run(ids) {
  const l = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(1, 0)))
  const w = l.find(w => ids.includes(String(w.kCGWindowNumber)))
  return w ? String(w.kCGWindowNumber) : ''
}
JS
)
fi

ARGS=(); i=0
while IFS='|' read -r id layout bundle app title; do
  [ -z "$id" ] && continue
  [ $i -ge $MAX ] && break
  # a short title only where the icon is not enough: the front window, or two windows of one app
  same=$(awk -F'|' -v b="$bundle" '$3==b' <<<"$WINS" | grep -c .)
  label="${title:-$app}"; [ ${#label} -gt 18 ] && label="${label:0:17}…"
  show=off; [ "$same" -gt 1 ] && show=on
  hl=off; [ "$id" = "$FRONT" ] && { hl=on; show=on; }
  lpad=0; [ $show = on ] && lpad=4
  idle=0x00000000; [ "$layout" = floating ] && idle=0x553b82f6
  ARGS+=(--set stack.$i drawing=on width=dynamic
         "background.image=app.$bundle" background.image.drawing=on background.drawing=on
         "background.color=$([ $hl = on ] && echo 0x88ffffff || echo $idle)"
         icon.drawing=on "icon= " icon.width=26 icon.padding_left=0 icon.padding_right=0
         background.image.padding_left=3
         "label=$label" label.drawing=$show label.padding_left=$lpad label.padding_right=6
         "click_script=$AS focus --window-id $id; $SB --trigger aerospace_focus_change")
  i=$((i+1))
done <<<"$WINS"
for ((; i<MAX; i++)); do ARGS+=(--set stack.$i drawing=off); done
"$SB" "${ARGS[@]}"
