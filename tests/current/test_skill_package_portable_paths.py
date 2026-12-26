"""Portable package paths reject independent limits and raw ZIP separators."""
import io
from pathlib import Path
import zipfile

import pytest

import agentic_systems as toolkit


SKILL = '---\nname: skill-a\ndescription: Use to validate portable package paths.\n---\nInstructions.\n'


def wire_zip(member):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('skill-a/SKILL.md', SKILL)
        archive.writestr(member, 'REFERENCE')
    return buffer.getvalue()


def test_zip_total_path_limit_is_independent_of_component_and_depth_limits(tmp_path):
    member = 'skill-a/' + '/'.join(['a' * 150] * 7) + '/reference.md'
    assert len(member) > 1024
    assert all(len(part) <= 255 for part in member.split('/'))
    assert member.count('/') < 32
    archive = tmp_path / 'long-path.zip'
    archive.write_bytes(wire_zip(member))
    with pytest.raises(ValueError):
        toolkit.SkillPackage(archive)


@pytest.mark.parametrize('value', [1, Path('references/prices.md'), ['references/prices.md']])
def test_read_reference_rejects_truthy_non_string_paths_explicitly(tmp_path, value):
    source = tmp_path / 'skill-a'
    (source / 'references').mkdir(parents=True)
    (source / 'SKILL.md').write_text(SKILL, encoding='utf-8')
    (source / 'references/prices.md').write_text('REFERENCE', encoding='utf-8')
    package = toolkit.SkillPackage(source)
    with pytest.raises(ValueError):
        package.read_reference(value)


def test_raw_zip_interior_backslash_is_rejected_with_valid_skill_root(tmp_path):
    portable = b'skill-a/references/a/b.md'
    forbidden = b'skill-a/references/a\\b.md'
    original = wire_zip(portable.decode('ascii'))
    # Change both local and central filename headers after writing: ZipInfo on
    # Windows otherwise normalizes separators before it creates the wire bytes.
    assert len(portable) == len(forbidden) and original.count(portable) == 2
    control = tmp_path / 'control.zip'
    control.write_bytes(original)
    assert toolkit.SkillPackage(control).metadata['name'] == 'skill-a'
    mutated = original.replace(portable, forbidden)
    assert len(mutated) == len(original) and mutated.count(forbidden) == 2
    archive = tmp_path / 'backslash-wire.zip'
    archive.write_bytes(mutated)
    with pytest.raises(ValueError):
        toolkit.SkillPackage(archive)
