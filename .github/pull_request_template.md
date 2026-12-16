<!-- Title as a Conventional Commit, such as: feat(word-count): count characters too -->

## What changes

<!-- One or two lines: the package and what it does differently. -->

## Checklist

- [ ] Only one package's folder changes, named as its `id`
- [ ] Its `version` is raised (if it was already here)
- [ ] `LICENSE` is in the folder, and `main.wasm` is built from `main.rs` with the command at its top
- [ ] Names and descriptions in English and Spanish
- [ ] `python3 .github/scripts/packages.py check --base origin/main` passes
- [ ] Commits follow Conventional Commits
