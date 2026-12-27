"""Tests de l'extraction sélective des archives SISE-Eaux."""

import io
import zipfile
from pathlib import Path

import pytest

from pesticides_eau.pipeline.download import download_period


def _archive() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("CAP_PLV_2022.txt", "prélèvements")
        archive.writestr("CAP_RES_2022.txt", "résultats")
        archive.writestr("UDI_PLV_2022.txt", "autre réseau")
        archive.writestr("DIS_RES_2022.txt", "autre résultat")
    return buffer.getvalue()


def test_download_period_extracts_only_matching_members(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pesticides_eau.pipeline.download.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(_archive()),
    )

    extract_dir = download_period(
        "2022",
        tmp_path,
        resources={"2022": "https://example.test/eaurob-2022.zip"},
        patterns=(r"CAP_PLV_2022\.txt", r"CAP_RES_2022\.txt"),
    )

    assert sorted(path.name for path in extract_dir.iterdir()) == [
        "CAP_PLV_2022.txt",
        "CAP_RES_2022.txt",
    ]
    assert not (tmp_path / "eaurob-2022.zip").exists()


def test_download_period_rejects_patterns_without_members(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pesticides_eau.pipeline.download.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(_archive()),
    )

    with pytest.raises(ValueError, match="Aucun fichier"):
        download_period(
            "2022",
            tmp_path,
            resources={"2022": "https://example.test/eaurob-2022.zip"},
            patterns=(r"CAP_PLV_1999\.txt",),
        )
