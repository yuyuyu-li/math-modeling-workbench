"""Time-sliced branch and bound for one fixed-cost closed tour.

A checkpoint partitions *all* permutations into prefix blocks.  Each block
stays represented even when pruned. On restart we reconstruct every bound
from the inputs, never from a purported list of unfinished work.
"""
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import heapq
import json
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic

import manage
import tours
from experiments import digest, inside, number, text
from solutions import fields, formatted, integer, unique_object

# The certificate grows with the search. Keep this a bounded, local exercise.
MAX_STOPS = 25
VERIFY_DP_LIMIT = 16  # optional, separate from normal solution-check and the search clock
MAX_BLOCKS = 50_000
SAVE_INTERVAL = 2.0


def _json(data):
    return json.loads(data.decode('utf-8-sig'), parse_float=Decimal,
                      parse_constant=number, object_pairs_hook=unique_object)


def _hash(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False,
                             separators=(',', ':')).encode()).hexdigest()


class Model:
    def __init__(self, base, contract):
        self.base = base
        self.inputs = {}

        def load(ref):
            expected = None
            if isinstance(ref, dict):
                fields(ref, ['path', 'sha256'])
                expected = text(ref['sha256'], 'sha256').lower()
                ref = ref['path']
            path = inside(base, ref)
            name = path.relative_to(base).as_posix()
            if name in self.inputs:
                raise ValueError(f'Duplicate tour input: {ref}')
            data = path.read_bytes()
            self.inputs[name] = sha256(data).hexdigest()
            if expected is not None and self.inputs[name] != expected:
                raise ValueError(f'STALE source: {ref}')
            return _json(data)

        spec = load(contract)
        fields(spec, ['schema_version', 'kind', 'unit', 'start', 'costs'], ['candidate', 'claims'])
        if integer(spec['schema_version'], 'schema_version') != 1 or spec['kind'] != 'tour':
            raise ValueError('Expected a version 1 tour contract')
        self.unit = text(spec['unit'], 'unit')
        if self.unit.strip() != self.unit or not self.unit.isprintable():
            raise ValueError('Use a printable unit without surrounding spaces')
        self.raw = load(spec['costs'])
        self.names, self.d, self.scale = tours.matrix(self.raw, spec['start'])
        self.n = len(self.names)
        if self.n > MAX_STOPS:
            raise ValueError(f'tour-run supports at most {MAX_STOPS} stops. Use solution-check for larger tours.')
        starts = [tours.nearest(self.d)]
        self.baseline = tours.route_cost(self.d, starts[0])
        self.candidate = None
        if 'candidate' in spec:
            issues = []
            route = tours.parse_route(load(spec['candidate']), self.names, issues)
            if issues:
                raise ValueError(f'Invalid candidate: {issues}')
            self.candidate = tours.route_cost(self.d, route)
            starts.append(route)
        self.initial = min((tours.improve(self.d, p)[0] for p in starts),
                           key=lambda p: tours.route_cost(self.d, p))
        self.heuristic = tours.route_cost(self.d, self.initial)

        # Use a *fixed* dual pair. A descendant fixes more arcs, so its
        # minimum outgoing and incoming relaxations cannot decrease.
        pairs = [tours.reduced_costs(self.d), tours.reduced_costs(list(zip(*self.d)))[::-1]]
        self.u, self.v = max(pairs, key=lambda uv: sum(uv[0]) + sum(uv[1]))
        self.dual = sum(self.u) + sum(self.v)
        self.r = [[c - self.u[i] - self.v[j] for j, c in enumerate(row)]
                  for i, row in enumerate(self.d)]
        if any(self.r[i][j] < 0 for i in range(self.n) for j in range(self.n) if i != j):
            raise ValueError('Invalid row/column dual certificate')

    def as_number(self, cost):
        # The shared scalar parser accepts finite decimals with scale <= 100.
        return formatted(Fraction(cost, self.scale), 100).rstrip('0').rstrip('.')

    def bound(self, path):
        """Lower bound for all cycles with this prefix and at least one unvisited stop."""
        left = [i for i in range(self.n) if i not in path]
        rows, cols = (path[-1], *left), (0, *left)
        fixed = self.dual + tours.route_cost(self.r, path)
        # No self loops and no return to the depot before visiting 'left'.
        outgoing = sum(min(self.r[i][j] for j in cols if i != j and (i != path[-1] or j != 0))
                       for i in rows)
        incoming = sum(min(self.r[i][j] for i in rows if i != j and (i != path[-1] or j != 0))
                       for j in cols)
        return fixed + max(outgoing, incoming)

    def check_sources(self):
        for name, version in self.inputs.items():
            if digest(inside(self.base, name)) != version:
                raise ValueError('Tour input changed while running: ' + name)


