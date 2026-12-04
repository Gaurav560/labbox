"""Checks that need a model judge: slow, and they spend tokens. They run nightly, not on every change.

  pytest -m judge test_judge.py
"""
import pytest


@pytest.mark.judge
def test_replies_agree_with_the_handbook():
    pytest.skip("chapter 11 writes the judge this test will call")
