# Changes

## 0.2.0

- Added optional, pinned official Python MCP SDK interoperability checks across legacy v1 and modern/legacy v2 stdio discovery profiles.
- Corrected a legacy server identity false rejection found in the real SDK smoke: empty string implementation versions are allowed; absent or non-string versions remain rejected.
- Added regression controls, actual reproducible JSON examples, and a dedicated SDK CI workflow.
- Kept the normal CLI dependency-free and report v1 unchanged; no tool calls added.

## 0.1.0

- Initial bounded local stdio compatibility probe, synthetic control suite, privacy-conscious report, and contributor guide.
