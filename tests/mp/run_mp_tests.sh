#!/bin/sh
# All multiplayer tests (run on the Spark through spark-claim, never on the Mac). mp-core needs zig only to rebuild; the tests use the committed wasm.
set -e
cd "$(dirname "$0")/../.."
[ -x mp-core/build/test_core ] && mp-core/build/test_core
node mp-core/test/test_lockstep.cjs
python3 tests/test_mp_probe_flag.py
python3 tests/test_mp_replay.py
python3 tests/test_mp_lockstep.py
