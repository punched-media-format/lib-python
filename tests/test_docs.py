"""Run the Python examples in the documentation, and check that it is complete."""

import re
import shutil
from pathlib import Path

import pytest

import punched_media_format as pmf

ROOT = Path(__file__).parent.parent
FILES = ["README.md", "API.md", "WRITING-FILES.md", "llms.txt"]


@pytest.mark.parametrize("name", FILES)
def test_examples_run(name, examples, tmp_path, monkeypatch):
    for example in examples.glob("*.pmf"):
        shutil.copy(example, tmp_path)
    monkeypatch.chdir(tmp_path)
    text = (ROOT / name).read_text(encoding="utf-8")
    blocks = re.findall(r"^```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL)
    assert blocks
    namespace = {}
    for block in blocks:
        exec(compile(block, name, "exec"), namespace)


def test_reference_covers_every_public_name_and_code():
    reference = (ROOT / "API.md").read_text(encoding="utf-8")
    source = "".join(path.read_text(encoding="utf-8")
                     for path in Path(pmf.__file__).parent.glob("*.py"))
    codes = set(re.findall(r'(?:error|Issue)\(\s*"([a-z0-9-]+)"', source))
    assert len(codes) == 12
    for name in [*pmf.__all__, *codes]:
        assert f"`{name}" in reference, name


@pytest.mark.parametrize("name", pmf.__all__)
def test_every_public_name_has_a_docstring(name):
    assert getattr(pmf, name).__doc__
