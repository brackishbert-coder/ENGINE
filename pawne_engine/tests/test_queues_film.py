from pawne_engine.queues.film import _token_stack_rows


def test_token_stack_rows_are_per_building_newest_first_and_capped():
    events = [
        {"t": 1, "event": "token placed", "item": "old", "place": "Library"},
        {"t": 2, "event": "token placed", "item": "gone", "place": "Library"},
        {"t": 3, "event": "token placed", "item": "middle", "place": "Library"},
        {"t": 4, "event": "token placed", "item": "new", "place": "Library"},
        {"t": 5, "event": "token picked up", "item": "gone", "place": "Library"},
        {"t": 6, "event": "token placed", "item": "newest", "place": "Library"},
        {"t": 7, "event": "token placed", "item": "pond-item", "place": "Duck Pond"},
    ]

    assert _token_stack_rows(events, 7) == {
        "Library": ["newest", "new", "middle", None],
        "Duck Pond": ["pond-item"],
    }
    assert _token_stack_rows(events, 3.5) == {
        "Library": ["middle", "gone", "old"],
    }
