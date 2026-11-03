#!/bin/bash
# Workspace B: Mail on the left (1/3), BusyCal above BBEdit on the right (2/3).
# Run after BusyCal (re)opens: a new window lands as a plain tile and the
# arrangement is lost. Other windows on B stay where they are, after these three.
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
AS=/opt/homebrew/bin/aerospace
[ -x "$AS" ] || AS=$(command -v aerospace)

id_of() { "$AS" list-windows --workspace B --app-bundle-id "$1" --format '%{window-id}' | head -1; }

# wait up to 20 s for BusyCal to be on B
for _ in $(seq 1 20); do
  BC=$(id_of com.busymac.busycal3); [ -n "$BC" ] && break; sleep 1
done
MAIL=$(id_of com.apple.mail); BB=$(id_of com.barebones.bbedit)
[ -z "$BC" ] && { echo "BusyCal not on B" >&2; exit 0; }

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
  w=$(osascript -e 'tell application "Mail" to get bounds of window 1' | awk -F', *' '{print $3-$1}')
  [ "${w:-0}" -gt 200 ] && "$AS" resize --window-id "$MAIL" width "-$((w/3))" >/dev/null 2>&1
fi
echo "B layout restored"
exit 0