def _independent_bound(model, path):
    """Reprice the remaining rows/columns in original cost units, without Model.bound."""
    pending = set(range(model.n)).difference(path)
    p, q = path[-1], 0
    d, u, v = model.d, model.u, model.v
    # Each remaining destination is entered once, so subtracting a price
    # per destination and adding back the total is exact for a full suffix.
    by_row = sum(v[j] for j in pending) + v[q] + min(d[p][j] - v[j] for j in pending)
    by_col = sum(u[i] for i in pending) + u[p] + min(d[i][q] - u[i] for i in pending)
    for k in pending:
        by_row += min(d[k][j] - v[j] for j in (pending - {k}) | {q})
        by_col += min(d[i][k] - u[i] for i in (pending - {k}) | {p})
    return sum(d[a][b] for a, b in zip(path, path[1:])) + max(by_row, by_col)


def _coverage(model, heap, audit=False):
    """Non-overlap plus exact cardinality proves there is no missing branch."""
    previous = ()
    count = nodes = 0
    n = model.n
    for bound, path in sorted(heap, key=lambda item: item[1]):
        if not (0 < len(path) < n and path[0] == 0 and len(set(path)) == len(path)
                and all(0 <= x < n for x in path)):
            raise ValueError('Invalid prefix in tour certificate')
        # In lexical order all descendants follow the prefix itself.
        common = 0
        for a, b in zip(previous, path):
            if a != b:
                break
            common += 1
        if previous and common == len(previous):
            raise ValueError('Overlapping tour blocks')
        nodes += len(path) - common - 1  # distinct proper prefixes = expanded nodes
        count += math.factorial(n - len(path))
        previous = path
        if audit and _independent_bound(model, path) != bound:
            raise ValueError('Independent lower bound disagrees with search')
    if count != math.factorial(n - 1):
        raise ValueError('Missing tour blocks in checkpoint')
    return nodes


def _verify(model, heap, route):
    """Read costs by their original labels. Check the whole partition, not just the route."""
    for i, a in enumerate(model.names):
        for j, b in enumerate(model.names):
            if Fraction(number(model.raw[a][b])) != Fraction(model.d[i][j], model.scale):
                raise ValueError(f'Input conversion mismatch: {a} -> {b}')
    _coverage(model, heap, audit=True)
    labels = [model.names[i] for i in route]
    if labels[0] != labels[-1] or set(labels[:-1]) != set(model.raw) or len(labels) != len(model.raw)+1:
        raise ValueError('Incumbent does not visit each original label once')
    direct = sum(Fraction(number(model.raw[a][b])) for a, b in zip(labels, labels[1:]))
    lower, upper = heap[0][0], tours.route_cost(model.d, route)
    if direct != Fraction(upper, model.scale):
        raise ValueError('Route cost disagrees with raw matrix')
    outcome = {'coverage': 'ALL_PERMUTATIONS', 'pricing': 'RECHECKED', 'held_karp': 'SIZE_LIMIT'}
    if model.n <= VERIFY_DP_LIMIT:
        opt, witness = tours.held_karp(model.d)
        if not lower <= opt <= upper or tours.route_cost(model.d, witness) != opt:
            raise ValueError('Independent Held-Karp result conflicts with checkpoint bounds')
        outcome['held_karp'] = 'OPTIMUM_MATCHED' if lower == upper else 'OPTIMUM_WITHIN_BOUNDS'
    return outcome


