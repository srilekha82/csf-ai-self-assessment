#!/bin/sh
# For a double-click on a Mac: the same as start.sh.
exec "$(dirname "$0")/start.sh" "$@"
