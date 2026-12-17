#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

SESSION="agent-selftest-$$"
SESSION2="agent-selftest2-$$"
fails=0

pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; fails=$((fails + 1)); }

echo "== tmux skill self-test =="

command -v tmux >/dev/null 2>&1 && pass "tmux is installed" || { fail "tmux is not installed"; exit 1; }

# run.sh: usage error on too few args
if scripts/run.sh "$SESSION" >/dev/null 2>&1; then
  fail "run.sh should reject missing command argument"
else
  pass "run.sh rejects missing command argument"
fi

# run.sh: creates session and executes command
RUN_OUT=$(scripts/run.sh "$SESSION" "echo HELLO_FROM_TEST")
if echo "$RUN_OUT" | grep -q "HELLO_FROM_TEST"; then
  pass "run.sh created session and command output appeared"
else
  fail "run.sh output missing expected text"
fi

if tmux has-session -t "$SESSION" 2>/dev/null; then
  pass "session exists after run.sh"
else
  fail "session missing after run.sh"
fi

# run.sh: reuses existing session (no duplicate error)
scripts/run.sh "$SESSION" "echo SECOND_COMMAND" >/dev/null
pass "run.sh reused existing session without error"

# wait_for.sh: detects a pattern that appears after a delay
scripts/run.sh "$SESSION" "sh -c 'sleep 2; echo DONE_WAITING'" >/dev/null
if scripts/wait_for.sh "$SESSION" "DONE_WAITING" 10 >/tmp/tmux_test_wait.out 2>&1; then
  pass "wait_for.sh detected pattern before timeout"
else
  fail "wait_for.sh failed to detect pattern"
fi

# wait_for.sh: times out correctly with non-zero exit
scripts/run.sh "$SESSION2" "sh -c 'sleep 30'" >/dev/null
if scripts/wait_for.sh "$SESSION2" "THIS_NEVER_APPEARS_XYZ" 2 >/tmp/tmux_test_timeout.out 2>&1; then
  fail "wait_for.sh should have timed out but returned 0"
else
  pass "wait_for.sh correctly times out with non-zero exit"
fi

# read.sh: returns expected content
READ_OUT=$(scripts/read.sh "$SESSION" 20)
if echo "$READ_OUT" | grep -q "DONE_WAITING"; then
  pass "read.sh returned expected content"
else
  fail "read.sh missing expected content"
fi

# cleanup.sh: kills sessions matching an exact-name prefix
CLEANUP_OUT=$(scripts/cleanup.sh "$SESSION")
if echo "$CLEANUP_OUT" | grep -q "Killed 1 session"; then
  pass "cleanup.sh reported killing the session"
else
  fail "cleanup.sh did not report killing the session (got: $CLEANUP_OUT)"
fi

if tmux has-session -t "$SESSION" 2>/dev/null; then
  fail "session still exists after cleanup.sh"
else
  pass "session no longer exists after cleanup.sh"
fi

# cleanup.sh: no matching sessions -> exit 0, informative message
NOMATCH_OUT=$(scripts/cleanup.sh "agent-nothing-matches-this-$$")
if echo "$NOMATCH_OUT" | grep -q "No sessions found"; then
  pass "cleanup.sh handles no-match case cleanly"
else
  fail "cleanup.sh no-match message unexpected (got: $NOMATCH_OUT)"
fi

# final cleanup of the timeout-test session
scripts/cleanup.sh "$SESSION2" >/dev/null

echo
if [ "$fails" -eq 0 ]; then
  echo "== all tests passed =="
  exit 0
else
  echo "== $fails test(s) failed =="
  exit 1
fi
