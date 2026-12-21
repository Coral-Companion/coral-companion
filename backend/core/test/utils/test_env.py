import pytest

from app.utils.env import env_bool


@pytest.mark.parametrize("raw", ["1", "true", "True", "YES", " on "])
def test_env_bool_true(monkeypatch, raw):
    monkeypatch.setenv("COCO_TEST_FLAG", raw)
    assert env_bool("COCO_TEST_FLAG") is True


@pytest.mark.parametrize("raw", ["0", "false", "False", "no", "off", ""])
def test_env_bool_false(monkeypatch, raw):
    monkeypatch.setenv("COCO_TEST_FLAG", raw)
    assert env_bool("COCO_TEST_FLAG", default=True) is False


def test_env_bool_unset_returns_default(monkeypatch):
    monkeypatch.delenv("COCO_TEST_FLAG", raising=False)
    assert env_bool("COCO_TEST_FLAG") is False
    assert env_bool("COCO_TEST_FLAG", default=True) is True


def test_env_bool_rejects_garbage(monkeypatch):
    monkeypatch.setenv("COCO_TEST_FLAG", "maybe")
    with pytest.raises(ValueError, match="COCO_TEST_FLAG"):
        env_bool("COCO_TEST_FLAG")
