# One-Off & Throwaway Scripts (`tools/one_off/`)

Dedicated local folder for single-use scripts:
- Batch code/XML/locale migrations and one-time patches
- Ad-hoc diagnostics, temporary UI/log probes, and quick data checks
- Prototype generators or scrapers that are not reusable CLI tools

## Rules
1. **Git-ignored by design:** All files in `tools/one_off/` (except this `README.md`) are ignored via `.gitignore` so throwaway scripts never bloat commits, diffs, or Git history.
2. **Keep `tools/` clean:** Only reusable, maintained tools belong directly in `tools/`.
3. **Clean up after completion:** Once a migration or check is verified and committed, delete obsolete scripts from `tools/one_off/` to avoid local clutter.
