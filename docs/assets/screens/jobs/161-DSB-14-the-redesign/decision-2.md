APPROVE

## Summary
- Step 14 of the dashboard epic: the board, cards, chips, drawer and archive now follow `docs/dashboard/DESIGN.md` and the mockup in both themes, with DM Sans bundled locally.
- Round 1 found a phone-width sideways scroll from a long total (adversarial) and four surviving mutants. Round 2 fixed the scroll with one CSS rule and added tests that kill all four mutants.
- Round 2's gate passed at the PR head (99aaa07): checks.sh 1357/1357, no protected paths, no leaks. All six reviews are PASS, and the UI and UX reviewers checked the page in a browser.
- The change stays inside intake's Scope (styling, markup, small JS changes, tests, docs). It touches no `escalate_paths` file and nothing in the server, `factory/lib/` or `factory/bin/`.
- PLAN row 14 is marked done (#487), and DEVLOG has the Step 14 entry.

## Why
Every acceptance criterion has convincing evidence, and I re-ran the key ones myself. The gate and all reviews pass, and the review notes are only optional polish or brittleness remarks, not defects. The change has no money, access, identity, pipeline, schema, email or production-data effect. The bundled font is a static asset that was already in the repo, not a package dependency. The spec's three assumptions (the two-link switch, keeping the repo name, the `<n> archived` totals) are UI choices that follow the approved mockup or keep current behaviour. None of them is a business decision.

## Acceptance criteria
1. Font files bundled and installed: met. I re-ran both `cmp` commands (exit 0) and checked that manifest.json lists both files.
2. One local `@font-face`, no other origin: met. I found one `@font-face` and no `http` in the CSS or HTML. The browser resource test passed at the gate.
3. No text under 11px: met. I re-ran `tests.test_dashboard` (41 tests OK) and the 10px grep, which prints nothing.
4. Colour blocks unchanged, tokens defined, no literal colour: met. The colour and token tests pass, and build.md cites the greps.
5. Columns at least 376px, sideways scroll, no arrows: met. `grep -c 360px` prints 0, and the Column test passes.
6. Phone layout: met. The source and browser phone tests pass, including round 2's long-total case. The UI and UX reviewers confirmed scrollWidth 360 in a browser.
7. Chip rows and the 40px label: met. The chips test passes, and build.md cites the grep.
8. Eight chips fit in both themes: met. The seven-reviewer test has a subtest for each theme.
9. Reduced motion: met. The reduced and pulsing tests pass, and a new card-transition test was added.
10. States told apart without colour: met. The states browser test covers both themes.
11. Icon buttons have an SVG and a matching label, and no `×`: met. The browser test passes, and the grep prints 0.
12. The open card's class: met. `markOpen()` in drawer.js adds the class, keeps it across redraws and clears it on close, and a browser test covers it.
13. View switch and archive totals: met. I checked the `viewSwitch()` and `render()` diffs. The archive browser tests pass, and no `view-link` is left.
14. Theme tests: met. They passed at the gate.
15. Drawer, archive and board browser tests: met. They passed at the gate, and the Merged chip is checked on both the card and the drawer.
16. Looks like the mockup in both themes: met. Builder, UI and UX each compared it in agent-browser, and the reviewers did so in dark and light.
17. Plan, devlog and DESIGN.md: met. I checked that the PLAN row ends in `| done 2026-12-23 (#487) |` and that the last DEVLOG heading is Step 14.
18. README describes the redesign: met. I read the paragraphs: the gradient borders, the states named in words, the top-bar totals, the switch, `<n> archived` and the bundled typeface are all there.
