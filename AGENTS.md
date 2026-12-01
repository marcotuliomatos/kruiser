# AGENTS.md — Kruiser

## 1. Purpose and priorities

Kruiser selects a browser and profile for opening a URL. It supports saved defaults and automatic selection rules. It should start quickly, use few resources, behave predictably, and fit the desktop environment.

Development priorities, in order:

- Functional correctness and preservation of approved behavior.
- Fast startup, especially when opening a link requires no user interaction.
- Simple implementation and low maintenance cost.
- Idiomatic use of the frameworks adopted by the project.
- Visual consistency, natural animations, and attention to interface details.

Choose the smallest correct solution that meets the current need. Introduce complexity only when a concrete requirement justifies it.

## 2. Before changing code

- Inspect the current checkout, local instructions, documentation, `pyproject.toml`, `hatch_build.py`, and files relevant to the task. Earlier patches may describe a different revision.
- Check the Git working tree. Preserve the maintainer's existing changes and other contributors' work.
- Trace the feature through startup, state changes, the interface, persistence, and relevant side effects before editing it.
- Identify and fix the root cause of the problem.
- Look for existing components, functions, properties, and framework facilities that already solve the problem.
- Verify that the APIs you intend to use are available in the framework versions used by the project. Consult official documentation and, when necessary, upstream source.

The maintainer's latest explicit decision takes precedence over historical decisions. Respect previously rejected approaches. If current behavior differs from this document, investigate the discrepancy before treating it as a bug.

## 3. Change quality and scope

- Solve the problem directly within the existing architecture and conventions.
- Prefer native facilities, public APIs, and official framework components over workarounds, simulated behavior, or unnecessary custom implementations.
- Reuse the actual component when two views need the same appearance and behavior.
- Avoid duplicated logic, redundant state, unnecessary flags, arbitrary timers, artificial callback chains, and abstractions without a concrete benefit.
- Add dependencies or raise minimum versions only when there is a demonstrated need.
- Keep business logic and presentation in their respective layers.
- Preserve compatibility with saved preferences, rules, and other settings. If a format must change, handle compatibility or migration explicitly.
- Keep functional fixes separate from extensive formatting, cosmetic renaming, and unrelated refactoring.
- Remove code made obsolete by the change. Keep cleanup within the scope of the task.
- Use comments to explain the reasoning behind non-obvious decisions.

During review, look for errors introduced by the change, including outside the edited function. Check callers, affected dependencies, and edge cases.

## 4. Startup and performance

Keep automatic URL opening inexpensive. When a valid rule or preference resolves both browser and profile, skip resources used exclusively by the graphical chooser.

- Defer loading, constructing, or querying anything the current operation does not need.
- Check whether UI initialization, browser and profile discovery, settings reads, and other I/O are necessary on the fast path.
- Avoid duplicate work, artificial delays, redundant initialization, and unnecessary processing before launching the browser.
- Measure the need for caching, threading, or asynchronous work before introducing it.
- Preserve selection semantics, failure handling, and rule precedence when optimizing.
- Measure relevant changes before and after under comparable build conditions, using the same environment, URL, and settings where possible.

The maintainer recorded the following historical measurement for a URL that matched a direct-opening rule.

```sh
time kruiser https://pje.tjpi.jus.br/
```

The observed output was `0,10s user`, `0,01s system`, `97% cpu`, `0,116 total`. Use this as context only. Measure the current revision when investigating a regression and distinguish Kruiser's process time from the browser's startup time.

### Protected AltGr implementation

The maintainer considers the existing `AltGr` shortcut implementation sufficiently minimal. **Changing, refactoring, replacing, or extending it requires an explicit request from the maintainer.** This protection also applies during startup optimization, architectural cleanup, and unrelated bug fixes. Preserve its behavior and its interaction with automatic selection.

## 5. User interface

### General principles

- Use the official components and facilities of the project's UI framework.
- Keep icons, profile avatars, spacing, typography, and visual states consistent across screens.
- Use native layout mechanisms where available. Avoid arbitrary fixed sizes, fragile layout calculations, and artificial delays.
- Treat visibility and availability as separate properties. Hiding a control does not require disabling it.
- Preserve focus, keyboard navigation, and correct behavior throughout transitions.
- Write UI source strings in English and follow the project's localization conventions.
- Whenever you add an English UI message, **translate it yourself into every supported language in the same change**. Use your own multilingual knowledge. Online translation services are prohibited.
- Update the relevant catalogs and preserve context, plural forms, placeholders, and markup. Supply every translation for each new message and review any entries marked `fuzzy` before delivery.
- Runtime catalogs live in `po/`. Desktop and AppStream catalogs live in `local/po/`. Follow `local/README.md` for extraction and updates, then run `local/scripts/check-translations.sh` to validate the result.

### Browser and profile selection

Apply the following visibility rules to the two default-selection options.

