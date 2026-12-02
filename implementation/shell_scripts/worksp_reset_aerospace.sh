#!/bin/bash
# Restart AeroSpace so it re-discovers every window, then re-apply the config
# re-tile K and lay out A. Used by [WORKSP] Reset AeroSpace (Stream Deck / manual).
# KM runs shell actions with an empty PATH.
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
AS=/opt/homebrew/bin/aerospace
[ -x "$AS" ] || AS=$(command -v aerospace)

osascript -e 'quit app "AeroSpace"' >/dev/null 2>&1
for _ in $(seq 1 10); do pgrep -x AeroSpace >/dev/null || break; sleep 0.5; done
pgrep -x AeroSpace >/dev/null && pkill -x AeroSpace && sleep 1
open -a AeroSpace

# wait until AeroSpace answers and lists apps (max ~30 s)
for _ in $(seq 1 30); do
  n=$("$AS" list-apps 2>/dev/null | wc -l | tr -d ' ')
  [ "${n:-0}" -ge 3 ] && break
  sleep 1
done
sleep 2
"$AS" reload-config
"$AS" flatten-workspace-tree --workspace K 2>/dev/null
/bin/bash "$(dirname "$0")/worksp_layout_A.sh"
echo "AeroSpace reset: $("$AS" list-apps | wc -l | tr -d ' ') apps"
exit 0
