#!/bin/sh
# For a double-click on a Mac: the same as start.sh.
exec sh "$(dirname "$0")/start.sh" "$@"