def _summary(model, heap, route, nodes):
    lower = heap[0][0]
    upper = tours.route_cost(model.d, route)
    if (sorted(route[:-1]) != list(range(model.n)) or route[0] != 0 or route[-1] != 0
            or not lower <= upper <= model.heuristic <= model.baseline
            or (model.candidate is not None and upper > model.candidate)):
        raise ValueError('Invalid tour incumbent or bounds')
    if any(len(p) == model.n - 1 and cost < upper for cost, p in heap):
        raise ValueError('Recorded best route is worse than a fully determined completion')
    final = lower == upper
    values = dict(baseline=model.baseline, heuristic=model.heuristic, best=upper,
                  lower_bound=lower, bound_width=upper-lower, savings_vs_baseline=model.baseline-upper)
    if model.candidate is not None:
        values['candidate'] = model.candidate
    if final:
        values['optimum'] = upper
    return dict(status='OPTIMAL_IN_MODEL' if final else 'FEASIBLE',
                proof='PREFIX_COVER' if final else 'UNVERIFIED',
                unit=model.unit, nodes_total=nodes, blocks=len(heap),
                tours_covered=math.factorial(model.n - 1),
                best_route=[model.names[x] for x in route],
                metrics={k: model.as_number(v) for k, v in values.items()},
                paper='NOT_CHECKED')


def _stop(model, heap, best, limit, used, elapsed, seconds):
    if heap[0][0] == best:
        return 'BOUND_MATCH'
    if limit is not None and used >= limit:
        return 'NODE_LIMIT'
    if elapsed >= seconds:
        return 'TIME_LIMIT'
    if len(heap) + model.n - len(heap[0][1]) - 1 > MAX_BLOCKS:
        return 'PARTITION_LIMIT'
    return None


def _restore(model, data, identity):
    record = _json(data)
    fields(record, ['identity', 'result', 'prefixes', 'slice', 'sha256'])
    if record.pop('sha256') != _hash(record):
        raise ValueError('Tour checkpoint checksum mismatch. Preserve it and use --run v2.')
    if _hash(record['identity']) != _hash(identity):
        raise ValueError('STALE tour contract, inputs or solver. Preserve this version and use a new --run.')
    prefixes = record['prefixes']
    if not isinstance(prefixes, list) or not 1 <= len(prefixes) <= MAX_BLOCKS:
        raise ValueError('Invalid checkpoint partitions')
    # Each stop is one byte in the index order [depot, sorted other IDs].
    heap = [(0, tuple(bytes.fromhex(p))) for p in prefixes]
    nodes = _coverage(model, heap)
    heap = [(model.bound(p), p) for _, p in heap]
    heapq.heapify(heap)
    issues = []
    route = tours.parse_route(record['result']['best_route'], model.names, issues)
    if issues or _hash(_summary(model, heap, route, nodes)) != _hash(record['result']):
        raise ValueError('Stored tour, bounds or status disagree with recomputation')
    timing = record['slice']
    fields(timing, ['stop', 'seconds', 'node_limit', 'elapsed_seconds', 'expanded'])
    limit, used = timing['node_limit'], timing['expanded']
    elapsed, seconds = number(timing['elapsed_seconds']), number(timing['seconds'])
    if (not 0 <= integer(used, 'expanded') <= nodes or elapsed < 0 or seconds <= 0
            or limit is not None and (integer(limit, 'node_limit') < 1 or used > limit)):
        raise ValueError('Invalid checkpoint budget')
    stop = _stop(model, heap, tours.route_cost(model.d, route), limit, used, elapsed, seconds)
    if timing['stop'] != (stop or ('IN_PROGRESS' if nodes else 'READY')):
        raise ValueError('Inconsistent checkpoint stop reason')
    return heap, route, nodes, timing


def _publish(model, output, old_sha, identity, heap, result, timing):
    payload = dict(identity=identity, result=result, slice=timing,
                   prefixes=sorted(bytes(path).hex() for _, path in heap))
    payload['sha256'] = _hash(payload)
    output.parent.mkdir(exist_ok=True)
    if output.resolve() != output or output.is_symlink():
        raise ValueError('Tour checkpoint path changed during search')
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / 'checkpoint'
        manage.write_json(staged, payload)
        version = digest(staged)
        model.check_sources()
        if old_sha is None:
            os.link(staged, output)  # publish exclusively, including on NTFS
        else:
            if output.resolve() != output or digest(output) != old_sha:
                raise ValueError('Tour checkpoint changed during search. Stop other writers.')
            os.replace(staged, output)
    return version


