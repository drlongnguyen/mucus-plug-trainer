#!/bin/sh
# Runs every test like run_all.sh, in independent parts side by side. Takes about 1.5 minutes. Extra arguments go to the browser tests.
cd "$(dirname "$0")/../.." || exit 1
OUT=$(mktemp -d); PY=~/.venvs/office/bin/python; N=0
part() { N=$((N + 1)); name=$1; shift; ( "$@" > "$OUT/$name.log" 2>&1; echo $? > "$OUT/$name.exit" ) & }
browser() { # name, file, class, part, parts
  tests=$(grep -oE 'def test_[a-z0-9_]+' "app/tests/$2.py" | awk -v p="$4" -v n="$5" -v c="$3" '(NR - 1) % n == p { print c "." $2 }')
  part "$1$4" env TEST_PORT=$((18790 + PORTS)) $PY "app/tests/$2.py" $EXTRA $tests; PORTS=$((PORTS + 20))
}
EXTRA="$*"; PORTS=20
for p in 0 1; do
  part model$p app/tests/run_model_tests.sh $(grep -oE 'def test_[a-z0-9_]+' app/tests/test_model.py | awk -v p=$p '(NR - 1) % 2 == p { print "-k " $2 }')
done
part quick sh -c '/usr/bin/python3 app/tests/test_server.py && /usr/bin/python3 app/tests/test_publish.py && node --test app/tests/*.test.mjs'
[ -d app/public/scans/aeropath-7 ] && part scans env MODULES="test_scan test_lungs" app/tests/run_scan_tests.sh
part cut $PY app/tests/test_cut.py
[ -d app/public/scans/read-01 ] && part cases $PY app/tests/test_reading.py
part organs env MODULES="test_vessels test_joints test_heart" app/tests/run_scan_tests.sh
for p in 0 1 2 3 4 5 6; do browser explore test_browser BrowserTest $p 7; done
for p in 0 1 2 3; do browser stage3 test_organs_browser OrgansTest $p 4; done
for p in 0 1; do browser language test_language_browser LanguageTest $p 2; done
[ -d app/public/scans/aeropath-7 ] && browser ct test_ct_browser CtTest 0 1
[ -d app/public/scans/read-01 ] && browser reading test_reading_browser ReadingBrowser 0 1
wait
bad=0
for e in "$OUT"/*.exit; do n=$(basename "$e" .exit); r=$(cat "$e")
  echo "$n: $([ "$r" = 0 ] && echo OK || echo FAILED) $(grep -hE '^Ran|ℹ (pass|fail)' "$OUT/$n.log" | tr '\n' ' ')"
  [ "$r" = 0 ] || { bad=1; grep -E '^(FAIL|ERROR)|Error' "$OUT/$n.log" | cut -c1-300; }
done
rm -r "$OUT"; exit $bad
