"""Legacy executable load_skill retains named tuple access and module ownership."""
import gc
import sys
import weakref

import pytest
import agentic_systems as toolkit


@pytest.fixture
def loaded_folder(tmp_path):
    folder = tmp_path / 'legacy-pricing'
    folder.mkdir()
    (folder / 'SKILL.md').write_text('# Legacy executable pricing fixture\n', encoding='utf-8')
    (folder / '__init__.py').write_text('', encoding='utf-8')
    (folder / 'runtime.py').write_text(
        'def total(quantity):\n'
        '    if quantity <= 0:\n'
        '        raise ValueError("quantity must be positive")\n'
        '    return quantity * 4410\n', encoding='utf-8')
    (folder / 'skill.py').write_text(
        'import agentic_systems as toolkit\n\n'
        '@toolkit.tool\n'
        'def quote(quantity: int) -> dict:\n'
        '    from .runtime import total\n'
        '    return {"total_cents": total(quantity)}\n\n'
        '@toolkit.tool\n'
        'def check_budget(total_cents: int) -> dict:\n'
        '    return {"within_budget": total_cents <= 30000}\n\n'
        'def build_skill():\n'
        '    return toolkit.skill(name="legacy-pricing", tools=(quote, check_budget),\n'
        '                         instructions="Use the explicit authored price.", version="legacy-1")\n',
        encoding='utf-8')
    return folder


def test_loaded_two_tools_keep_named_position_order_inspection_and_run(loaded_folder):
    pricing = toolkit.load_skill(loaded_folder)
    quote, budget = pricing.tools
    assert isinstance(pricing.tools, tuple)
    assert pricing.tools[0] is pricing.tools['quote'] is quote
    assert pricing.tools[1] is pricing.tools['check_budget'] is budget
    assert pricing.tools[-1] is budget
    assert list(pricing.tools) == [quote, budget]
    assert tuple(pricing.tools) == pricing.tools[:] == (quote, budget)
    assert type(pricing.tools[:]) is tuple
    assert [item['name'] for item in pricing.inspect()['tools']] == ['quote', 'check_budget']
    assert pricing.inspect()['instructions'] == 'Use the explicit authored price.'
    assert pricing.inspect()['version'] == 'legacy-1'
    priced = pricing.tools['quote'].run({'quantity': 6})
    assert priced.ok and priced.data == {'total_cents': 26460}
    assert priced.check_invariants().ok
    checked = pricing.tools['check_budget'].run(priced.data)
    assert checked.ok and checked.data == {'within_budget': True}
    assert checked.check_invariants().ok
    with pytest.raises(KeyError):
        pricing.tools['absent']
    with pytest.raises(IndexError):
        pricing.tools[2]


def test_retained_named_tool_keeps_lazy_relative_import_until_last_owner_dies(loaded_folder):
    pricing = toolkit.load_skill(loaded_folder)
    retained = pricing.tools['quote']
    assert retained._module_owner is pricing.tools['check_budget']._module_owner
    owner = weakref.ref(retained._module_owner)
    package = retained._function.__module__.rsplit('.', 1)[0]
    assert package.startswith('_loaded_skill_')
    assert package in sys.modules and package + '.skill' in sys.modules
    assert package + '.runtime' not in sys.modules
    del pricing
    gc.collect()
    assert owner() is not None and package in sys.modules
    result = retained.run({'quantity': 6})
    assert result.ok and result.data == {'total_cents': 26460}
    assert result.check_invariants().ok
    assert package + '.runtime' in sys.modules
    del result, retained
    gc.collect()
    assert owner() is None
    assert not any(name == package or name.startswith(package + '.') for name in sys.modules)
