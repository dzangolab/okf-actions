# okf-actions

GitHub Actions for OKF documents, one composite action per folder: `approve/` marks `draft` documents `stable` when their pull request is merged, `status/` changes a document's status or records a verification from a manually run workflow, `validate/` validates them against OKF or AI-XF. Each folder's `README.md` says what its action does and how it's configured. `validate/` also runs as a pre-commit hook, `okf-validate`, declared in `.pre-commit-hooks.yaml`.

## Conventions

- `approve/okf_approve.py` and `status/okf_status.py` use the Python standard library only: no dependencies to install on the runner. `okf_status.py` imports its frontmatter and log helpers from `okf_approve.py`.
- `okf_approve.py` only ever handles `draft` pages, never blocks a merge, and never makes a page `stable` without recording somebody in `verified`. Its README states these, and they must stay true.
- `validate/okf_validate.py` needs PyYAML, pinned by hash in `validate/requirements.txt`, which the action installs in a virtual environment.
- `pyproject.toml` exists for the hook, because pre-commit runs `pip install .`. It installs `validate/` as the package `okf_actions_validate`, with `vendor/`, and nothing else: anything else the validator reads at run time must be added to its package data. PyYAML is pinned there too, to the same exact version: when `validate/requirements.txt` changes, change it there as well (`tests/test_package.py` fails otherwise). Dependabot only watches `validate/`.
- `okf_validate.py` must keep working both ways: as the action runs it, `python -I` with no arguments and `CONFIG`, and as the hook runs it, with `--config` and file arguments. With no file arguments it validates the whole working tree, and output inside GitHub Actions (`GITHUB_ACTIONS=true`) stays workflow commands.
- `validate/` supports OKF 0.2 and 0.3, with one checker module per version (`okf_0_2.py`, `okf_0_3.py`), and AI-XF 0.5 and 0.6.2. Keep every supported version working: a new version is added beside the others. There is no default version: a rule without `version` takes the version its bundle declares (`okf_version` in the bundle-root `index.md`, `ai-xf` in the manifest), and fails if the bundle declares none. A minor version, such as `"0.6"`, means its newest supported patch release.
- `validate/vendor/` holds the AI-XF reference validators, copied unchanged with their licence, one folder per version. Never edit them. From 0.6, they skip symbolic links that lead out of the bundle, so `okf_validate.py` hands them a copy of the bundle.
- The OKF specification lives at https://github.com/open-knowledge-format/open-knowledge-format. Link a specific version's sections through a commit permalink, since `main` moves on.
- Write documentation (`README.md` files, `AGENTS.md`, `action.yml` descriptions) and user-facing messages (validator, approve and status output) in Simplified Technical English, as ASD-STE100 defines it: https://www.asd-ste100.org/. Use its approved words in their approved meanings, short sentences, one instruction per sentence, and the active voice. Technical names, such as OKF field names, are allowed.
- Every behaviour is covered by an end-to-end test in `tests/`, which builds a git repository, runs the script, and checks the result. `test_approve.py` also builds a pull_request event and API fixtures (`OKF_APPROVE_FIXTURES`). `test_status.py` runs `okf_status.py` with the action's inputs as environment variables. `test_package.py` installs the repository with `pip install .`, as pre-commit does, and needs the network.
- Pin actions, and the hook's `rev`, to full commit SHAs, with the version in a comment.
- Releases are tagged `vX.Y.Z`, with a moving `vX` tag, and cover all the actions and the hook; callers are told to pin the commit SHA. Run `just release`: it sets `version` in `pyproject.toml`, commits that directly to `main`, tags the commit, and pushes all of it. `tests/test_release.py` needs `just`, and is skipped without it.

## Checks

```
just test
```
