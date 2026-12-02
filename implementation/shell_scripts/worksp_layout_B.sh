#!/bin/bash
# Workspace B: Mail on the left (1/3), BusyCal above BBEdit on the right (2/3).
# Run after BusyCal (re)opens: a new window lands as a plain tile and the
# arrangement is lost. Other windows on B stay where they are, after these three.
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
AS=/opt/homebrew/bin/aerospace
[ -x "$AS" ] || AS=$(command -v aerospace)

id_of() { "$AS" list-windows --workspace B --app-bundle-id "$1" --format '%{window-id}' | head -1; }
# Mail: the tiled main viewer only. A floating SSP draft (compose window) must
# neither be laid out nor mistaken for Mail's main window.
mail_id() { "$AS" list-windows --workspace B --app-bundle-id com.apple.mail --format '%{window-id} %{window-layout}' | awk '$2!="floating"{print $1; exit}'; }
# Bounds of Mail's message viewer (not "window 1", which can be a compose window)
mail_bounds() { osascript -e 'tell application "Mail" to get bounds of window of message viewer 1' 2>/dev/null | tr -d ','; }

# Called on focus of B (NOWAIT=1): skip if a run is already going
if [ -n "$NOWAIT" ]; then
  mkdir /tmp/worksp_layout_B.lock 2>/dev/null || exit 0
  trap 'rmdir /tmp/worksp_layout_B.lock' EXIT
fi

# wait up to 20 s for BusyCal to be on B (once, if called with NOWAIT)
for _ in $(seq 1 $([ -n "$NOWAIT" ] && echo 1 || echo 20)); do
  BC=$(id_of com.busymac.busycal3); [ -n "$BC" ] && break; sleep 1
done
MAIL=$(mail_id); BB=$(id_of com.barebones.bbedit)
[ -z "$BC" ] && { echo "BusyCal not on B" >&2; exit 0; }

# On focus of B: leave everything alone when the layout is already right
# (Mail left ~1/3; BusyCal above BBEdit, same left edge, both right of Mail).
if [ -n "$NOWAIT" ] && [ -n "$MAIL" ] && [ -n "$BB" ]; then
  sleep 0.4
  b() { osascript -e "tell application \"$1\" to get bounds of window 1" 2>/dev/null | tr -d ','; }
  read -r ml _ mr _ <<<"$(mail_bounds)"; read -r cl _ _ cb <<<"$(b BusyCal)"; read -r bl bt br _ <<<"$(b BBEdit)"
  if [ -n "$ml$cl$bl" ] && awk -v ml="$ml" -v mr="$mr" -v cl="$cl" -v cb="$cb" -v bl="$bl" -v bt="$bt" -v br="$br" 'BEGIN{
      d=cl-bl; if(d<0)d=-d; r=(mr-ml)/(br-ml);
      exit !(ml<cl && d<=20 && cb<=bt+20 && mr<=cl+20 && r>0.28 && r<0.38)}'; then
    exit 0
  fi
fi

"$AS" flatten-workspace-tree --workspace B
"$AS" layout --window-id "${BC}" h_tiles 2>/dev/null

to_left() { for _ in $(seq 1 12); do "$AS" move --window-id "$1" left --boundaries-action fail >/dev/null 2>&1 || break; done; }
# last moved ends leftmost: BBEdit, BusyCal, Mail -> order Mail, BusyCal, BBEdit, rest
for id in $BB $BC $MAIL; do [ -n "$id" ] && to_left "$id"; done

# stack BBEdit under BusyCal
[ -n "$BB" ] && "$AS" join-with --window-id "$BB" left >/dev/null 2>&1

# Mail one third: balance, then shrink Mail by a third of its width
if [ -n "$MAIL" ]; then
  "$AS" balance-sizes --workspace B
  w=$(osascript -e 'tell application "Mail" to get bounds of window of message viewer 1' | awk -F', *' '{print $3-$1}')
  [ "${w:-0}" -gt 200 ] && "$AS" resize --window-id "$MAIL" width "-$((w/3))" >/dev/null 2>&1
fi
echo "B layout restored"
exit 0
