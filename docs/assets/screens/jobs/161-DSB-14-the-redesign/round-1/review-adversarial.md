VERDICT: CHANGES

## Summary
- I attacked the header and totals move, the view switch, the `open` card marking (`markOpen` in drawer.js), the drawer's `data-state`, the gradient and open-card cascade in dashboard.css, the PR status chip tones, the font-size scan and its self-check, and the phone layout.
- One proved failure. `#totals` now sits in the top bar with `white-space: nowrap`. A realistic archive total, four-figure cost and tens of millions of tokens, makes the page scroll sideways at 360px. This breaks requirement 21. The same data on the base passes, because there the totals wrapped in the footer.
- The open-card class, the drawer state, the Conflict/Merged pill specificity, the state-border cascade with `.card.open`, and the font-size scan all held up.

## Caused by this change
1. [build] [PROVED] A long totals line makes the phone page scroll sideways (requirement 21, "The page does not scroll sideways at 360px and 390px"). Where: `factory/dashboard/dashboard.css` `.totals { ... white-space: nowrap; }` (header section), together with `#totals` moving into `.bar-end` in `factory/dashboard.html`. On the base, the totals were a plain footer `span` that wrapped at spaces.
   Test (tests/test_adversarial_dsb14.py in the scratch worktree):
   ```python
   """Adversarial checks for the DSB-14 redesign."""
   import unittest

   from tests.test_dashboard_browser_archive import DashboardArchiveBrowserTest, HEADER


   class AdversarialHeaderTest(DashboardArchiveBrowserTest):
       def test_adv_big_archive_totals_do_not_scroll_the_phone_page_sideways(self):
           # A project with a long history: the archive's cost reaches four figures and tokens tens of millions.
           for n in range(30):
               self.write_job(f"{100 + n}-old", stage="merged", ended="2026-01-01T00:00:00Z",
                              archived="2026-04-01T00:00:00Z", cost_usd=41.5,
                              tokens={"input": 1000, "output": 50000, "cache_write": 200000, "cache_read": 1500000})
           self.serve()
           for width in ("360", "390"):
               with self.subTest(width=width):
                   self.browse("set", "viewport", width, "800")
                   self.browse("open", self.base + "/archived-jobs")
                   header = self.wait_for(HEADER, lambda h: "archived" in h["totals"], "the archive's totals")
                   self.assertTrue(header["scroll"], header)


   if __name__ == "__main__":
       unittest.main()
   ```
   Command: `python3 -m unittest tests.test_adversarial_dsb14`.
   Input: 30 archived jobs at $41.50 each, a 360px viewport, `/archived-jobs`. Expected: `document.documentElement.scrollWidth <= window.innerWidth` (requirement 21). Actual: `{'totals': '30 archived · $1245.00 API-equivalent · 52.5M tok', 'scroll': False}` at 360px. 390px passed. On `origin/main`, the same data at 360px and 390px does not scroll: I ran the same scenario there with a scroll-only check and it passed. So this change caused it.
   Damage: on a phone, any project whose board or archive total reaches about 47 characters (a four-figure cost is enough) gets a page that scrolls sideways. That is exactly the long-lived project whose archive the owner opens. Possible fixes: let `.totals` wrap at 640px or less, or let it shrink with `min-width: 0` and `overflow-wrap`. Then add a long-totals case to the phone header test.

## Found, not caused by this change
None.

## Hunted, nothing broke
- `markOpen` (drawer.js): it runs at the start of every `refreshDrawer`, which `poll` calls right after `render`, so the class comes back on each redraw. Opening card B while A is open removes `open` from A. `closeDrawer` clears every `.card.open`. A card that left the board leaves the drawer's state alone, as the comment says. `data-state` is set or deleted each time, so an earlier card's gradient can't stay on a card that has no state.
- Cascade: `.card.open { border-color: muted }` comes before the state rules that set `border-color: transparent` at the same specificity, so state cards keep their gradient when open. The `background` shorthand resets `background-color`, but the `--surface` padding-box layer follows `.card:hover, .card.open`, so hover and open still show `--card-hover`.
- PR chip: `.chip.pr-status.bad` (0,3,0) beats the later `.chip.bad` (0,2,0), so Conflict is a tint with no border and the round's unreadable chip keeps its solid border. `Merged` maps to `merged`. Draft, Open and Closed fall through to the `:not()` rule. `board.py` emits no other words.
- Body and card `open`: the drawer rules are scoped to `body.open`, so the card's `open` class can't open the scrim or the drawer, and the other way round.
- View switch: `board.archived` is in both views' JSON (`board.py` line 83). Relative hrefs resolve correctly from `/archived-jobs`. The archive totals count `board.jobs.length`, which matches the drawn cards.
- Font-size scan: the self-check covers `font-size`, the `font:` shorthand and a `--text-xs` token change. No `em` or `rem` font size below the token blocks goes under 11px.
- Reduced motion: every `animation:` user (`.pulse`, `.chip.wait`, `.chip.resolver-run`, `.chip.stage-run`) is listed, and the card's transition is turned off too.
- Phone header at 360px and 390px with the fixture totals, and at 390px with the long totals: no sideways scroll.

## Where I ran
- Worktree: .worktrees/161-DSB-14-the-redesign-adversarial
- Ran: `python3 -m unittest tests.test_adversarial_dsb14` on the branch → 1 failure (`test_adv_big_archive_totals_do_not_scroll_the_phone_page_sideways`, width=360, scroll False). The 16 inherited archive browser tests passed.
- Ran: the same scenario with a scroll-only check on `origin/main` → OK, so the branch caused the failure.
- No test: factory/dashboard/board.js → I checked the `Merged` tone, the pulse `role` and the totals format by reading, and the archive tests cover them.
- No test: factory/dashboard/drawer.js → the open-class and data-state paths were traced by reading. The builder's open-card browser test covers open, redraw and close.
- No test: factory/dashboard/main.js → `viewSwitch` is covered by the inherited view-switch browser test, which passed.
- No test: factory/dashboard/dm-sans-latin.woff2, factory/dashboard/dm-sans-OFL.txt, manifest.json → byte copies and list entries. The installed-files test covers them.
- No test: tests/*.py, README.md, docs/dashboard/*.md → tests and prose, not behaviour.
