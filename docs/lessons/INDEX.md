# Lessons

Bugs the user reported and corrections of how Claude worked. Don't repeat them. Format and rules: `docs/records.md`.

- [A session shown as busy may have finished](2026-11-05-busy-does-not-mean-working.md): when following a background agent's progress, or deciding that it has finished
- [Check agent protocols for mutual waiting, in every start order](2026-11-05-check-protocols-for-mutual-waiting.md): when writing or changing a protocol where several agents wait on each other
- [Ship an example with each configuration file the user fills in](2026-11-07-ship-an-example-with-each-config-file.md): when adding a configuration file or setting the user has to fill in, such as a key file
- [Say why an external call failed, not only that it did](2026-11-10-say-why-a-model-call-failed.md): when handling a failed call to an external API, or writing the message a user sees when one fails
- [Ruled text stays on its rules, whatever its size](2026-11-10-ruled-text-stays-on-its-rules.md): when styling a ruled field (the `ruled` utility, `RuledArea`), or setting a text size or line height on one
- [An offer can name several cities: keep them all](2026-11-10-an-offer-can-name-several-cities.md): when extracting, storing, merging or filtering an offer's place, or adding a field that an offer can state more than once
- [Give an eval case to every way a loop can start](2026-11-12-eval-every-direction-of-a-loop.md): when writing or changing a feedback loop around a model, or the eval cases that measure it
- [The CV page has two areas: fit each with its own content](2026-11-12-the-page-has-two-areas.md): when measuring, fitting or filling the CV page, or reading page counts or missing items
- [A new rule on what goes on the page retires the caps that contradict it](2026-11-12-a-new-rule-retires-old-caps.md): when changing how much of the CV goes on the page, or settling a rule about what a CV must show, while older limits still apply
- [CI runs every server the tests reach, and a red CI is fixed](2026-11-13-ci-runs-what-the-tests-reach.md): when adding a server the tests reach or a CI check, or before reporting work as done while CI is red
- [A form keeps its unsaved input through `Unsaved`](2026-12-03-changing-screens-lost-unsaved-input.md): when adding or changing a form in the client, or a component that holds input the user has not saved
- [Long texts wrap inside their card, at every width](2026-12-03-long-texts-overflowed-the-cv-form.md): when styling a form field, a list of bubbles or a card that holds typed text, or checking a screen's layout
- [Place an element after text by the text's real width, not a fixed step](2026-12-03-tabs-placed-by-a-fixed-step-overlapped.md): when laying out staggered tabs or anything placed after text whose width depends on the font, or choosing the interface's font
- [A field in a column takes the column's width](2026-12-03-criteria-fields-overlapped.md): when putting inputs, sliders or buttons in grid or flex columns, on any screen
- [Start new work from the release branch in progress, not from `main`](2026-12-09-base-work-on-the-release-branch.md): when creating a branch or worktree for new work while a `release/**` branch holds work not yet merged into `main`
- [One rule says what a keyword is, and nothing typed is dropped](2026-12-23-keywords-lost-or-left-in-the-dates.md): when reading or writing CV keywords, or adding a rule on what a typed value may hold
- [A larger text in a field needs a line height that follows](2026-12-23-large-text-in-a-field-needs-its-line-height.md): when setting a text size on an input or a textarea, or changing the interface's font
- [A number field accepts what offers really state](2026-12-23-amounts-refused-by-a-field-step.md): when adding a number field, or storing, filtering or showing an amount that offers state in several ways
- [A place filter works on distance, not on the city's name](2026-12-23-a-place-filter-knows-the-suburbs.md): when filtering or comparing places, or writing a hard filter that eliminates on a text comparison
- [A setting refused at startup says which line to change](2026-12-23-a-refused-setting-names-its-fix.md): when changing a default model or setting, refusing a configuration at startup, or writing « Upgrading » in the changelog
