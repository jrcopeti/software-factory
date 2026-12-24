STATUS: READY

# Prose: DSB-14 The redesign

## Summary
- Reworded the dashboard paragraphs in README.md (card states, top-bar totals, archive switch) and added one short paragraph on the typeface, trays and drawer.
- Round 2: fixed the version position, tone shapes, phone wrap, licence and pill wording from the brief.
- Left the theme paragraph and the `name` config row as they were.

## Changes
- README.md: card colour sentence replaced with gradient borders plus word-named states; totals moved from footer to top bar (footer keeps the three `/factory` commands); `Archive (<n>)` link replaced by the Board / Archive switch with `<n> archived` totals; new paragraph on DM Sans, trays and drawer. Stale "footer" mentions in the token and archive sentences now say the top bar.

- Round 2, README.md: `under the logo` is now `beside the logo`; the drawer's coloured dot is now a tone marker with its four shapes; added the phone wrap of the top-bar totals; named the font licence file; `highlighted` is now `drawn as the filled pill`.

## Acceptance criteria
18. [x] [prose] README.md describes the redesign: all points are in README.md lines 42 to 51; `grep -n 'Archive (<n>)\|turn green\|footer shows how many' README.md` prints nothing.

## Validation
- grep from criterion 18: no output, passed.
- Pre-commit hook (gitleaks) passed.

## Log
### Round 1
Brief mode. Edited README.md, committed and pushed.

### Round 2
Brief mode. Applied the round 2 and round 1 brief-add facts to README.md, re-checked criterion 18 (grep prints nothing), committed and pushed.
