def test_first_write_in_scope_leaves_root_empty():
    from agentic_systems import Memory, RunResult, _context

    memory = Memory(capacity=2)
    with _context._isolated_memory():
        assert memory._snapshot() == (0, [])
        memory.remember(RunResult(execution_id='first', data={'price': 7}, ok=True))
        revision, entries = memory._snapshot()
        assert revision == 1
        assert [row['execution_id'] for row in entries] == ['first']
    assert memory._snapshot() == (0, [])