| Chooser state | `Always open links…` | `Always use the … profile…` |
| --- | --- | --- |
| Browser selection, no browser selected | Hidden | Hidden |
| Browser selection, browser selected | Visible | Hidden |
| Profile selection, no profile selected | Visible | Hidden |
| Profile selection, profile selected | Visible | Visible |

**Both checkboxes must remain enabled (`enabled`) regardless of visibility.** Use the actual selection state. Focus, hover, and an assumed selection do not count.

Use the approved wording for the default-profile option, substituting the actual names:

`Always use the <profile> profile to open links with <browser>`

The maintainer rejected the wording `Make this profile the default…`.

### Animation and resizing

- Keep transitions between the browser and profile pages smooth and consistent with their starting and ending states.
- Animate title changes between `Choose a browser` and `Select a profile` from top to bottom.
- Resize in the intended direction throughout the transition. A growing window must not shrink first, and a shrinking window must not grow first.
- Avoid jumps, unnecessary intermediate button movement, oscillation, and conflicts between animations and layouts.
- Handle rapid or interrupted transitions without leaving the UI in an inconsistent state.
- Regaining focus must not replay the window's opening animation.
- Fix the underlying layout or state problem instead of masking it with extra animations or timers.

### Automatic selection rules

- Gray out the entire disabled rule, including its activation control, so its state is clear.
- Show each browser's icon in the browser combo box when creating or editing rules.
- In the profile combo box, reuse the circular initials avatar component from the profile chooser so the appearance is identical.
- Keep the approved order and meaning of the profile choices. Do not put `Browser default profile` first or introduce a new default option without a request.
- Keep the default browser, default profile, and rule-based associations distinct. Change precedence or matching behavior only when the task calls for it.
- Use wording that makes clear that rules associate addresses with browsers and profiles for automatic selection. The maintainer rejected `Link routing`. Discussing an alternative name does not approve it for use.

### About page

- Hide the entire header while About is open. Animate its collapse upward and restore it when leaving the page.
- Preserve the hamburger menu and the integrity of the surrounding layout. Hiding only the URL text or clearing the URL were rejected approaches.
- Opening About must be idempotent. Repeated activation while the page is open must not push more instances onto the stack.
- Losing and regaining focus while About is open must not replay its entrance animation.

## 6. Build, installation, and validation

Kruiser uses Hatchling as its PEP 517 build backend, configured in `pyproject.toml`, with a custom hook in `hatch_build.py`. Consult the current configuration and README for build commands, options, dependencies, and directories.

- When adding, moving, renaming, or removing files, check references in resources, UI components, build targets, and installation rules.
- Update the build configuration alongside code and resource changes when necessary.
- When a change can affect installation, build the package and test installation, preferably into an isolated staging directory.
- Verify that all paths declared in the packaging configuration exist. Missing installation files have caused regressions before.
- Obtain authorization before performing a privileged installation, changing system settings, or modifying real browser profiles for testing.

Run the existing tests and checks relevant to the task. If automated coverage or a graphical environment is unavailable, provide specific manual test steps and state what remains unverified.

### Regression scenarios

Select the scenarios affected by the change.

- Direct launch through a rule without showing the chooser. Check both a cached launch and a launch resolved after discovery. In the latter case, verify that the chooser never appears, even briefly.
- URLs without a matching rule, including behavior with saved defaults.
- Enabled and disabled rules, and missing or unavailable browsers and profiles.
- Preservation of the `AltGr` implementation and behavior.
- Browser and profile selection and deselection, including checkbox visibility and enabled state.
- Persistence of rules and preferences after restarting the application.
- Rule creation and editing, including browser icons and profile avatars.
- Transitions in both directions, including interrupted transitions.
- Repeatedly opening About, navigating back, and changing focus.
- Build, installation, and startup performance where relevant.

## 7. Patches and delivery

- When asked for a patch, produce a diff that applies to the specified reference revision. Include all required build and resource changes.
- When a checkout is available, inspect the final diff and run appropriate checks such as `git diff --check`. If the target base tree is available, verify the patch against it with `git apply --check`.
- Exclude generated files, build artifacts, personal settings, and unrelated changes from the patch.
- After validating a completed change, commit the task-related files locally. Leave pushes to the maintainer. Publish releases only when explicitly requested.
- Report incomplete work and missing files accurately.

In the handoff to the maintainer, cover the following:

1. The root cause or technical reason for the change.
2. What changed and why.
3. Which tests and checks actually ran and their results.
4. Validation limits, remaining risks, and relevant decisions made without explicit guidance.

Only claim builds, installations, executions, measurements, and visual checks that you actually performed. Identify any API or proposed solution that remains unverified.

## 8. Conventions and autonomy

Keep this file in English. Follow the repository's conventions for identifiers, comments, code documentation, and commit messages.

Make simple, local, reversible decisions needed to complete the task. Keep changes to established behavior within the requested scope. Justify changes to architecture, dependencies, configuration semantics, and other contracts explicitly.

This file records maintenance principles and approved behavior. Read the current implementation before acting. Historical context alone does not authorize work outside the task. When in doubt, preserve the existing behavior and explain the open question to the maintainer.
