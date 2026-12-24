VERDICT: CHANGES

## Summary
- Checked all 30 tokens in both blocks against the two DESIGN.md tables with a script. All 60 values match exactly. `--mono` is in `:root` only.
- Tried to get past the colour scan in `tests/test_dashboard.py` with 7 kinds of input. It caught 6. It misses a declaration that comes after a nested child rule (CSS nesting).
- Ran `theme.js` in the browser against blocked storage (localStorage throws), the `no-preference` setting, a stored value it doesn't know (`Dark`), and 320/360/390px phone widths. All passed.
- Broke it: after a toggle on the archive, browser Back brings the board back from the back-forward cache, still in the old theme, even though the opposite choice is stored.

## Caused by this change
1. [build] [REASONED] Browser Back shows the theme from before the toggle, not the stored choice. Where: `factory/dashboard/theme.js:23` (the theme is read once, when the script runs) and `theme.js:25-37` (no `pageshow` or `storage` listener). Why: the two views are separate documents linked by `#view-link`, and the page keeps no open connection (it polls with fetch), so Chrome can keep it in the back-forward cache. On Back the page comes back from that cache and `theme.js` never runs again. Test (in the scratch worktree as `tests/test_dashboard_browser_theme_adv.py`):
   ```python
   from tests.test_dashboard_browser_theme import DashboardThemeBrowserTest as B, DARK_BG, TO_LIGHT, CARDS, VIEW

   class Adv(B):
       def test_back_after_toggling_on_the_archive_shows_the_stored_theme(self):
           self.open_board("light")
           self.browse("click", "#view-link")
           self.wait_for(VIEW, lambda v: v == "Board", "archive")
           self.browse("click", "#theme-toggle")
           self.assertTheme(DARK_BG, TO_LIGHT, "moon")
           self.browse("back")
           self.wait_for(CARDS, lambda c: "010-merged" in c, "board after back")
           stored = self.eval("JSON.stringify(localStorage.getItem('factory-theme'))")
           self.assertEqual(stored, "dark")
           self.assertTheme(DARK_BG, TO_LIGHT, "moon")
   ```
   Command: `python3 -m unittest tests.test_dashboard_browser_theme_adv.Adv.test_back_after_toggling_on_the_archive_shows_the_stored_theme`. Input: light system setting, open the board, go to the archive, switch to dark, press Back. Expected (my reading): dark, the stored choice. Actual: storage holds `dark`, but the board shows `rgb(232, 230, 223)` (light), the sun icon and "Switch to dark theme". `theme.js` doesn't exist on `origin/main`, so this is new behaviour. A second open tab has the same problem: it never sees a toggle made in another tab.
   Not proved because: no criterion decides Back navigation. Spec criteria 7, 8 and 10 cover only a reload and opening `/archived-jobs`, and I chose the expected value myself. Check: decide whether the stored choice should win on a page restored by Back. If it should, re-apply it in a `pageshow` handler when `event.persisted` is true, and set the toggle's name again. A `storage` listener would cover the second tab too. Damage: the owner switches the theme on the archive, goes Back, and sees the board in the theme they just turned off.
2. [build] [PROVED] The colour scan misses a literal colour that follows a nested child rule. Where: `tests/test_dashboard.py`, `colour_literals`, the pattern `r"[{;]\s*[\w-]+\s*:\s*([^;{}]+)"`. It only finds a declaration that comes right after `{` or `;`. A declaration after a nested rule's closing `}` is valid CSS nesting, and the scan skips it. Test (in the scratch worktree as `tests/test_dashboard_adv_scan.py`):
   ```python
   import unittest
   from tests.test_dashboard import CSS, colour_literals

   class ScanAdv(unittest.TestCase):
       def test_nested_after_child_rule(self):
           css = CSS.read_text() + ".x { &:hover { opacity: 1; } color: #abc; }\n"
           self.assertEqual(["#abc"], colour_literals(css))
   ```
   Command: `python3 -m unittest tests.test_dashboard_adv_scan`. Input: `.x { &:hover { opacity: 1; } color: #abc; }` appended to `dashboard.css`. Expected: `['#abc']`, because spec requirement 2 says no declaration below the token blocks may hold a literal colour, and requirement 7 says the test must fail on any such colour. Actual: `[]`. Damage: a hard-coded dark colour in nested CSS (step 14 restyles the page) would pass `test_no_literal_colour_outside_the_token_blocks` and look wrong in light mode. The stylesheet uses no nesting today, so this is a gap in the guard and doesn't break the current page. A fix: scan after `}` as well (`[{};]`), or scan every `prop: value` pair once the selectors are gone.

## Found, not caused by this change
1. [REASONED] The header's `.meta` and the card's `.meta` share one class. Where: `factory/dashboard/dashboard.css:202`. `.meta { display: flex; gap: 10px; margin-top: 8px; font-family: var(--mono); font-size: 10.5px; ... }` is the card rule, and it also lays out the header's `.meta`. The new `header .meta { align-items: center; }` relies on that by accident. Not proved because nothing breaks today. Check: this happens before this change and doesn't block. Step 14 restyles both and should split them.

## Hunted, nothing broke
- Token values: a script compared the 30 DESIGN.md rows with both blocks. All dark and light values match exactly, each block has `color-scheme`, and `--mono` is in `:root` only.
- Colour scan input that it caught: a colour inside `@media`, `.x{color:red}` with no spaces, `color-mix(..., white)`, `RGB(0 0 0)` in uppercase, `#FFF!important`, and a value split over lines. The `color-mix` and `color(` patterns don't overlap. `var(--red)` isn't counted as a named colour.
- `theme.js`: localStorage that throws on access (an init script redefines `window.localStorage`): the page follows the light system setting, the toggle still flips it, and `agent-browser errors` is empty. `no-preference` gives dark. A stored `Dark` (wrong case) is ignored and the system setting wins.
- Keyboard: the drawer's global `keydown` handler only acts inside `[data-job]`, so Enter on the toggle does nothing else. `main.js` rewrites only `#status`, `#repo`, `#view-link`, `#board` and `#banner`, never `.meta` itself, so polling doesn't remove the toggle.
- Phone: at 320, 360 and 390px the toggle stays 32x32 inside the viewport, and `scrollWidth == innerWidth`, so there is no sideways scroll.
- Paths: `/archived-jobs` loads `dashboard/theme.js` relative to its own path, the same way it loads the stylesheet. Covered by the builder's case (f), which passed in my run.

## Where I ran
- Worktree: .worktrees/160-DSB-13-light-mode-adversarial
- Ran: `python3 -m unittest tests.test_dashboard_browser_theme_adv` → the builder's 6 theme cases, the 6 archive cases and my blocked-storage, no-preference and phone cases passed. `test_back_after_toggling_on_the_archive_shows_the_stored_theme` FAILED (light shown, dark stored). On `origin/main` `theme.js` doesn't exist, so this is caused by this change.
- Ran: `python3 -m unittest tests.test_dashboard_browser_theme_adv.Adv.test_an_unknown_stored_value_falls_back_to_the_system` → passed.
- Ran: `python3 -m unittest tests.test_dashboard_adv_scan` → 6 passed, `test_nested_after_child_rule` FAILED (`[] != ['#abc']`).
- Ran: a script comparing the DESIGN.md token rows with the two CSS blocks → 30 rows, no difference.
- No test: README.md, docs/dashboard/PLAN.md, docs/dashboard/DEVLOG.md → prose and plan text, no behaviour to break.
- No test: manifest.json, tests/dashboard_page.py → list entries, covered by the passing `DashboardModulesTest`.
