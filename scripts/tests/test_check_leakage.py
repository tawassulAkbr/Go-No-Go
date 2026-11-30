import pytest

from scripts.check_leakage import read_reserved_ids


def test_reserved_ids_fail_closed_when_missing_empty_or_duplicated(tmp_path):
    path = tmp_path / "ids.txt"
    with pytest.raises(ValueError, match="missing"):
        read_reserved_ids(path)
    path.write_text("# waiting for team review\n")
    with pytest.raises(ValueError, match="no reviewed"):
        read_reserved_ids(path)
    path.write_text("idea-1\nidea-1\n")
    with pytest.raises(ValueError, match="unique"):
        read_reserved_ids(path)
    path.write_text("# selected\nidea-1\nidea-2\n")
    assert read_reserved_ids(path) == {"idea-1", "idea-2"}
