from evals.run_evals import load_golden, results_match


def test_golden_set_is_well_formed():
    items = load_golden()
    assert len(items) >= 20
    assert len({q["id"] for q in items}) == len(items)
    for q in items:
        assert q.get("reference_sql") or q.get("expect_refusal") or q.get("lineage_only")


def test_results_match_ignores_rounding_and_extra_columns():
    assert results_match([(1234.4,)], [(1234.0,)], ordered=False)
    assert results_match([("Eliquis",)], [("eliquis", 512)], ordered=False)
    assert not results_match([("a",), ("b",)], [("b",), ("a",)], ordered=True)
    assert results_match([("a",), ("b",)], [("b",), ("a",)], ordered=False)
    assert not results_match([(1,)], [(1,), (2,)], ordered=False)
