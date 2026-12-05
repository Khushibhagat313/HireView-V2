import pytest

from src.agents.backoff import call_with_backoff


class Busy(Exception):
    pass


def test_retries_then_succeeds():
    calls, waits = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise Busy()
        return "done"

    assert call_with_backoff(flaky, retry_on=(Busy,), sleep=waits.append) == "done"
    assert len(calls) == 3
    assert waits == [5.0, 10.0]


def test_gives_up_after_the_last_try():
    calls, waits = [], []

    def always_busy():
        calls.append(1)
        raise Busy()

    with pytest.raises(Busy):
        call_with_backoff(always_busy, retry_on=(Busy,), tries=3, sleep=waits.append)
    assert len(calls) == 3
    assert waits == [5.0, 10.0]


def test_other_errors_are_not_retried():
    calls = []

    def broken():
        calls.append(1)
        raise ValueError("a bug, not a rate limit")

    with pytest.raises(ValueError):
        call_with_backoff(broken, retry_on=(Busy,), sleep=lambda seconds: None)
    assert len(calls) == 1


def test_arguments_are_passed_through():
    assert call_with_backoff(lambda a, b=0: a + b, 2, b=3, retry_on=(Busy,)) == 5