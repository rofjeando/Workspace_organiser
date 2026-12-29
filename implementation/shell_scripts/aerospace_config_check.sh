#!/bin/bash
# At login AeroSpace can start before Dropbox: ~/.aerospace.toml (a link into Dropbox) is then
# unreadable and AeroSpace runs on its built-in defaults. Wait, and reload until ours is loaded.
# INSTALLED COPY (launchd cannot run scripts from Dropbox):
#   ~/Library/Application Support/worksp/aerospace_config_check.sh
# LaunchAgent: com.tsukadjed.aerospace-config-check
AS="${AS:-/opt/homebrew/bin/aerospace}"
LOG="${LOG:-$HOME/Library/Logs/aerospace_config_check.log}"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
for _ in $(seq 1 "${TRIES:-60}"); do
  path=$("$AS" config --config-path 2>/dev/null)
  case "$path" in
    "") ;;                                             # AeroSpace not answering yet
    *default-config.toml) "$AS" reload-config >/dev/null 2>&1 && log "reload-config sent" ;;
    *) log "config OK: $path"; exit 0 ;;
  esac
  sleep "${PAUSE:-5}"
done
log "GAVE UP: AeroSpace still not on the user config (last: ${path:-no answer})"
exit 1
