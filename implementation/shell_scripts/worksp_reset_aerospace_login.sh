#!/bin/bash
# At login: check AeroSpace and rebuild the fixed workspaces (waits for the login items).
# (Execute Shell Script takes no arguments, hence this wrapper.)
exec /usr/bin/python3 -I "$(dirname "$0")/worksp_rebuild.py" --login
