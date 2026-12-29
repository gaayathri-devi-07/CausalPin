from scripts.seed_synthetic_data import START, incidents, orders


def test_synthetic_orders_are_reproducible_and_span_regions_and_days():
    first = orders()
    assert first == orders()
    assert len(first) == 2400
    assert len({region for _, region, _ in first}) == 5
    assert len({stamp.date() for _, _, stamp in first}) == 14
    assert all(amount > 0 and START <= stamp < START.replace(day=29) for amount, _, stamp in first)


def test_incident_traces_have_source_dependencies_and_an_uncertain_case():
    cases = incidents("42703")
    assert len(cases) == 4
    assert len({case.correlation_id for case in cases}) == 4
    assert all(case.signal()["data_origin"] == "synthetic" for case in cases)
    for case in cases[:3]:
        components = [event[1] for event in case.events]
        assert any(
            dependency in components[:index]
            for index, event in enumerate(case.events)
            for dependency in event[4]
        )
    assert len(cases[-1].events) == 1
