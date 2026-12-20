#!/bin/sh
# Runs every test. Needs Node, uv, Chrome and ~/.venvs/office (Playwright). Takes about 4 minutes.
set -e
cd "$(dirname "$0")/../.."
app/tests/run_model_tests.sh
/usr/bin/python3 app/tests/test_server.py
node --test app/tests/*.test.mjs
~/.venvs/office/bin/python app/tests/test_browser.py "$@"
