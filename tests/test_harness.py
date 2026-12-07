import pytest

from pqcbench.harness import Budget, Timing, measure, pooled_mean_us, spread, summarize


def test_summarize_basic():
    s = summarize([1000, 2000, 3000, 4000, 5000])  # ns → 1..5 µs
    assert s["median_us"] == pytest.approx(3.0)
    assert s["q1_us"] == pytest.approx(2.0)
    assert s["q3_us"] == pytest.approx(4.0)
    assert s["iqr_us"] == pytest.approx(2.0)
    assert s["ops_per_s"] == pytest.approx(1e6 / 3)
    assert s["n_samples"] == 5


def test_summarize_rejects_empty():
    with pytest.raises(ValueError):
        summarize([])


def test_measure_respects_min_samples_and_batches():
    calls = []
    timing = measure(lambda: calls.append(1), Budget(target_s=0.01, min_samples=7, warmup_s=0.001))
    assert len(timing.samples_ns) >= 7
    assert timing.batch_size >= 1
    assert all(x > 0 for x in timing.samples_ns)
    # Un append es muy rápido: el lote debe agrupar muchas llamadas para superar 1 ms.
    assert timing.batch_size > 10
    assert len(calls) >= timing.n_ops


def test_pooled_mean_weights_by_batch_size():
    a = Timing([1000.0, 3000.0], batch_size=1)  # 2 operaciones, 4 µs en total
    b = Timing([2000.0], batch_size=10)  # 10 operaciones, 20 µs en total
    assert pooled_mean_us([a, b]) == pytest.approx(24 / 12)


def test_spread():
    assert spread([10.0, 11.0, 9.0]) == pytest.approx(0.2)
    assert spread([5.0]) == 0.0
