# Research note: why EarPatch

Research date: 2026-08-24

## The observed gap

AI developer tools increasingly use chat panels, terminals, streaming status,
and generated diffs. A recent empirical study found recurring screen-reader,
contrast, readability, and navigation barriers across five AI developer-tool
ecosystems. The study treats diff and agent surfaces as part of the problem,
not only the code editor.

Blind developers can use Git from a terminal, but the current GitHub guidance
still describes a unified diff as lines prefixed by `+` and `-`, or suggests
redirecting it to an editor. GitHub's web guidance asks screen-reader users to
navigate diff tables cell by cell. VS Code has an Accessible Diff Viewer, but
that solution is editor-specific.

The scoped landscape search also found visual diff viewers, semantic diff
engines, and AI-based summarizers. It did not find a small, standalone,
deterministic tool whose primary output is a screen-reader narrative and whose
same parsed model can be consumed as accessible HTML or JSON.

This is not proof that no similar project exists. It is enough evidence to
justify a distinct MVP while avoiding a claim of absolute novelty.

## Product hypothesis

A useful accessibility layer can sit between `git diff` and any screen reader:

1. Parse the patch locally and deterministically.
2. Replace color and punctuation-only cues with explicit words such as
   "added", "removed", and "changed from ... to ...".
3. Give every file and change block a stable, navigable position.
4. Offer plain text, semantic HTML, and JSON from the same source model.
5. Require no model, API key, network access, or upload of source code.

## Sources

- Haque and Csallner, *Characterizing Visual Accessibility Issues in AI
  Developer Tools: An Empirical Study* (2026):
  https://arxiv.org/abs/2608.05116
- GitHub Accessibility, *Using Git, GitHub CLI, and Copilot CLI with a Screen
  Reader*:
  https://accessibility.github.com/documentation/guide/cli/
- GitHub Accessibility, *Using GitHub Pull Requests with a Screen Reader*:
  https://accessibility.github.com/documentation/guide/pull-requests/
- Visual Studio Code documentation, *Accessibility — Diff editor
  accessibility*:
  https://code.visualstudio.com/docs/configure/accessibility/accessibility
- Seo and Rogge, *Coding Non-Visually in Visual Studio Code* (ASSETS 2023):
  https://doi.org/10.1145/3597638.3614550

## Deliberate boundaries

- EarPatch does not claim that a change is correct or safe.
- It does not generate a natural-language summary with an LLM.
- It does not replace a screen reader or an editor.
- The MVP narrates textual unified diffs. It identifies binary changes but
  does not interpret binary content.
