"""Shared test setup: Toast's dollar rate stays fixed at $1.35 so tests never
reach the network and always repeat. Tests of the daily rate switch it back."""
import pytest


@pytest.fixture(autouse=True)
def _toast_fixed_dollars(monkeypatch):
    from engine import toast
    monkeypatch.setattr(toast, "FX_MODE", "fixed")
