#!/bin/sh
# Runs every test. Needs Node, uv, Chrome and ~/.venvs/office (Playwright). Takes about 4 minutes.
set -e
cd "$(dirname "$0")/../.."
app/tests/run_model_tests.sh
if [ -d app/public/scans/aeropath-7 ]; then app/tests/run_scan_tests.sh; fi
/usr/bin/python3 app/tests/test_server.py
/usr/bin/python3 app/tests/test_publish.py
node --test app/tests/*.test.mjs
~/.venvs/office/bin/python app/tests/test_browser.py "$@"
~/.venvs/office/bin/python app/tests/test_cut.py
~/.venvs/office/bin/python app/tests/test_organs_browser.py "$@"
~/.venvs/office/bin/python app/tests/test_language_browser.py "$@"
if [ -d app/public/scans/read-01 ]; then ~/.venvs/office/bin/python app/tests/test_reading.py; ~/.venvs/office/bin/python app/tests/test_reading_browser.py "$@"; fi
if [ -d app/public/scans/aeropath-7 ]; then ~/.venvs/office/bin/python app/tests/test_ct_browser.py "$@"; fi
