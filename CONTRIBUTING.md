# Contributing to EarPatch

EarPatch should remain useful without requiring a visual interface, cloud
service, or language model.

## Before opening a change

1. Describe the barrier or patch shape that the change addresses.
2. Add a small, synthetic patch fixture. Do not submit private source code.
3. Add or update a test before changing behavior.
4. Run `python -m pytest` and `python -m compileall -q src`.
5. Explain any change to spoken wording or reading order.

## Design rules

- Do not use color, punctuation, position, or audio as the only status cue.
- Keep text output useful without ANSI support.
- Prefer native HTML elements over custom ARIA roles.
- Escape all content copied from a patch into HTML.
- Pass all human-facing patch text through the visible-control sanitizer.
- Keep network access and model calls out of the core package.
- Keep the JSON schema backward-compatible within a major schema version.
- Do not infer the author's intent from a textual diff.

## Accessibility reports

Useful reports include:

- Screen reader and version.
- Terminal, browser, or editor and version.
- EarPatch command and output format.
- A minimal synthetic patch that reproduces the problem.
- The expected announcement or navigation behavior.

Never include credentials, proprietary code, or personal data in a public
report.
