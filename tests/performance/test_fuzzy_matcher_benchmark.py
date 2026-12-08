
import sys
from pathlib import Path

import time
import statistics

import pandas as pd

# Add project root to Python import path.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.matching.fuzzy_matcher import FuzzyMatcher


def create_benchmark_data(catalogue_size):
    """Generate synthetic catalogue and farmer data."""

    catalogue_records = []

    for index in range(catalogue_size):
        catalogue_records.append({
            "canonical_parent_name": f"fresh vegetable product {index}",
            "canonical_child_name": "",
            "normalized_unit": "kg",
            "item_code": f"ITEM-{index}",
        })

    farmer_records = [
        {
            "canonical_farmer_name": "fresh vegetable product 10",
            "normalized_unit": "kg",
        },
        {
            "canonical_farmer_name": "fresh vegetable product 100",
            "normalized_unit": "kg",
        },
        {
            "canonical_farmer_name": "fresh vegetable product 500",
            "normalized_unit": "kg",
        },
    ]

    return (
        pd.DataFrame(farmer_records),
        pd.DataFrame(catalogue_records),
    )


def benchmark_matcher(catalogue_size, repetitions=5):
    """Measure fuzzy matching execution time."""

    farmer_df, catalogue_df = create_benchmark_data(
        catalogue_size
    )

    matcher = FuzzyMatcher(
        min_score=70,
        max_candidates=5,
    )

    # Warm-up run
    matcher.find_candidates(
        farmer_df,
        catalogue_df,
    )

    execution_times = []

    for _ in range(repetitions):

        start = time.perf_counter()

        results = matcher.find_candidates(
            farmer_df,
            catalogue_df,
        )

        elapsed = time.perf_counter() - start

        execution_times.append(elapsed)

    return {
        "catalogue_size": catalogue_size,
        "repetitions": repetitions,
        "average_seconds": statistics.mean(execution_times),
        "minimum_seconds": min(execution_times),
        "maximum_seconds": max(execution_times),
        "candidate_count": len(results),
    }


def test_fuzzy_matcher_benchmark():
    """Benchmark fuzzy matching at different catalogue sizes."""

    print("\nFUZZY MATCHER PERFORMANCE BENCHMARK")
    print("=" * 65)

    for size in [1000, 5000, 10000]:

        result = benchmark_matcher(size)

        print(f"\nCatalogue size: {result['catalogue_size']}")
        print(f"Average time: {result['average_seconds']:.6f} seconds")
        print(f"Minimum time: {result['minimum_seconds']:.6f} seconds")
        print(f"Maximum time: {result['maximum_seconds']:.6f} seconds")
        print(f"Candidates generated: {result['candidate_count']}")

        assert result["average_seconds"] > 0
        assert result["candidate_count"] >= 0


if __name__ == "__main__":
    test_fuzzy_matcher_benchmark()
