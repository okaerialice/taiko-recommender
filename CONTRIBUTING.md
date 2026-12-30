# Contributing

[中文](CONTRIBUTING.zh.md)

Thanks for wanting to improve this project. It is a small, personally maintained open-source project with a deliberately narrow scope — please read the notes below before submitting.

## What is welcome

- Errors in data or calculation rules (beatmap filtering, PP estimation, pass-rate smoothing, personal comfort point, etc.)
- Frontend UX / accessibility / Chinese–English copy issues
- Bugs in the portable build, the auto-rebuild workflow, or the server (`serve.py`)
- Places where docs and implementation disagree
- Small, clearly scoped feature ideas (open an issue to discuss first)

## Development and testing

Only Python 3.9+ standard library is required — **no `pip install` needed**:

```bash
python -m unittest discover -s tests          # full test suite
python serve.py --no-open                     # local preview (http://127.0.0.1:8000)
python scripts/build_dataset.py --help        # dataset build (needs osu! API credentials)
```

- Keep changes small and focused: one PR, one concern
- When changing `serve.py`, frontend logic or packaging, add or update tests under `tests/` and make sure they all pass
- When changing user-facing copy, update both languages (`README.md` / `README.zh.md`, and the dictionaries in `personal.js` / `app.js`)
- When the test count or pool statistics change, update the hard-coded numbers in the READMEs

## Never commit

- Real credentials of any kind: `config.json`, `data/secret.json`, `auth.json`, osu! OAuth client secrets, GitHub tokens
- Personal score databases or any non-public player data
- Runtime artifacts outside `serve.py`'s static whitelist (logs, build directories, etc.)

Please do not open a public issue for security problems — report them privately as described in [SECURITY.md](SECURITY.md).

## Pull requests

1. Fork the repo and branch off `main`
2. Fill in the checklist in the PR template
3. Describe what changed, why, and how you verified it
4. The maintainer may ask to split or narrow the change; keep your branch around until it is merged

## License

By contributing, you agree that your changes are released under the [MIT License](LICENSE).
