# BlooRAR engineering instructions

- Write application code in Blood. Use the official Blood skill for the pinned toolchain before changing Blood code or package grants. The bundled copy is in `.claude/skills/blood`.
- Preserve the `workspace.blood` compiler pin and the verified entries in `package.lock`. Use `blood --frozen check --offline` after fetching dependencies and `blood --frozen test --offline` for regression checks.
- Keep the archive engine free of filesystem and process capabilities. Use typed effects and linear ownership in services. Keep CLI and GUI behavior aligned through the service layer.
- Prefer first-party Blood libraries. Keep GUI rendering in `pkg/ui`. Restrict native bindings to OS integration. Application code must not use Rust, C++, Electron, Qt, Tauri, WebView, or external archive engines.
- Treat archive metadata and output paths as untrusted. Preserve bounded decoding and exclusive output publication. Report compatibility problems explicitly.
- Keep interface text available in EN-US and PT-BR. Write technical documentation in English. Preserve the crimson, graphite, and white identity and the Light, Dark, and Auto theme choices.
- Use small, high-value regression tests. Use external tools only for independent test and benchmark comparisons. Keep vendor executables out of project deliverables.
- Keep the project MIT-licensed. Preserve upstream notices for bundled Blood code. Integrate encryption only after an appropriate audited implementation is approved.
- Phase 00 is local. Obtain the owner's approval before starting Phase 01, publishing a release, or pushing to a remote.
