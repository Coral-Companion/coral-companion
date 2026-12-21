"""Unit tests for storage helpers: get_url_from_key().

Pure logic — no R2, no network. Covers average, edge, and error cases.
"""

import os

from app.persistence.storage import get_url_from_key


class TestGetUrlFromKey:
    """Produce public URL for object with given key using R2_PUBLIC_BASE_URL."""

    def test_average_case_plain_key(self, monkeypatch):
        """Normal key -> base URL + key."""
        monkeypatch.setenv("R2_PUBLIC_BASE_URL", "https://media.coralcompanion.earth")
        url = get_url_from_key("sites/some-site/Acropora/original/abc123")
        assert (
            url
            == "https://media.coralcompanion.earth/sites/some-site/Acropora/original/abc123"
        )

    def test_edge_key_with_spaces_is_encoded(self, monkeypatch):
        """Edge: key with spaces -> percent-encoded."""
        monkeypatch.setenv("R2_PUBLIC_BASE_URL", "https://media.coralcompanion.earth")
        url = get_url_from_key("sites/Isla Larga/coral/original/img.jpg")
        assert " " not in url
        assert "%20" in url
        assert url.startswith("https://media.coralcompanion.earth/")

    def test_edge_key_with_special_chars(self, monkeypatch):
        """Edge: key with special characters -> encoded but slashes preserved."""
        monkeypatch.setenv("R2_PUBLIC_BASE_URL", "https://media.coralcompanion.earth")
        url = get_url_from_key("sites/site-1/Acropora/original/abc_def.jpg")
        assert (
            url
            == "https://media.coralcompanion.earth/sites/site-1/Acropora/original/abc_def.jpg"
        )

    def test_edge_empty_key(self, monkeypatch):
        """Edge: empty key -> base URL with trailing slash."""
        monkeypatch.setenv("R2_PUBLIC_BASE_URL", "https://media.coralcompanion.earth")
        url = get_url_from_key("")
        assert url == "https://media.coralcompanion.earth/"

    def test_env_missing_uses_default(self):
        """Edge: R2_PUBLIC_BASE_URL unset -> default 'https://media.coralcompanion.earth'."""
        os.environ.pop("R2_PUBLIC_BASE_URL", None)
        url = get_url_from_key("some/key.jpg")
        assert url.startswith("https://media.coralcompanion.earth/")
