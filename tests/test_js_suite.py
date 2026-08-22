"""Runs the JavaScript test suite (tests/js/) as part of `pytest`.

Spec 11.4 carried "adopt a JS test runner so sortRows-style comparator logic
is covered by CI rather than by a browser check" from phase to phase. Node 18+
ships `node:test` and `node:assert` in the standard library, so this needs no
package.json, no npm install, and no new dependency - which is what kept
making it easy to defer.

Wiring it into pytest rather than leaving it as a separate command is
deliberate: a second test command that has to be remembered is a test suite
that stops being run. If Node is absent the tests skip loudly rather than
passing silently.
"""
import os
import shutil
import subprocess

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS_TEST_DIR = os.path.join(REPO_ROOT, "tests", "js")

# A directory argument makes `node --test` treat the path itself as a CommonJS
# entry point on Windows and fail with MODULE_NOT_FOUND; the glob is what makes
# it enumerate the files.
JS_TEST_GLOB = "tests/js/*.test.mjs"


def _node():
    return shutil.which("node")


def test_the_js_test_directory_exists_and_is_not_empty():
    """A green run because there was nothing to run is not a green run."""
    assert os.path.isdir(JS_TEST_DIR), "tests/js/ is missing"
    files = [f for f in os.listdir(JS_TEST_DIR) if f.endswith(".test.mjs")]
    assert files, "tests/js/ contains no .test.mjs files"


# The suite runs twice. The UK is a non-negative-offset zone all year, which
# is precisely why a date-only string parsed as UTC midnight looked correct
# here and rendered a day early everywhere west of Greenwich. A timezone the
# developer never sits in is the only thing that catches that class of bug,
# and V8 caches the zone on first use so it cannot be switched mid-process.
TIMEZONES = [
    None,                     # whatever the machine is set to
    "America/Los_Angeles",    # UTC-7/8: where date-only parsing breaks
]


@pytest.mark.skipif(_node() is None, reason="Node.js is not installed")
@pytest.mark.parametrize("tz", TIMEZONES, ids=lambda t: t or "local")
def test_javascript_suite_passes(tz):
    env = dict(os.environ)
    if tz:
        env["TZ"] = tz
    result = subprocess.run(
        [_node(), "--test", JS_TEST_GLOB],
        cwd=REPO_ROOT, capture_output=True, text=True, env=env,
    )
    combined = result.stdout + result.stderr

    # `node --test` exits 0 when it matches no files, so the exit code alone
    # would let a renamed directory look like a pass.
    assert "# pass " in combined, (
        "node --test produced no summary - did it match any files?\n" + combined[-2000:]
    )
    passed = int(combined.split("# pass ", 1)[1].split("\n", 1)[0].strip())
    assert passed > 0, "the JS suite ran zero tests\n" + combined[-2000:]

    assert result.returncode == 0, (
        "JavaScript tests failed:\n" + combined[-4000:]
    )
