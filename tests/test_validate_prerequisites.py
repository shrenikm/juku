import pytest

from juku.cli import _validate_prerequisites
from juku.exceptions import ManifestError
from juku.models import Concept


def _concepts(*keys):
    return [
        Concept(course_slug="x", key=k, title=k, order_index=i + 1)
        for i, k in enumerate(keys)
    ]


def test_unknown_source_key_rejected():
    with pytest.raises(ManifestError):
        _validate_prerequisites(_concepts("a"), {"ghost": ["a"]})


def test_unknown_target_key_rejected():
    with pytest.raises(ManifestError):
        _validate_prerequisites(_concepts("a"), {"a": ["zzz"]})


def test_self_loop_rejected():
    with pytest.raises(ManifestError):
        _validate_prerequisites(_concepts("a"), {"a": ["a"]})


def test_cycle_rejected():
    with pytest.raises(ManifestError):
        _validate_prerequisites(_concepts("a", "b"), {"a": ["b"], "b": ["a"]})


def test_diamond_dag_accepted():
    _validate_prerequisites(
        _concepts("a", "b", "c", "d"),
        {"b": ["a"], "c": ["a"], "d": ["b", "c"]},
    )