def _advance(model, heap, route, nodes, seconds, limit, save):
    started = monotonic()
    next_save = SAVE_INTERVAL
    first = nodes
    best = tours.route_cost(model.d, route)
    while True:
        elapsed = monotonic() - started
        reason = _stop(model, heap, best, limit, nodes-first, elapsed, seconds)
        if reason is None and (nodes == first or elapsed < next_save):
            # Replace one block by all its immediate children. Even blocks that
            # cannot improve the incumbent stay in the partition as evidence.
            _, path = heapq.heappop(heap)
            for i in range(1, model.n):
                if i in path:
                    continue
                child = path + (i,)
                bound = model.bound(child)
                heapq.heappush(heap, (bound, child))
                if len(child) == model.n - 1 and bound < best:
                    last, = set(range(model.n)).difference(child)
                    route = list(child) + [last, 0]
                    best = tours.route_cost(model.d, route)
                    if best != bound:
                        raise ValueError('Inconsistent forced return arc')
            nodes += 1
            continue
        timing = dict(stop=reason or 'IN_PROGRESS', seconds=str(seconds), node_limit=limit,
                      elapsed_seconds=str(elapsed), expanded=nodes-first)
        report = save(route, nodes, timing)
        if reason:
            return report
        next_save = monotonic() - started + SAVE_INTERVAL


def run_tour(base, contract, run='v1', seconds=5.0, nodes=None, status=False, verify=False):
    """Solve or resume. Status and independent verification never write a file."""
    if not isinstance(run, str) or not re.fullmatch(r'v[1-9][0-9]{0,5}', run):
        raise ValueError('Use a version like --run v1 or --run v2')
    if type(seconds) not in (int, float) or not 0 < seconds < math.inf:
        raise ValueError('--seconds must be finite and positive')
    if nodes is not None and integer(nodes, '--nodes') < 1:
        raise ValueError('--nodes must be a positive integer')
    if status and verify:
        raise ValueError('Choose --status or --verify')
    base = Path(base).resolve()
    relative = f'results/tour-{run}.json'
    output = inside(base, relative)
    if output != base / relative or output.is_symlink():
        raise ValueError('Unexpected link in tour checkpoint path')
    model = Model(base, contract)
    if relative in model.inputs:
        raise ValueError('Checkpoint would overwrite a tour input')
    identity = dict(schema_version=1, kind='tour-prefix-cover', run=run, inputs=model.inputs,
                    solver={name: digest(Path(__file__).with_name(name)) for name in
                            ('timed_tour.py', 'tours.py', 'solutions.py', 'experiments.py')})
    state_sha = None

    def report(result, timing):
        return dict(result, checkpoint=relative, checkpoint_sha256=state_sha,
                    identity=identity, last_slice=timing)

    def save(incumbent, count, timing):
        nonlocal state_sha
        result = _summary(model, heap, incumbent, count)
        if _coverage(model, heap, audit=result['status'] == 'OPTIMAL_IN_MODEL') != count:
            raise ValueError('Inconsistent tour search history')
        state_sha = _publish(model, output, state_sha, identity, heap, result, timing)
        return report(result, timing)

    if output.exists():
        data = output.read_bytes()
        state_sha = sha256(data).hexdigest()
        heap, route, count, timing = _restore(model, data, identity)
        result = _summary(model, heap, route, count)
        if status or verify or result['status'] == 'OPTIMAL_IN_MODEL' or timing['stop'] == 'PARTITION_LIMIT':
            info = report(result, timing)
            if verify:
                info['verification'] = _verify(model, heap, route)
            model.check_sources()
            if digest(output) != state_sha:
                raise ValueError('Tour checkpoint changed during inspection')
            return info
    elif status or verify:
        raise ValueError('No tour checkpoint. Run tour-run without --status or --verify first.')
    else:
        heap = [(model.bound((0,)), (0,))]
        route, count = model.initial, 0
        final = heap[0][0] == model.heuristic
        initial = save(route, count, dict(stop='BOUND_MATCH' if final else 'READY',
                                          seconds=str(seconds), node_limit=nodes,
                                          elapsed_seconds='0', expanded=0))
        if final:
            return initial
    try:
        return _advance(model, heap, route, count, seconds, nodes, save)
    except KeyboardInterrupt as exc:
        raise ValueError(f'Interrupted. Resume from the last atomic checkpoint: {relative}') from exc
