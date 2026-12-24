VERDICT: PASS

## Summary
- I ran the fixture board from the `factory/project.md` recipe, with the template's rate, on port 6782 and opened it in `agent-browser` at 1440px and 390px, in dark and light themes, in euro and dollars, with the drawer open.
- The `€`/`$` toggle reuses `.icon-btn`. It matches the theme toggle in size, border and radius, sits just before it, and grows to 44px on a phone like the other icon buttons.
- The link row reads `Issue #`, `PR #`, `PR Tour` on cards and in the drawer. `PR Tour` uses the existing `.links a` colour, and the muted Done colour on the Done card.
- The new CSS stays within the existing system: `.links` gets `flex-wrap`, plus `.icon-btn[hidden]` and a mono font on the toggle. It adds no hard-coded colours. The working chip reuses `.chip.stage-run`.
- At 390px nothing scrolls sideways: page, header and every `.links` row fit (`scrollWidth <= clientWidth`).

## Findings
None.

## Notes
- The fixture board has no gate or reviewer chip that is pending while its stage runs, so I saw the working-chip pulse only on the builder and prose badges. A gate or reviewer chip gets the same `.chip.stage-run` class, so it looks the same, and the browser test checks the class and the reduced-motion `animation: none`.
- The header total is longer now that it ends in `tokens`. It still fits on one line at 390px.
