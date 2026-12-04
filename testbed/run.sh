#!/bin/sh
cd "$(dirname "$0")"; out=out_$(basename $1 .py).txt
timeout -k 5 ${T:-150} python3 -u "$@" > $out 2>&1 < /dev/null; echo "exit $?" >> $out
pkill -f dbserve.py; pkill -f google-chrome; tail -${N:-60} $out
