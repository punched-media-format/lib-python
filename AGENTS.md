# Working on this library

For people and AI agents changing the code. To use the library, see [llms.txt](llms.txt)
or [README.md](README.md).

## Commands

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/mypy
```

Both checks must pass before a change is finished.

## Layout

| Path | Holds |
|---|---|
| `src/punched_media_format/__init__.py` | The public names |
| `_media.py` | `PunchedMedia`, `read`, `validate`, and everything to do with files and warnings |
| `_format.py` | The binary layout. `decode` alone decides whether a file is valid |
| `_metadata.py` | `Metadata`, and the encoding and types of entries |
| `_frames.py` | Conversion between integers and positions |
| `_issues.py` | `Issue`, `Report`, `InvalidFileError`, `PMFWarning` |
| `tests/examples/` | Files from the specification. Do not change them |
| `tests/test_docs.py` | Runs the Python examples in the documentation |

## Rules

- The [specification](https://github.com/punched-media-format/specification) is the
  authority. If the code disagrees with it, the code is wrong. If the specification is
  unclear, ask rather than guess.
- `read` and `validate` must never disagree, so all checks on a file belong in
  `_format.decode` or `_metadata.decode`.
- Section 8.1 of the specification lists everything that makes a file invalid. Anything
  else is a warning at most.
- Anything that can be built can be written. Check values when objects are built, not
  when they are written.
- Never loop or allocate by a size from the header before checking it against the size
  of the file.
- Never put a frame's value in a message or `repr`. Python cannot convert very wide
  integers to decimal, and `str(frame)` raises. This also affects pytest, so give
  explicit `ids` to tests with wide frames as parameters.
- Do not decode characters, recover invalid data or add a runtime dependency.
- Error and warning codes are public. If you add one, add it to `API.md`.

## Following a new draft of the specification

1. Compare it with the revision named in `README.md` and `__init__.py`.
2. Copy its example files to `tests/examples/`, and write tests for each change.
3. Update the code, the documentation, and the revision wherever it is named
   (`git grep <old revision>`).

## Releasing

`.github/workflows/ci.yml` tests every push to a branch. When a version tag is pushed,
`release.yml` runs the same tests, then publishes to PyPI and creates a GitHub release. It
refuses a tag that is not on `main` or does not match the version. Only release when a
maintainer asks: a version number can never be reused on PyPI.

1. Set `version` in `pyproject.toml`, and get that commit onto `main`.
2. Tag that commit with the same version and push the tag:
   `git tag -a v0.2.0 -m "Version 0.2.0"`, then `git push origin v0.2.0`.
