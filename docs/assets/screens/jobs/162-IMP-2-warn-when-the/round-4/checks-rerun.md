GATE: FAIL
COMMIT: ee6f490d53c0cb946fea81f847f3b930afc48965

## Summary
- checks.sh failed with exit 1 in 205s
- Protected paths: none changed
- Leak check: nothing found
- Commit ee6f490

## Protected paths
None changed.

## Leak check
Nothing found.

## checks.sh
Exit 1 in 205s. Last 80 lines of checks.log:

```
== python syntax
== json
== shell syntax
== unit tests
..........................................................................F.................................................................................................
======================================================================
FAIL: test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views (tests.test_dashboard_browser_archive.DashboardArchiveBrowserTest.test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "~/code/software-factory/.worktrees/162-IMP-2-warn-when-the/tests/test_dashboard_browser_archive.py", line 190, in test_a_button_click_opens_no_drawer_and_a_title_click_does_in_both_views
    self.open_board()
    ~~~~~~~~~~~~~~~^^
  File "~/code/software-factory/.worktrees/162-IMP-2-warn-when-the/tests/test_dashboard_browser_archive.py", line 119, in open_board
    self.browse("open", self.page)
    ~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "~/code/software-factory/.worktrees/162-IMP-2-warn-when-the/tests/test_dashboard_browser_archive.py", line 86, in browse
    self.assertEqual(res.returncode, 0, f"agent-browser {' '.join(args)} failed: {res.stdout}{res.stderr}")
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: 1 != 0 : agent-browser open http://127.0.0.1:8717/dashboard.html failed: ✗ Auto-launch failed: Timed out after 30000ms waiting for Chrome to start


----------------------------------------------------------------------
Ran 172 tests in 204.566s

FAILED (failures=1)
Ran 1375 of 1375 tests in 205.1s on 8 workers
FAILED: 1 of 8 shards failed
```
