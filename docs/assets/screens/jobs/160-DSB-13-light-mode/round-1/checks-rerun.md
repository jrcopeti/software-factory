GATE: FAIL
COMMIT: dfdb554bd409a7baeb8af6f8f65929abfaa2543e

## Summary
- checks.sh failed with exit 1 in 187s
- Protected paths: none changed
- Leak check: nothing found
- Commit dfdb554

## Protected paths
None changed.

## Leak check
Nothing found.

## checks.sh
Exit 1 in 187s. Last 80 lines of checks.log:

```
== python syntax
== json
== shell syntax
== unit tests
...........................................................................F............................................................................................
======================================================================
FAIL: test_the_header_items_stay_on_one_line_each_on_a_phone (tests.test_dashboard_browser_archive.DashboardArchiveBrowserTest.test_the_header_items_stay_on_one_line_each_on_a_phone) (width='360')
----------------------------------------------------------------------
Traceback (most recent call last):
  File "~/code/software-factory/.worktrees/160-DSB-13-light-mode/tests/test_dashboard_browser_archive.py", line 323, in test_the_header_items_stay_on_one_line_each_on_a_phone
    self.browse("set", "viewport", width, "800")
    ~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "~/code/software-factory/.worktrees/160-DSB-13-light-mode/tests/test_dashboard_browser_archive.py", line 79, in browse
    self.assertEqual(res.returncode, 0, f"agent-browser {' '.join(args)} failed: {res.stdout}{res.stderr}")
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: 1 != 0 : agent-browser set viewport 360 800 failed: ✗ Auto-launch failed: Timed out after 30000ms waiting for Chrome to start


----------------------------------------------------------------------
Ran 168 tests in 186.096s

FAILED (failures=1)
Ran 1340 of 1340 tests in 186.7s on 8 workers
FAILED: 1 of 8 shards failed
```
