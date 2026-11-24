"""Shared fixtures for the reading checks. They read your deliverables and run the material."""

from __future__ import annotations

import pytest

from harness.repo import REPO, variant_of


@pytest.fixture
def repo():
    return REPO


def _variant(ex: str) -> str:
    try:
        return variant_of(ex)
    except LookupError as e:
        message = str(e)
    pytest.fail(message, pytrace=False)


@pytest.fixture
def rdg01_variant():
    return _variant("RDG-01")


@pytest.fixture
def rdg02_variant():
    return _variant("RDG-02")


@pytest.fixture
def rdg03_variant():
    return _variant("RDG-03")


@pytest.fixture
def rdg04_variant():
    return _variant("RDG-04")


@pytest.fixture
def rdg05_variant():
    return _variant("RDG-05")


@pytest.fixture
def rdg06_variant():
    return _variant("RDG-06")


@pytest.fixture
def rdg07_variant():
    return _variant("RDG-07")


@pytest.fixture
def rdg08_variant():
    return _variant("RDG-08")


@pytest.fixture
def rdg09_variant():
    return _variant("RDG-09")


@pytest.fixture
def rdg10_variant():
    return _variant("RDG-10")


@pytest.fixture
def rdg11_variant():
    return _variant("RDG-11")


@pytest.fixture
def rdg12_variant():
    return _variant("RDG-12")
