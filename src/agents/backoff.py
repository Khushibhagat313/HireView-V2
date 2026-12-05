import time


def call_with_backoff(fn, *args, retry_on, tries=6, wait=5.0, sleep=time.sleep, **kwargs):
    """Call fn(*args, **kwargs). If it raises one of retry_on, wait and try again.

    The waits are 5s, 10s, 20s, ... After `tries` attempts the last error is raised.
    Any other error is raised at once. Used by the scripts, which call the LLM many times.
    """
    for attempt in range(tries):
        try:
            return fn(*args, **kwargs)
        except retry_on:
            if attempt == tries - 1:
                raise
            sleep(wait * 2**attempt)