# UCIE P10 background console regression acceptance

Owner requirement: a scheduled background operation must not interrupt the user with a console window. Keep deliberate interactive CLI behavior available, retain bounded diagnostic output, and never hide errors by reporting success.

Observed source: existing owner install_internal_minute_task.ps1 starts the exact UCIE-Internal-Minute task using python.exe in the current user's Interactive/Limited session. Both runtime_pipeline subprocess launch sites lacked an explicit Windows no-console flag. Existing owner rearm attestation had an exact python.exe action check. Do not replace the task with a different identity, elevate its principal, shorten the interval, force a dispatch or touch the hourly collector.

Development candidate:
- runtime_pipeline.py: CREATE_NO_WINDOW for both Windows child process launch levels; preserve argv, no shell and stdio behavior.
- p10_owner_single_live_rearm_v02.py: accept only the original exact console interpreter or the exact sibling pythonw.exe with unchanged entrypoint, working directory, owner, privilege and cadence; hide the attestation subprocess console.
- internal_minute_tick.py and install_internal_minute_task.ps1: owner-native source candidate switches the existing minute action to pythonw.exe; bounded rotating JSONL local status and failure log; native no-dispatch probe. Live owner source candidate remains separate from the isolated development branch until reconciled and committed.

Customer release gate (required for every applicable background launcher, not proof that all customer paths are already covered):
1. Inspect exact installed task/service/startup identity and child launches. No console on ordinary scheduled background invocation. Retain declared user permission and cadence.
2. Native Windows check in the intended interactive recipient session: no parent or child console; normal task completion; valid diagnostic result, including explicit failure and log rotation; no unrequested UI. A no-console flag or mock test alone is insufficient.
3. Check install/reinstall/upgrade/restart behavior; preserve prior task settings and recovery backup. No new task or external process without authorization.
4. Preserve visible deliberate foreground CLI and owner-visible error state. Do not suppress exit failures.
5. Hold release for unresolved visible-window regressions. Record exact source commit, interpreter, task/action identity, native evidence and recipient acceptance separately.

The isolated test_p10_windowless_contract_v01.py checks the two child launch sites and owner task identity compatibility; it does not certify a real task, customer installer, recipient UI, or deployment. Owner-native migration must independently validate preimage SHA and task identity, backup and verify the source changes, verify no-console probe and natural tick; preserve the old checkout and unrelated tasks. No production or customer acceptance is inferred.
