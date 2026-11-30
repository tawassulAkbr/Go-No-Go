from pathlib import Path

import pytest

from scripts.phase12_labels import read_reserved_ids


def test_reserved_ids_require_at_least_thirty_unique_ideas(tmp_path: Path):
    path = tmp_path / "ids.txt"
    path.write_text("# P12 ideas\n" + "\n".join(f"idea-{n}" for n in range(30)))
    assert len(read_reserved_ids(path)) == 30
    with pytest.raises(ValueError, match="at least 31"):
        read_reserved_ids(path, minimum=31)
    path.write_text("idea-1\nidea-1\n")
    with pytest.raises(ValueError, match="unique"):
        read_reserved_ids(path)
