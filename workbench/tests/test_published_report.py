"""The public synthetic handout must match the numerical example on both platforms."""
from hashlib import sha256
import json
from pathlib import Path
import sys

WB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WB))
import scenarios
import practice_paper


def test_published_inventory_report():
    public = WB/'examples/inventory-report'
    spec = WB/'examples/scenarios/inventory.json'
    meta = json.loads((public/'validation.json').read_bytes())
    assert set(meta['sha256']) == {'0000000.pdf', 'inventory.md', 'inventory.json', 'policies.csv', 'policies.svg'}
    for name, expected in meta['sha256'].items():
        raw = (public/name).read_bytes()
        if not name.endswith('.pdf'):
            raw = raw.replace(b'\r\n', b'\n')
        assert sha256(raw).hexdigest() == expected, name
    assert sha256(spec.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == meta['input_sha256']
    result = json.loads((public/'inventory.json').read_bytes())
    replay = scenarios.run(json.loads(spec.read_bytes()))
    for key in ('best_order', 'best_cost', 'baseline_cost', 'savings', 'sensitivity',
                'rankings', 'pareto_orders', 'demand_counts'):
        assert result[key] == replay[key], key
    assert (public/'inventory.md').read_text(encoding='utf-8') == practice_paper.paper(
        replay, json.loads(spec.read_bytes()), 'policies.svg')
    assert meta['pdf']['machine_checks_pass'] and meta['pdf']['full_compliance'] == 'NOT_VERIFIED'
