"""The display result cache (docs/ANALYTICS_MODULE.md AN-EXEC-02, AN-Q-11): reuse for the policy's time, per user, bounded, dropped on a refresh."""
from pgadmin.cdeadmin.bi_jobs.result_cache import MAX_TTL, ResultCache, make_key


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_a_result_is_reused_until_its_time_is_up_and_then_computed_again():
    clock, cache, calls = Clock(), None, []
    cache = ResultCache(clock=clock)
    key = make_key('j', 1, {'name': 'D'}, {}, 1)

    def compute():
        calls.append(1)
        return {'n': len(calls)}
    assert cache.run(key, 60, compute) == ({'n': 1}, False)
    clock.now = 59
    assert cache.run(key, 60, compute) == ({'n': 1}, True) and len(calls) == 1
    clock.now = 60
    assert cache.run(key, 60, compute) == ({'n': 2}, False)


def test_a_time_of_zero_never_reuses_and_bypass_replaces_the_entry():
    cache, calls = ResultCache(clock=Clock()), []
    key = make_key('j', 1, {}, {})
    compute = lambda: calls.append(1) or len(calls)                    # noqa: E731
    cache.run(key, 0, compute)
    cache.run(key, 0, compute)
    assert len(calls) == 2 and len(cache) == 0
    cache.run(key, 300, compute)
    assert cache.run(key, 300, compute)[1] is True
    assert cache.run(key, 300, compute, bypass=True) == (4, False) and cache.run(key, 300, compute) == (4, True)


def test_the_key_separates_users_filters_displays_and_job_versions_and_the_time_is_capped():
    base = make_key('j', 1, {'name': 'D'}, {'r': ['EMEA']}, 1)
    assert base == make_key('j', 1, {'name': 'D'}, {'r': ['EMEA']}, 1)
    for other in (make_key('j', 2, {'name': 'D'}, {'r': ['EMEA']}, 1), make_key('j', 1, {'name': 'D'}, {'r': ['APAC']}, 1),
                  make_key('j', 1, {'name': 'E'}, {'r': ['EMEA']}, 1), make_key('j', 1, {'name': 'D'}, {'r': ['EMEA']}, 2)):
        assert other != base
    clock, cache = Clock(), ResultCache(clock=Clock())
    cache.put(base, 'x', 10 ** 9)
    cache._clock.now = MAX_TTL - 1
    assert cache.get(base) == 'x'
    cache._clock.now = MAX_TTL + 1
    assert cache.get(base) is None


def test_the_cache_holds_64_entries_oldest_first_and_a_refresh_drops_a_jobs_entries():
    cache = ResultCache(clock=Clock())
    for i in range(70):
        cache.put(make_key('a', 1, {'i': i}, {}), i, 60)
    assert len(cache) == 64 and cache.get(make_key('a', 1, {'i': 0}, {})) is None and cache.get(make_key('a', 1, {'i': 69}, {})) == 69
    cache.put(make_key('b', 1, {}, {}), 'b', 60)
    assert cache.drop_job('a') == 63 and len(cache) == 1 and cache.get(make_key('b', 1, {}, {})) == 'b'
