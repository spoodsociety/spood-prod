#!/bin/sh
# every suite, one after another; results in summary.txt
cd "$(dirname "$0")"; : > summary.txt
for s in a1 a2 c1 s1 d1 d2 e1 f1 g1 i1 j1 k1 m1 n1 p1 q1 r1 t1 u1 v1 w1 x1 h1 h2 h3 h4; do T=${T:-900} N=200 ./run.sh $s.py > /dev/null 2>&1; echo "## $s $(grep -c '^PASS' out_$s.txt) pass, $(grep -c '^FAIL' out_$s.txt) fail, $(tail -1 out_$s.txt)" >> summary.txt; grep '^FAIL' out_$s.txt | cut -c1-600 >> summary.txt; done
for s in c1 s1 e1 f1 d2 k1; do APP_PATH=/next/ T=900 N=200 ./run.sh $s.py > /dev/null 2>&1; cp out_$s.txt out_next_$s.txt; echo "## next/$s $(grep -c '^PASS' out_$s.txt) pass, $(grep -c '^FAIL' out_$s.txt) fail, $(tail -1 out_$s.txt)" >> summary.txt; grep '^FAIL' out_$s.txt | cut -c1-600 >> summary.txt; done
echo ALL-DONE >> summary.txt
