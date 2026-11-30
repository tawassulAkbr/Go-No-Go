import hashlib

import pytest

from jobs.finetune.export_gguf import release_checksum


def test_checksum_covers_entire_quantized_file(tmp_path):
    path = tmp_path / "model.gguf"
    data = b"GGUF" + bytes(range(256)) * 1024
    path.write_bytes(data)
    assert release_checksum(path) == hashlib.sha256(data).hexdigest()


def test_checksum_rejects_incorrect_format(tmp_path):
    path = tmp_path / "model.gguf"
    path.write_bytes(b"some other file")
    with pytest.raises(ValueError, match="GGUF header"):
        release_checksum(path)
