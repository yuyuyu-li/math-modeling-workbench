"""SKILL_ROOT resolution for the utils/plot_style compatibility layer."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[2]
spec = spec_from_file_location('plot_style', BASE / 'utils/plot_style.py')
ps = module_from_spec(spec)
spec.loader.exec_module(ps)


def make_skill_root(directory):
    """Create the marker files that identify a math-modeling skill root."""
    (directory / 'references/roles/编程手/scripts').mkdir(parents=True)
    (directory / 'SKILL.md').write_text('# skill\n', encoding='utf-8')
    (directory / 'VERSION').write_text('test\n', encoding='utf-8')
    (directory / 'references/roles/编程手/scripts/plot_style.py').write_text('', encoding='utf-8')
    return directory


def test_repository_skill_root_is_resolved():
    """Inside this repository the skill is a sibling subtree, not an ancestor."""
    assert ps.SKILL_ROOT is not None
    assert ps.SKILL_ROOT == BASE / '.agents/skills/math-modeling'
    assert ps._is_math_modeling_skill_root(ps.SKILL_ROOT)


def test_ancestor_layout_still_resolves(tmp_path):
    root = make_skill_root(tmp_path / 'math-modeling')
    (root / 'utils').mkdir()
    assert ps._find_skill_root(root / 'utils/plot_style.py') == root


def test_nested_repository_layout_resolves(tmp_path):
    root = make_skill_root(tmp_path / '.agents/skills/math-modeling')
    (tmp_path / 'utils').mkdir()
    assert ps._find_skill_root(tmp_path / 'utils/plot_style.py') == root


def test_directory_without_markers_is_not_a_skill_root(tmp_path):
    """A directory missing SKILL.md, VERSION or the role scripts is not a root."""
    (tmp_path / 'utils').mkdir()
    assert ps._is_math_modeling_skill_root(tmp_path) is False
    root = make_skill_root(tmp_path / 'math-modeling')
    (root / 'VERSION').unlink()
    assert ps._is_math_modeling_skill_root(root) is False


def test_outputs_inside_the_skill_root_are_rejected():
    with pytest.raises(ValueError):
        ps.resolve_output_stem(ps.SKILL_ROOT / 'assets/figures/demo.png')
