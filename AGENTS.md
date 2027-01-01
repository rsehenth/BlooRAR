# BlooRAR engineering instructions

- Blood is the main language of BlooRAR. Components in other languages may be used when they bring compatibility, security or another justified technical benefit. Use the official Blood skill for the pinned toolchain before changing Blood code or package grants. The bundled copy is in `.claude/skills/blood`.
- Preserve the `workspace.blood` compiler pin and the verified entries in `package.lock`. Use `blood --frozen check --offline` after fetching dependencies and `blood --frozen test --offline` for regression checks.
- Keep the archive engine free of filesystem and process capabilities. Use typed effects and linear ownership in services. Keep CLI and GUI behavior aligned through the service layer.
- Prefer first-party Blood libraries. Keep GUI rendering in `pkg/ui`. Restrict native bindings to OS integration and to external components documented as below. Do not use Electron, Qt, Tauri or WebView.
- Before adding an external component, evaluate and document its origin, license, maintenance, security, platforms and effect on the build. Do not add a dependency with significant distribution restrictions without first presenting the impact to the owner.
- Treat archive metadata and output paths as untrusted. Preserve bounded decoding and exclusive output publication. Report compatibility problems explicitly.
- Keep interface text available in EN-US and PT-BR. Write technical documentation in English. Preserve the crimson, graphite, and white identity and the Light, Dark, and Auto theme choices.
- Use small, high-value regression tests. Use external tools only for independent test and benchmark comparisons. Keep vendor executables out of project deliverables.
- Keep the project MIT-licensed. Preserve upstream notices for bundled Blood code. Integrate encryption only after an appropriate audited implementation is approved.
- Do not start a new development phase without the owner's approval. On completing each phase, present the results, limitations, and a recommendation for the next one.
- Obtain the owner's approval before publishing a release or pushing to a remote.

## Documentation language

All repository documentation must be written in English, including README files, technical reports, roadmaps, architecture notes, build instructions and developer-facing comments or documentation added to the repository.

The application's user interface must continue to support both EN-US and PT-BR. Translation strings and content specifically intended for Portuguese-speaking users may be in PT-BR.

When translating existing text, preserve technical accuracy, measurements, limitations and historical meaning. Do not translate or alter quoted output, paths, commands, proper names or language examples when their original form matters.

## Testing policy

Prioritize test quality and meaningful risk coverage over test count. Add or update tests when they verify important behavior, security boundaries, interoperability or a realistic regression.

Avoid duplicate, trivial or implementation-mirroring tests. Reuse existing coverage where appropriate. Run the checks relevant to each change, and repeat or broaden testing when new changes, failures or unresolved risks justify it.

Do not remove valuable existing tests simply to reduce their number.

## Accessibility testing

Do not run Narrator tests, in any phase: do not start Narrator, send its shortcuts, or capture announced text or clipboard contents.

Test accessibility by inspecting the UI Automation tree, keyboard behavior and focus. Act only on BlooRAR's own window, without controlling other windows or interrupting the owner's use of the computer.

Do not claim screen reader validation.
