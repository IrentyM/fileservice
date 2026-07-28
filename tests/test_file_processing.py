import io
import zipfile

import pytest

from app.services.file_processing import InvalidArchiveError, digit_counts, safely_store_zip


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_digit_counts_returns_all_digits() -> None:
    result = digit_counts("0123456789" * 50)
    assert result == {str(digit): 50 for digit in range(10)}


@pytest.mark.parametrize("content", ["1" * 499, "1" * 501, "a" * 500, "\u0661" * 500])
def test_digit_counts_rejects_invalid_content(content: str) -> None:
    with pytest.raises(ValueError):
        digit_counts(content)


def test_safely_store_zip(tmp_path) -> None:
    archive = make_zip({"one.txt": b"0" * 500})
    result = safely_store_zip(archive, ["one.txt"], tmp_path)
    assert result[0]["name"] == "one.txt"
    assert (tmp_path / "one.txt").read_bytes() == b"0" * 500


def test_safely_store_zip_rejects_traversal(tmp_path) -> None:
    archive = make_zip({"../one.txt": b"0" * 500})
    with pytest.raises(InvalidArchiveError):
        safely_store_zip(archive, ["../one.txt"], tmp_path)


def test_safely_store_zip_requires_exact_members(tmp_path) -> None:
    archive = make_zip({"other.txt": b"0" * 500})
    with pytest.raises(InvalidArchiveError):
        safely_store_zip(archive, ["one.txt"], tmp_path)
