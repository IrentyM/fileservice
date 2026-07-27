import hashlib
import io
import os
import tempfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath


class InvalidArchiveError(ValueError):
    pass


def digit_counts(content: str) -> dict[str, int]:
    if len(content) != 500 or not content.isascii() or not content.isdigit():
        raise ValueError("File content must contain exactly 500 ASCII digits")
    counter = Counter(content)
    return {str(digit): counter[str(digit)] for digit in range(10)}


def safely_store_zip(
    archive: bytes, expected_names: list[str], storage: Path
) -> list[dict[str, object]]:
    storage.mkdir(parents=True, exist_ok=True)
    expected = set(expected_names)
    stored: list[dict[str, object]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            members = [member for member in bundle.infolist() if not member.is_dir()]
            actual = {member.filename for member in members}
            if actual != expected:
                raise InvalidArchiveError("ZIP contents do not match requested files")
            for member in members:
                path = PurePosixPath(member.filename)
                if path.is_absolute() or ".." in path.parts or len(path.parts) != 1:
                    raise InvalidArchiveError("Unsafe path in ZIP archive")
                data = bundle.read(member)
                text = data.decode("ascii")
                stats = digit_counts(text)
                target = storage / member.filename
                fd, temp_name = tempfile.mkstemp(prefix="download-", dir=storage)
                try:
                    with os.fdopen(fd, "wb") as temporary:
                        temporary.write(data)
                        temporary.flush()
                        os.fsync(temporary.fileno())
                    os.replace(temp_name, target)
                finally:
                    if os.path.exists(temp_name):
                        os.unlink(temp_name)
                stored.append(
                    {
                        "name": member.filename,
                        "storage_path": str(target),
                        "size": len(data),
                        "checksum_sha256": hashlib.sha256(data).hexdigest(),
                        "digit_statistics": stats,
                    }
                )
    except (zipfile.BadZipFile, UnicodeDecodeError) as exc:
        raise InvalidArchiveError("Invalid ZIP archive or file encoding") from exc
    return stored
