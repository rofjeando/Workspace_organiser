#!/bin/bash
# At login: let the login items launch, then run the AeroSpace reset once.
# (Execute Shell Script takes no arguments, hence a separate wrapper.)
sleep 25
exec "$(dirname "$0")/worksp_reset_aerospace.sh"
