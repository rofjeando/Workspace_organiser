#!/bin/bash
# Called by AeroSpace's exec-on-workspace-change (env: AEROSPACE_PREV_WORKSPACE / AEROSPACE_FOCUSED_WORKSPACE).
# Only records "previous|current|epoch|macOS-frontmost-app" in /tmp/aerospace_prev_workspace so that
# finder_nomadic.sh (run by [FINDR] Activate Finder) knows which workspace you came from.
# It must NOT start the Nomadic Finder itself: the script's own workspace switch fires this hook again
# (ping-pong between workspaces, tested 2026-11-07 19:53-19:54).
front=$(/usr/bin/lsappinfo info -only bundleid "$(/usr/bin/lsappinfo front)" 2>/dev/null | sed -n 's/.*bundleID="\([^"]*\)".*/\1/p')
printf '%s|%s|%s|%s' "$AEROSPACE_PREV_WORKSPACE" "$AEROSPACE_FOCUSED_WORKSPACE" "$(date +%s)" "$front" > /tmp/aerospace_prev_workspace
exit 0
