"""
claude_bp — compact batch helpers for driving the editor through unreal-mcp.

Why: every separate MCP call is a round trip, and raw tool results are large JSON.
Run several steps inside ONE `execute_python` call and return only a short summary.

Usage inside execute_python (call_tool is injected into the script namespace,
so pass it in once with bind()):

    import claude_bp as h          # Content/Python is on sys.path already
    h.bind(call_tool)
    # after editing this file: import importlib; importlib.reload(h) before bind

    bp = '/Game/Abilities/GA_Example.GA_Example'
    {
        'cdo':   await h.cdo(bp, ['instancingPolicy', 'activationBlockedTags']),
        'nodes': await h.nodes(h.graph(bp, 'EventGraph'), title='Apply'),
    }

All helpers are async (await them). Every result is plain, short Python data.
"""

import json

# ---------- project settings: fill in for your project, keep them when updating from the template ----------
CHARACTER_CLASS = ''   # part of your character class name, for watch_montages(); '' = every Character
INPUT_ACTIONS = '/Game/Input/Actions/'   # folder of the IA_* assets, for ctx.press() and map_keys()
TRACE_NOTIFY = 'AnimNotifyState_MeleeTrace'   # melee trace notify state for add_melee_trace(): C++ class name, or a Blueprint package path
TRACE_TAG_PROPERTY = 'hitEventTag'   # its gameplay tag property ('' = it has none)
TRACE_TAG = 'Event.Melee.Hit'        # the tag written there
PIE_LOG_PATTERN = r'MonWatch|Error'   # log lines pie_log() keeps

_ct = None

BT = 'BlueprintToolsets.BlueprintToolset.'
DSL = 'BlueprintToolsets.BlueprintDslToolset.'
OBJ = 'EditorToolset.ObjectToolset.'
ASSET = 'EditorToolset.AssetToolset.'
GAS = 'GASToolsets.AbilitySystemInspectorToolset.'
LOG = 'Engine.LogSubsystem.'


def bind(call_tool):
    """Store the call_tool function the script namespace provides."""
    global _ct
    _ct = call_tool


async def _call(tool, **kw):
    if _ct is None:
        raise RuntimeError('call h.bind(call_tool) first')
    r = await _ct(tool, **kw)
    if isinstance(r, dict) and 'returnValue' in r and len(r) == 1:
        return r['returnValue']
    return r


def _ref(path):
    return {'refPath': path}


def _path(obj):
    if isinstance(obj, dict):
        return obj.get('refPath', '')
    return str(obj)


def _short(path):
    """'/Game/X/GA.GA:EventGraph.K2Node_CallFunction_3' -> 'K2Node_CallFunction_3'."""
    return path.rsplit('.', 1)[-1].rsplit(':', 1)[-1]


# ---------- paths ----------

def graph(bp_path, graph_name='EventGraph'):
    """Graph reference path. Abilities made from GameplayAbility use 'Gameplay Ability Graph'
    when created by the GA factory; plain BPs use 'EventGraph'. Use graphs() to check."""
    return f'{bp_path}:{graph_name}'


async def graphs(bp_path):
    """Graph names of a Blueprint (functions, macros, event graphs)."""
    r = await _call(BT + 'ListGraphs', blueprint=_ref(bp_path))
    return [_path(g).rsplit(':', 1)[-1] for g in r]


# ---------- reading ----------

async def dsl(bp_path, scope=''):
    """Whole graph (or 'Graph' / 'Graph/Entry') as compact DSL text. Skips unwired nodes."""
    r = await _call(DSL + 'Read', assetPath=bp_path, scope=scope)
    return r['dsl']


def _obj(path):
    """'/Game/A/B' -> '/Game/A/B.B' (object path); object paths pass through."""
    return path if '.' in path.rsplit('/', 1)[-1] else path + '.' + path.rsplit('/', 1)[-1]


async def cdo(bp_path, props):
    """Class-default values (e.g. abilityTags, activationBlockedTags, EquipAbilityClass).
    bp_path: package or object path. camelCase names only: BP variables with spaces
    ('Gameplay Effect Class') fail here; read them with cdo_obj(...).get_editor_property(name)."""
    obj = await _call(BT + 'GetDefaultObject', blueprint=_ref(_obj(bp_path)))
    return await props_of(_path(obj), props)


async def props_of(obj_path, props):
    """Property values of any object path (CDO, actor, component), as a dict."""
    r = await _call(OBJ + 'GetProperties', instance=_ref(obj_path), properties=list(props))
    return json.loads(r) if isinstance(r, str) else r


async def list_props(obj_path, name_filter='', depth=1):
    r = await _call(OBJ + 'ListProperties', instance=_ref(obj_path), nameFilter=name_filter, maxDepth=depth)
    return r


def _pin_line(p):
    s = p['name']
    if p.get('value'):
        s += '=' + p['value']
    if p.get('connectedPins'):
        s += ' <-> ' + ','.join(f"{_short(_path(c['node']))}#{c['indexId']}" for c in p['connectedPins'])
    return s


async def nodes(graph_path, title='', with_pins=True, limit=40):
    """Compact node list: name, reference and (optionally) one line per pin with value/links.
    Pins are listed as 'in[i] name=value <-> Node#idx'."""
    found = await _call(BT + 'FindNodes', graph=_ref(graph_path), title=title)
    found = found[:limit]
    if not found:
        return []
    infos = await _call(BT + 'GetNodeInfos', nodes=found)
    out = []
    for n in infos:
        item = {'node': _short(_path(n['node'])), 'ref': n.get('reference', '')}
        if with_pins:
            item['in'] = [f"{p['pinId']['indexId']}:{_pin_line(p)}" for p in n.get('inputPins', [])]
            item['out'] = [f"{p['pinId']['indexId']}:{_pin_line(p)}" for p in n.get('outputPins', [])]
        out.append(item)
    return out


async def find_ref(graph_path, query, limit=5):
    """Top node references the graph can create for a query: [(reference, palette name)]."""
    r = await _call(BT + 'FindNodeReferences', graph=_ref(graph_path), query=query)
    return [(m['reference'], m['paletteName']) for m in r[:limit]]


async def referencers(asset_path):
    """Packages that reference asset_path (package or object path). Uses the asset registry
    directly: AssetToolset.GetReferencers rejected valid paths ('Asset or folder does not exist')."""
    import unreal
    pkg = asset_path.split('.', 1)[0]
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    refs = ar.get_referencers(pkg, unreal.AssetRegistryDependencyOptions())
    return sorted(str(r) for r in (refs or []))


async def dsl_grep(bp_path, pattern, before=3, after=8, chars=4000):
    """Only the DSL lines matching regex `pattern`, with context — instead of dumping a whole
    Blueprint's DSL. bp_path: package path (/Game/.../BP_X) or object path."""
    import re
    d = await dsl(bp_path.split('.', 1)[0])
    ls = d.split('\n')
    rx = re.compile(pattern)
    keep = sorted({j for i, l in enumerate(ls) if rx.search(l)
                   for j in range(max(0, i - before), min(len(ls), i + after + 1))})
    out, prev = [], None
    for j in keep:
        if prev is not None and j != prev + 1:
            out.append('  ...')
        out.append(ls[j][:220])
        prev = j
    return '\n'.join(out)[:chars]


PROBLEMS = 'Warning|Error|Failed'


async def log(category='', pattern=PROBLEMS, n=30, chars=300):
    """Last n log lines, filtered by category and regex. Default pattern keeps only
    warnings/errors/failures — pass pattern='' for everything (noisy: texture builds etc.)."""
    return await _call(LOG + 'GetLogEntries', logCategory=category, pattern=pattern,
                       maxEntries=n, maxCharsPerEntry=chars)


async def asc(actor_path):
    """Runtime ASC state of an actor during PIE: tags and active effects (compact)."""
    tags = await _call(GAS + 'GetActiveTags', actor=_ref(actor_path))
    effects = await _call(GAS + 'GetActiveEffects', actor=_ref(actor_path))
    return {'tags': tags,
            'effects': [f"{e['effectName']} x{e['stackCount']} {e['remainingDuration']:.1f}s {e['grantedTags']}"
                        for e in effects]}


# ---------- writing (ask the user before touching project assets) ----------

async def _pin_id(node_path, pin_name, direction):
    info = (await _call(BT + 'GetNodeInfos', nodes=[_ref(node_path)]))[0]
    key = 'inputPins' if direction == 'EGPD_Input' else 'outputPins'
    for p in info[key]:
        if p['name'] == pin_name:
            return p['pinId']
    names = [p['name'] for p in info[key]]
    raise KeyError(f'{_short(node_path)} has no {key[:-4]} pin {pin_name!r}; has {names}')


async def create(graph_path, specs):
    """Create nodes. specs: [(reference, x, y), ...] -> list of full node paths."""
    out = []
    for ref, x, y in specs:
        r = await _call(BT + 'CreateNode', graph=_ref(graph_path), reference=ref, pos={'x': x, 'y': y})
        out.append(_path(r))
    return out


async def connect(links):
    """Wire pins by name. links: [(out_node_path, out_pin, in_node_path, in_pin), ...]."""
    done = []
    for a, ap, b, bp in links:
        o = await _pin_id(a, ap, 'EGPD_Output')
        i = await _pin_id(b, bp, 'EGPD_Input')
        await _call(BT + 'ConnectPins', outputPin=o, inputPin=i)
        done.append(f'{_short(a)}.{ap} -> {_short(b)}.{bp}')
    return done


async def disconnect(links):
    """Break single links, by pin names, same tuples as connect(). Leaves the rest of the graph as is:
    cheaper and safer than a DSL rewrite when only a wire has to go."""
    done = []
    for a, ap, b, bp in links:
        o = await _pin_id(a, ap, 'EGPD_Output')
        i = await _pin_id(b, bp, 'EGPD_Input')
        await _call(BT + 'DisconnectPins', outputPin=o, inputPin=i)
        done.append(f'{_short(a)}.{ap} x {_short(b)}.{bp}')
    return done


async def set_pins(node_path, values):
    """Set input pin defaults by name: {'Class': '/Game/.../BP_X.BP_X_C', 'Radius': '100'}."""
    for name, value in values.items():
        pid = await _pin_id(node_path, name, 'EGPD_Input')
        await _call(BT + 'SetPinValue', pin=pid, value=str(value))
    return list(values)


async def delete(node_paths):
    for n in node_paths:
        await _call(BT + 'DeleteNode', node=_ref(n))
    return len(node_paths)


async def set_props(obj_path, values):
    """Write properties on any object (CDO, actor, component). values: {'a.b[0].c': v};
    use this for EditDefaultsOnly fields that Python set_editor_property refuses."""
    return await _call(OBJ + 'SetProperties', instance=_ref(obj_path), values=json.dumps(values))


def save(asset_path):
    """Save an asset's package to disk. EditorAssetLibrary.save_asset/save_loaded_asset
    return False after an MCP SetProperties write (package not flagged dirty); this works."""
    import unreal
    obj = unreal.load_asset(asset_path)
    return unreal.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False)


async def compile(bp_path):
    """Compile; returns [] when clean, else the error/warning lines."""
    return await _call(BT + 'CompileBlueprint', blueprint=_ref(bp_path))


async def schemas(bp_pkg, node_types, chars=700):
    """DSL Schema of several node types in one go: {type: '(node ...)' or 'ERR ...'}.
    bp_pkg: package path of any Blueprint (Schema needs an assetPath)."""
    out = {}
    for t in node_types:
        try:
            out[t] = str(await _call(DSL + 'Schema', assetPath=bp_pkg, nodeType=t))[:chars]
        except Exception as e:
            out[t] = 'ERR ' + str(e)[:300]
    return out


async def dsl_write(bp_pkg, dsl_file, scope='EventGraph', do_save=True, strict=False):
    """Apply a DSL document from a file (BlueprintDslToolset.Write), compile, and save only
    if the compile is clean. Returns a short dict: write warnings / error text, compile result.
    A failed Write changes nothing. bp_pkg: package path (/Game/.../GA_X).
    Writes upsert: only the events/functions in the text are replaced, the rest is kept.
    A (fn X ...) needs an existing graph X: create it first with add_functions(); write
    functions with scope='' (the whole Blueprint).
    strict=True raises on a refused write or a compile error: use it when a PIE test follows in the same
    script, otherwise the test runs on the old graph."""
    src = open(dsl_file, encoding='utf-8').read()
    try:
        r = await _call(DSL + 'Write', assetPath=bp_pkg, scope=scope, dsl=src)
    except Exception as e:
        if strict:
            raise RuntimeError('dsl_write refused: ' + str(e)[:2500])
        return {'error': str(e)[:2500]}
    name = bp_pkg.rsplit('/', 1)[-1]
    # Write upserts per entry: every untouched event/function yields a 'kept (writes upsert)' warning; drop that noise.
    warns = [w for w in (r.get('warnings') or []) if 'writes upsert' not in w]
    res = {'warnings': warns, 'compile': await compile(bp_pkg + '.' + name)}
    if strict and res['compile']:
        raise RuntimeError('dsl_write compile: ' + str(res['compile'])[:2500])
    if do_save and not res['compile']:
        res['saved'] = save(bp_pkg)
    return res


async def bt_tree(bt_path):
    """Behavior Tree as indented lines, in execution order: node, name, Blackboard key, wait / radius, abort mode;
    [dec] = decorator, [svc] = service. The printed node name + tree path is the object to edit:
    set_props('<bt object path>:BTDecorator_Blackboard_0', {'flowAbortMode': 'Self'}), then save()."""
    import unreal
    B = 'AIModuleToolset.BehaviorTreeToolset.'
    out = []

    async def line(n, d, mark=''):
        p = _path(await _call(B + 'GetNodeInstance', node=n))
        o = unreal.load_object(None, p) if p else None
        s = _short(p)
        for a in ('node_name', 'blackboard_key', 'flow_abort_mode', 'basic_operation', 'wait_time', 'random_deviation',
                  'acceptable_radius', 'ability_tags_ai'):
            try:
                v = o.get_editor_property(a)
            except Exception:
                continue
            s += f" {a}={v.export_text() if hasattr(v, 'export_text') else getattr(v, 'name', v)}"
        out.append('  ' * d + mark + s[:260])

    async def walk(n, d):
        await line(n, d)
        for x in await _call(B + 'GetDecoratorGraphNodes', owner=n):
            await line(x, d, '[dec] ')
        for x in await _call(B + 'GetServiceGraphNodes', owner=n):
            await line(x, d, '[svc] ')
        for x in await _call(B + 'GetChildGraphNodes', parent=n):
            await walk(x, d + 1)

    await walk(await _call(B + 'GetRootGraphNode', behaviorTree=_ref(_obj(bt_path))), 0)
    return '\n'.join(out)


# ---------- loose nodes (skill bp-node-cleanup) ----------

_LOOSE_ROOTS = ('K2Node_FunctionEntry', 'K2Node_FunctionResult', 'K2Node_Tunnel', 'AnimGraphNode_Root',
                'AnimGraphNode_StateResult', 'AnimGraphNode_TransitionResult', 'AnimGraphNode_CustomTransitionResult',
                'AnimGraphNode_SaveCachedPose', 'AnimStateEntryNode', 'AnimStateNode', 'AnimStateTransitionNode',
                'AnimStateConduitNode', 'AnimStateAliasNode')


def _loose_name(n):
    return _short(_path(n['node']))


def _loose_split(infos):
    """Split GetNodeInfos output into live and dead node names.
    Live: every event / function entry / macro tunnel, all nodes reached from them along exec wires, and the pure
    nodes that feed a live node. Everything else never runs. Also returns reads: live nodes whose data input comes
    from an exec node that never runs (a wire lost by mistake, not a remnant)."""
    by = {_loose_name(n): n for n in infos}
    links = lambda p: [_short(_path(c['node'])) for c in p.get('connectedPins') or []]
    ex = lambda n, side: [p for p in n.get(side) or [] if p.get('typeId') == 'Exec']
    comments = {k for k in by if k.startswith('EdGraphNode_Comment')}
    live, todo = set(), []
    for k, n in by.items():
        if k in comments:
            continue
        # an exec output with no exec input = an event of any kind (input action, custom, component, ...)
        # an anim node with inputs and no outputs = a pose/transition result or a cached pose, whatever its name
        if (k.startswith(_LOOSE_ROOTS) or (ex(n, 'outputPins') and not ex(n, 'inputPins'))
                or (k.startswith('AnimGraphNode_') and n.get('inputPins') and not n.get('outputPins'))):
            live.add(k)
            todo.append(k)
    reads = []
    while todo:
        k = todo.pop()
        n = by[k]
        nxt = [x for p in ex(n, 'outputPins') for x in links(p)]
        for p in n.get('inputPins') or []:
            if p.get('typeId') == 'Exec':
                continue
            for x in links(p):
                if x in by and not (ex(by[x], 'inputPins') or ex(by[x], 'outputPins')):
                    nxt.append(x)
                elif x in by:
                    reads.append((k, p['name'], x))
        for x in nxt:
            if x in by and x not in live:
                live.add(x)
                todo.append(x)
    dead = set(by) - live - comments
    return by, live, dead, comments, sorted({r for r in reads if r[2] in dead})


def _loose_print(infos, live):
    """Fingerprint of the live part of a graph: pins, values and wires between live nodes."""
    out = {}
    for n in infos:
        k = _loose_name(n)
        if k in live:
            out[k] = [(side, p['name'], p.get('typeId'), p.get('value'),
                       sorted((_short(_path(c['node'])), c['indexId']) for c in p.get('connectedPins') or []
                              if _short(_path(c['node'])) in live))
                      for side in ('inputPins', 'outputPins') for p in n.get(side) or []]
    return out


def bp_list(root='/Game/', exclude=()):
    """Object paths of every Blueprint under root, sorted. Subclasses are included on purpose: abilities made by the
    GA factory are GameplayAbilityBlueprint assets and a search for the class Blueprint alone misses them. Sync."""
    import unreal
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    found = ar.get_assets_by_class(unreal.TopLevelAssetPath('/Script/Engine', 'Blueprint'), True) or []
    ps = {str(a.package_name) for a in found}
    return sorted(_obj(p) for p in ps if p.startswith(root) and not p.startswith(tuple(exclude) or ('//',)))


def _event_compiled(bp_path, n):
    """True when an event node is really compiled into the class, False for the greyed-out placeholder
    (BeginPlay / Tick / Overlap of a new Blueprint), which costs nothing."""
    import re
    import unreal
    name = re.split(r'[.| ]', n.get('reference') or '')[-1]
    return bool(name) and unreal.find_object(None, f'{bp_path}_C:{name}') is not None


def _loose_label(n):
    d = (n.get('description') or '').split('\n')[0].strip()
    r = (n.get('reference') or '').rsplit('/', 1)[-1]
    vals = [f"{p['name']}={p['value']}" for p in n.get('inputPins') or []
            if p.get('value') and not p.get('connectedPins') and p['name'] not in ('self', 'WorldContextObject')]
    return f"{_loose_name(n)} [{d[:60]} | {r[:60]}]" + (' ' + ', '.join(vals)[:90] if vals else '')


async def _graph_infos(graph_path, chunk=60):
    found = await _call(BT + 'FindNodes', graph=_ref(graph_path), title='')
    infos = []
    for i in range(0, len(found), chunk):
        infos += await _call(BT + 'GetNodeInfos', nodes=found[i:i + chunk])
    return infos


async def loose_nodes(bp_path):
    """Read only. Nodes of a Blueprint that never run, per graph, grouped by wires:
    {graph: {'total', 'dead': [[label, ...] per group], 'reads': [...], 'empty': events with nothing attached,
    'comments': [...] comment boxes, only in graphs that have dead nodes}}. Clean graphs are left out."""
    bp_path = _obj(bp_path)
    res = {}
    for g in await graphs(bp_path):
        infos = await _graph_infos(graph(bp_path, g))
        by, live, dead, comments, reads = _loose_split(infos)
        near = {k: {_short(_path(c['node'])) for s in ('inputPins', 'outputPins') for p in by[k].get(s) or []
                    for c in p.get('connectedPins') or []} for k in by}
        groups, left = [], set(dead)
        while left:
            grp, todo = [], [left.pop()]
            while todo:
                k = todo.pop()
                grp.append(k)
                for x in near[k] & left:
                    left.discard(x)
                    todo.append(x)
            live_near = sorted({x for k in grp for x in near[k] & live})
            groups.append([_loose_label(by[k]) for k in sorted(grp)] + (['-> live: ' + ', '.join(live_near)] if live_near else []))
        empty = [('COMPILED ' if _event_compiled(bp_path, by[k]) else 'placeholder ') + _loose_label(by[k]) for k in sorted(live) if not near[k] and not k.startswith(_LOOSE_ROOTS)]
        item = {'total': len(by)}
        if groups:
            item['dead'] = sorted(groups, key=len, reverse=True)
            if comments:
                item['comments'] = [_loose_label(by[k]) for k in sorted(comments)]
        if reads:
            item['reads'] = reads
        if empty:
            item['empty'] = empty
        if len(item) > 1:
            res[g] = item
    return res


async def uncalled(bp_paths, extra=()):
    """Read only. Custom events and own functions that nothing in bp_paths calls: {bp: [names]}. Candidates only:
    C++, level Blueprints, Sequencer, widget bindings and assets outside bp_paths are not searched.
    A call counts when any node refers to '.Name' or has a pin value / wire using it (timers by name, delegates)."""
    import re
    own, used = {}, {}
    for bp in bp_paths:
        bp = _obj(bp)
        for g in await graphs(bp):
            for n in await _graph_infos(graph(bp, g)):
                k, ref = _loose_name(n), n.get('reference') or ''
                wired_delegate = any(p.get('typeId') != 'Exec' and p.get('connectedPins') for p in n.get('outputPins') or [])
                if k.startswith('K2Node_CustomEvent'):
                    if not wired_delegate:
                        own.setdefault(bp, {})[re.split(r'[.| ]', ref)[-1]] = f'{g}:{k}'
                    continue
                if k.startswith('K2Node_FunctionEntry'):
                    own.setdefault(bp, {})[g] = g
                    continue
                if k.startswith('EdGraphNode_Comment'):
                    continue
                words = [re.split(r'[.| ]', ref)[-1]] + [p.get('value') or '' for p in n.get('inputPins') or []]
                words.append((n.get('description') or '').split('\n')[0])
                for w in words:
                    used.setdefault(w.replace(' ', '').lower(), set()).add((bp, g))
    skip = {'userconstructionscript'} | {e.lower() for e in extra}
    res = {}
    for bp, names in own.items():
        c = [f'{n} ({where})' for n, where in names.items()
             if n.lower() not in skip and not (used.get(n.replace(' ', '').lower(), set()) - {(bp, n)})]
        if c:
            res[bp] = c
    return res


async def clean_loose(bp_path, keep=(), also=(), do_save=False):
    """Delete the nodes loose_nodes() reports as dead, compile, and save only if the live part of every graph is
    unchanged and the compile result is not worse than before. keep: node names (or 'Graph:Node') to leave.
    also: empty compiled events to delete too, only when no parent class implements them (an empty override mutes it).
    For several Blueprints in one script keep do_save=False and save them all at the end.
    Skips graphs with 'reads': a live node takes data from a dead one there, look at it by hand.
    Raises on a mismatch. Node deletions are NOT rolled back by a failed script (seen 2026-12-22): the Blueprint
    stays changed in memory, so don't save it; restore it with EditorLoadingAndSavingUtils.reload_packages."""
    bp_path = _obj(bp_path)
    before_c = await compile(bp_path)
    before, gone, skipped = {}, {}, []
    # read everything first: deleting a collapsed node takes its inner graph with it
    scan = [(g, await _graph_infos(graph(bp_path, g))) for g in await graphs(bp_path)]
    inside = []
    for g, infos in sorted(scan, key=lambda x: x[0].count('.')):
        if g.startswith(tuple(inside) or ('//',)):
            continue
        by, live, dead, _, reads = _loose_split(infos)
        extra = {k for k in live if k in also or f'{g}:{k}' in also}
        linked = [k for k in extra if any(p.get('connectedPins') for s in ('inputPins', 'outputPins') for p in by[k].get(s) or [])]
        if linked:
            raise RuntimeError(f'{bp_path}:{g}: not empty: {linked}')
        live, dead = live - extra, dead | extra
        names = [k for k in sorted(dead) if k not in keep and f'{g}:{k}' not in keep]
        if not names:
            continue
        if reads:
            skipped.append(g)
            continue
        before[g] = (live, _loose_print(infos, live))
        inside += [f'{g}.{k}.' for k in names if k.startswith('K2Node_Composite')]
        await delete([_path(by[k]['node']) for k in names])
        gone[g] = len(names)
    if not gone:
        return {'deleted': {}, 'skipped': skipped}
    after_c = await compile(bp_path)
    if len(after_c or []) > len(before_c or []):
        raise RuntimeError(f'{bp_path}: compile got worse: {str(after_c)[:1500]}')
    for g, (live, old) in before.items():
        new = _loose_print(await _graph_infos(graph(bp_path, g)), live)
        diff = [k for k in old if old[k] != new.get(k)]
        if diff:
            raise RuntimeError(f'{bp_path}:{g}: live nodes changed: {diff[:10]}')
    res = {'deleted': gone, 'compile': after_c}
    if skipped:
        res['skipped'] = skipped
    if do_save:
        res['saved'] = save(bp_path)
    return res


# ---------- sync helpers (no MCP round trip; plain unreal Python API) ----------

def cdo_obj(bp_path):
    """The Python CDO object of a Blueprint (package or object path), no MCP round trip.
    Use instead of EditorAssetLibrary.load_blueprint_class, which returned None for a character BP."""
    import unreal
    return unreal.get_default_object(unreal.load_asset(_obj(bp_path).split('.')[0]).generated_class())


def find(name, cls=''):
    """Package paths of assets named `name` under /Game (optionally only class `cls`,
    e.g. 'NiagaraSystem', 'Material', 'Blueprint')."""
    import unreal
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    f = unreal.ARFilter(package_paths=['/Game'], recursive_paths=True)
    out = []
    for a in ar.get_assets(f):
        if str(a.asset_name) == name and (not cls or str(a.asset_class_path.asset_name) == cls):
            out.append(str(a.package_name))
    return out


def _expr_desc(m, x, depth):
    import unreal
    if x is None:
        return None
    r = type(x).__name__.replace('MaterialExpression', '')
    for prop in ('r', 'g', 'b', 'a', 'constant', 'parameter_name', 'const_a', 'const_b',
                 'const_exponent', 'texture', 'input_name', 'material_function'):
        try:
            v = x.get_editor_property(prop)
        except Exception:
            continue
        if v is not None and str(v) not in ('', 'None'):
            r += f" {prop}={(v.get_name() if hasattr(v, 'get_name') else str(v))[:40]}"
    if depth > 0:
        kids = unreal.MaterialEditingLibrary.get_inputs_for_material_expression(m, x)
        names = [str(n) for n in unreal.MaterialEditingLibrary.get_material_expression_input_names(x)]
        if kids:
            parts = [f"{names[i] if i < len(names) else i}:{_expr_desc(m, k, depth - 1)}"
                     for i, k in enumerate(kids) if k is not None]
            r += ' <- [' + ' | '.join(parts) + ']'
    return r


def mat_diagnose(path, depth=3):
    """Why a material fails to compile, in one call: failing nodes with their input
    tree (named pins, unconnected pins skipped), landscape layer lists, blend mode,
    and the latest compile result. path: package path, e.g. '/Game/.../M_X'."""
    import unreal
    mel = unreal.MaterialEditingLibrary
    m = unreal.load_asset(path)
    mel.recompile_material(m)
    bad = mel.get_material_error_expressions(m) or []
    out = {'blend': str(m.get_editor_property('blend_mode')).split('.')[-1].split(':')[0],
           'n_expr': mel.get_num_material_expressions(m),
           'errors': [_expr_desc(m, e, depth) for e in bad]}
    layers = [[str(L.get_editor_property('layer_name')) for L in e.get_editor_property('layers')]
              for e in bad if type(e).__name__.startswith('MaterialExpressionLandscapeLayer')]
    if layers:
        out['landscape_layers'] = layers
    return out


def live_fx(only_active=True):
    """PIE runtime: every Niagara/Cascade/decal component in the play world as
    'Actor/Component: Asset attach=Parent' — check this FIRST for visual bugs at runtime."""
    import unreal
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    if not w:
        return 'not in PIE'
    out = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor):
        for c in a.get_components_by_class(unreal.NiagaraComponent):
            if only_active and not c.is_active():
                continue
            asset = c.get_asset()
            par = c.get_attach_parent()
            out.append(f"{a.get_name()}/{c.get_name()}: {asset.get_name() if asset else None}"
                       f" attach={par.get_name() if par else '-'}")
        for c in a.get_components_by_class(unreal.ParticleSystemComponent):
            if only_active and not c.is_active():
                continue
            t = c.get_editor_property('template')
            out.append(f"{a.get_name()}/{c.get_name()}: CASCADE {t.get_name() if t else None}")
        for c in a.get_components_by_class(unreal.DecalComponent):
            dm = c.get_decal_material()
            out.append(f"{a.get_name()}/{c.get_name()}: DECAL {dm.get_name() if dm else None}")
    return out


ROOT_CHILDREN = ('pelvis', 'ik_foot_root', 'ik_hand_root', 'interaction', 'center_of_mass')


def strip_root_rotation(src_path, new_name, montage=True):
    """Copy an AnimSequence and keep only the root bone's translation (rotation -> identity),
    baking the old root rotation into the root's children so the pose is unchanged.
    Use for Mixamo->Manny retargets whose root bone tumbles with the body: root motion
    then turns the character and sends the motion sideways (seen on a dash roll, 2026-12-14).
    src_path: package path of the sequence. Saves the copy (+ a montage when montage=True).
    Returns {'seq', 'montage', 'max_pos_err_cm'}. Sync, no MCP round trip."""
    import unreal
    L = unreal.AnimationLibrary
    folder = src_path.rsplit('/', 1)[0]
    src = unreal.load_asset(src_path)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    # EditorAssetLibrary.duplicate_asset silently fails here; AssetTools works
    dst = unreal.load_asset(f'{folder}/{new_name}.{new_name}') or tools.duplicate_asset(new_name, folder, src)
    tracks = set(str(x) for x in L.get_animation_track_names(dst))
    kids = [b for b in ROOT_CHILDREN if b in tracks]
    V = lambda v: unreal.Vector3f(v.x, v.y, v.z)
    Q = lambda q: unreal.Quat4f(q.x, q.y, q.z, q.w)
    keys = {b: ([], [], []) for b in ['root'] + kids}
    for f in range(L.get_num_keys(src)):
        r = L.get_bone_pose_for_frame(src, 'root', f, False)
        rinv = unreal.Transform(r.translation, unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)).inverse()
        keys['root'][0].append(V(r.translation))
        keys['root'][1].append(Q(unreal.Quat(0, 0, 0, 1)))
        keys['root'][2].append(V(unreal.Vector(1, 1, 1)))
        for b in kids:
            nl = (L.get_bone_pose_for_frame(src, b, f, False) * r) * rinv  # component space -> under new root
            keys[b][0].append(V(nl.translation)); keys[b][1].append(Q(nl.rotation)); keys[b][2].append(V(nl.scale3d))
    ctrl = dst.controller
    ctrl.open_bracket('Strip root rotation')
    for b, (p, q, s) in keys.items():
        ctrl.set_bone_track_keys(b, p, q, s)
    ctrl.close_bracket()
    err = 0.0
    for i in range(5):
        t = dst.get_play_length() * i / 4.0 * 0.999
        o = L.get_bone_pose_for_time(src, 'pelvis', t, False) * L.get_bone_pose_for_time(src, 'root', t, False)
        n = L.get_bone_pose_for_time(dst, 'pelvis', t, False) * L.get_bone_pose_for_time(dst, 'root', t, False)
        err = max(err, (o.translation - n.translation).length())
    save(dst.get_path_name())
    out = {'seq': dst.get_path_name(), 'montage': None, 'max_pos_err_cm': round(err, 2)}
    if montage:
        f = unreal.AnimMontageFactory()
        f.set_editor_property('source_animation', dst)
        m = tools.create_asset(new_name + '_Montage', folder, unreal.AnimMontage, f)
        save(m.get_path_name())
        out['montage'] = m.get_path_name()
    return out


async def add_vars(bp_obj, specs):
    """Add member variables. specs: [(name, type_name, default_str_or_'', instance_editable), ...]
    type_name worded like the editor: 'Float', 'Boolean', 'Vector', 'Rotator',
    'Array of Actor Object Reference'. bp_obj = object path '/Game/.../GA_X.GA_X'.
    Returns {name: 'ok' | error text}. Compile afterwards (dsl_write does)."""
    out = {}
    for name, type_name, default, editable in specs:
        try:
            opts = {'defaultValue': str(default)} if default not in ('', None) else {}  # None -> no default (object refs reject 'None')
            await _call(BT + 'AddVariable', blueprint=bp_obj, variableName=name, typeName=type_name, options=opts)
            if editable:
                await _call(BT + 'SetVariableInstanceEditable', blueprint=bp_obj, variableName=name, bInstanceEditable=True)
            out[name] = 'ok'
        except Exception as e:
            out[name] = str(e)[:150]
    return out


def add_functions(bp_path, names):
    """Create empty function graphs (needed before dsl_write of (fn ...)); skips existing.
    bp_path: package path. Compiles; returns the names created."""
    import unreal
    bp = unreal.load_asset(bp_path)
    made = []
    for n in names:
        if unreal.BlueprintEditorLibrary.find_graph(bp, n) is None:
            unreal.BlueprintEditorLibrary.add_function_graph(bp, n)
            made.append(n)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    return made


async def exec_links(bp_obj, ref_parts, graph_name='EventGraph'):
    """Exec wiring of nodes whose ref contains any of ref_parts:
    [(node, ref, [exec-in links], [then/On* out links])]. Use after a DSL write to check
    that latent-node handlers and 'then' went where intended."""
    ns = await nodes(graph(bp_obj, graph_name), limit=1000)
    res = []
    for n in ns:
        if any(p in n['ref'] for p in ref_parts):
            ins = [p for p in n['in'] if p.startswith('0:')]
            outs = [p for p in n['out'] if '<->' in p and ('then' in p or ':On' in p or 'else' in p)]
            res.append((n['node'], n['ref'], ins, outs))
    return res


# ---------- animation pipeline (retarget -> montage -> melee window) ----------

ARM_CHAIN = {
    'r': ['hand_r', 'lowerarm_r', 'upperarm_r', 'clavicle_r'],
    'l': ['hand_l', 'lowerarm_l', 'upperarm_l', 'clavicle_l'],
}
SPINE_CHAIN = ['spine_05', 'spine_04', 'spine_03', 'spine_02', 'spine_01', 'pelvis']


def bone_cs(seq, bone_chain, t):
    """Component-space location of the first bone in bone_chain (child -> ... -> pelvis/root),
    skipping bones the sequence's skeleton lacks (UE4 has no spine_04/05). Sync."""
    import unreal
    L = unreal.AnimationLibrary
    tracks = set(str(x) for x in L.get_animation_track_names(seq))
    x = None
    for b in bone_chain + ['root']:
        if b not in tracks:
            continue
        p = L.get_bone_pose_for_time(seq, b, t, False)
        x = p if x is None else x * p
    return x.translation


def swing_window(seq_path, side='r', steps=60, frac=0.5, pad=0.03):
    """Swing window of an attack: (start, duration, peak_t, peak_speed_cm_s) where the hand
    moves faster than frac * peak speed around the fastest moment (component space, root
    motion excluded). Use to place a melee trace notify. Sync."""
    import unreal
    seq = unreal.load_asset(seq_path)
    L = seq.get_play_length()
    chain = ARM_CHAIN[side] + SPINE_CHAIN
    dt = L / steps
    pts = [bone_cs(seq, chain, min(i * dt, L - 1e-4)) for i in range(steps + 1)]
    sp = [(pts[i + 1] - pts[i]).length() / dt for i in range(steps)]
    k = max(range(steps), key=lambda i: sp[i])
    a = k
    while a > 0 and sp[a - 1] > frac * sp[k]:
        a -= 1
    b = k
    while b < steps - 1 and sp[b + 1] > frac * sp[k]:
        b += 1
    start = max(0.0, a * dt - pad)
    end = min(L, (b + 1) * dt + pad)
    return round(start, 3), round(end - start, 3), round((k + 0.5) * dt, 3), round(sp[k])


def retarget(seq_paths, src_mesh, dst_mesh, rtg, dest_folder, prefix='', suffix=''):
    """Batch-retarget sequences with an IK Retargeter and move the copies to dest_folder.
    Returns the new package paths (same order). Sync."""
    import unreal
    assets = [unreal.EditorAssetLibrary.find_asset_data(p) for p in seq_paths]
    # 5.9 signature has target_path; positional args shift between versions, so use keywords
    out = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        assets_to_retarget=assets, source_mesh=unreal.load_asset(src_mesh),
        target_mesh=unreal.load_asset(dst_mesh), ik_retarget_asset=unreal.load_asset(rtg),
        search='', replace='', prefix=prefix, suffix=suffix, target_path=dest_folder)
    res = []
    for ad in out:
        p = str(ad.package_name)
        if not isinstance(unreal.load_asset(p), unreal.AnimSequence):
            continue
        name = p.rsplit('/', 1)[-1]
        dst = f'{dest_folder}/{name}'
        if p != dst:
            unreal.EditorAssetLibrary.rename_asset(p, dst)
        res.append(dst)
    return res


def make_montage(seq_path, name=None, folder=None):
    """Montage from a sequence (DefaultSlot), saved next to it unless folder is given. Sync."""
    import unreal
    seq = unreal.load_asset(seq_path)
    folder = folder or seq_path.rsplit('/', 1)[0]
    name = name or seq_path.rsplit('/', 1)[-1].replace('_Seq', '') + '_Montage'
    path = f'{folder}/{name}'
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return path
    f = unreal.AnimMontageFactory()
    f.set_editor_property('source_animation', seq)
    unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.AnimMontage, f)
    save(path)
    return path


async def add_melee_trace(anim_path, start, duration, tag=None, track='MeleeTrace'):
    """Add the project's melee trace notify state (TRACE_NOTIFY, tag TRACE_TAG) to a montage/sequence and save.
    Raises a clear error, changing nothing, if the project has no such notify.
    Re-running adds another one; check first. Returns the notify object path."""
    import unreal
    if TRACE_NOTIFY.startswith('/'):
        bp = unreal.load_asset(TRACE_NOTIFY)
        cls = bp.generated_class() if bp else None
    else:
        cls = getattr(unreal, TRACE_NOTIFY, None)
    if cls is None:
        raise RuntimeError(f'add_melee_trace: no notify state {TRACE_NOTIFY!r} in this project. '
                           'Set TRACE_NOTIFY at the top of claude_bp.py, or use add_notify_state() with your own class.')
    L = unreal.AnimationLibrary
    a = unreal.load_asset(anim_path)
    if track not in [str(t) for t in L.get_animation_notify_track_names(a)]:
        L.add_animation_notify_track(a, track)
    ns = L.add_animation_notify_state_event(a, track, start, duration, cls)
    if TRACE_TAG_PROPERTY:
        await set_props(ns.get_path_name(), {TRACE_TAG_PROPERTY: {'tagName': tag or TRACE_TAG}})
    save(anim_path)
    return ns.get_path_name()


def copy_notify(src_anim, dst_anim, notify_name, time, track='Notifies', props=()):
    """Copy an object notify (e.g. 'AN_Charge_C') from src_anim to dst_anim at `time`: creates a
    notify of the same class and copies the listed editor props (e.g. ('event_tag',)). Skips if the
    track already has a notify of that class. Saves dst. Returns True if added. Sync.
    AnimationLibrary.add_animation_notify_event_from_source returns OK but adds nothing (5.9) —
    don't use it. Named skeleton notifies (no object) can't be copied at all."""
    import unreal
    L = unreal.AnimationLibrary
    src, dst = unreal.load_asset(src_anim), unreal.load_asset(dst_anim)
    ev = [e for e in L.get_animation_notify_events(src) if str(e.get_editor_property('notify_name')) == notify_name]
    if not ev or not ev[0].get_editor_property('notify'):
        raise ValueError(f'{notify_name}: no object notify in {src_anim}')
    sn = ev[0].get_editor_property('notify')
    if track not in [str(t) for t in L.get_animation_notify_track_names(dst)]:
        L.add_animation_notify_track(dst, track)
    for e in L.get_animation_notify_events_for_track(dst, track):
        n = e.get_editor_property('notify')
        if n and n.get_class() == sn.get_class():
            return False
    n = L.add_animation_notify_event(dst, track, time, sn.get_class())
    for p in props:
        n.set_editor_property(p, sn.get_editor_property(p))
    save(dst_anim)
    return True


def add_notify_state(anim_path, state_class, start, duration, track='Notifies'):
    """Add a notify state (native class like unreal.AnimNotifyState_Trail, or a Blueprint
    notify state given by package path, e.g. '/Game/.../ANS_WeaponTrail') and save. Skips if the
    track already holds a notify of that class. Returns the notify object. Sync.
    Named skeleton notifies (StartKnifeAttack-style, no notify object) can't be created from
    Python — make a Blueprint notify state that does the same job instead."""
    import unreal
    L = unreal.AnimationLibrary
    a = unreal.load_asset(anim_path)
    cls = unreal.load_asset(state_class).generated_class() if isinstance(state_class, str) else state_class
    if track not in [str(t) for t in L.get_animation_notify_track_names(a)]:
        L.add_animation_notify_track(a, track)
    for e in L.get_animation_notify_events_for_track(a, track):
        ns = e.get_editor_property('notify_state_class')
        if ns and ns.get_class() == cls:
            return ns
    ns = L.add_animation_notify_state_event(a, track, start, duration, cls)
    save(anim_path)
    return ns


def watch_montages(seconds=40, cls_name=None, tags=(), blocked=()):
    """Sync. Start a PIE monitor: for `seconds`, log '[MonWatch] t=<s> <actor> <montage|->'
    each time a character's active montage changes (LogPython). Start it, let the user play,
    then read with log(pattern='MonWatch', n=200). Works if started before or during PIE.
    Also logs, on change, the ASC's active effect count, attribute values and the counts of
    `tags` (e.g. ('Character.State.Stunned',)) -- the ASC is readable from Python in 5.9.
    `blocked`: ability tags to test with are_ability_tags_blocked -- an ability that blocks its
    own tag (BlockAbilitiesWithTag) shows 'blk:<tag>' exactly while it is active.
    `cls_name`: part of the class name to watch, CHARACTER_CLASS by default."""
    import builtins, time, unreal
    cls_name = CHARACTER_CLASS if cls_name is None else cls_name
    old = getattr(builtins, '_claude_mon_watch', None)
    if old:
        unreal.unregister_slate_post_tick_callback(old)
    t0 = time.time()
    last = {}
    tag_objs = []
    for tg in tags:
        o = unreal.GameplayTag()
        o.import_text(f'(TagName="{tg}")')
        tag_objs.append((tg, o))
    blk_objs = []
    for tg in blocked:
        c = unreal.GameplayTagContainer()
        c.import_text(f'(GameplayTags=((TagName="{tg}")))')
        blk_objs.append((tg, c))

    def tick(dt):
        t = time.time() - t0
        if t > seconds:
            unreal.unregister_slate_post_tick_callback(builtins._claude_mon_watch)
            builtins._claude_mon_watch = None
            unreal.log('[MonWatch] stopped')
            return
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Character):
            if cls_name not in a.get_class().get_name():
                continue
            ai = a.mesh.get_anim_instance()
            m = ai.get_current_active_montage() if ai else None
            name = m.get_name() if m else '-'
            asc = a.get_component_by_class(unreal.AbilitySystemComponent)
            if asc:
                extra = [f'fx={len(asc.get_active_effects(unreal.GameplayEffectQuery()))}']
                for at in asc.get_all_attributes():
                    v = asc.get_gameplay_attribute_value(at)
                    v = v[0] if isinstance(v, tuple) else v
                    extra.append(f'{at.export_text().split(".")[-1].rstrip(")")}={v:.0f}')
                for tg, c in blk_objs:
                    if asc.are_ability_tags_blocked(c):
                        extra.append(f'blk:{tg.split(".")[-1]}')
                for tg, obj in tag_objs:
                    n = asc.get_gameplay_tag_count(obj)
                    if n:
                        extra.append(f'{tg.split(".")[-1]}={n}')
                name += ' ' + ' '.join(extra)
            if last.get(a.get_name()) != name:
                last[a.get_name()] = name
                unreal.log(f'[MonWatch] t={t:.2f} {a.get_name()} {name}')

    builtins._claude_mon_watch = unreal.register_slate_post_tick_callback(tick)
    return f'watching {seconds}s'


def pie_test(seconds=22, watch=True, **watch_kw):
    """Sync. One-call PIE run: optional watch_montages(seconds+2, **watch_kw), start PIE, stop it
    after `seconds` (slate tick callback), and log '[PieTest] start' first so pie_log() can cut
    the log there. Then wait (Bash `sleep` in background, ~seconds+8) and call pie_log().
    Keep the editor in front: an unfocused editor runs PIE at ~3 fps."""
    import builtins, time, unreal
    unreal.log('[PieTest] start')
    if watch:
        watch_montages(seconds + 2, **watch_kw)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.editor_request_begin_play()
    t0 = time.time()

    def stop(dt):
        if time.time() - t0 > seconds:
            unreal.unregister_slate_post_tick_callback(builtins._claude_pie_stop)
            les.editor_request_end_play()
            unreal.log('[PieTest] end')
    builtins._claude_pie_stop = unreal.register_slate_post_tick_callback(stop)
    return f'PIE {seconds}s'


async def pie_log(pattern=None, n=300, last=60):
    """Log lines since the last '[PieTest] start', matching `pattern` (PIE_LOG_PATTERN by default),
    shortened (no date, no category prefix, no CHARACTER_CLASS prefix). Returns at most `last` lines."""
    import re
    ls = await log(pattern=r'\[PieTest\] start|' + (pattern or PIE_LOG_PATTERN), n=n, chars=240)
    idx = max([i for i, l in enumerate(ls) if '[PieTest] start' in l] or [0])
    out = []
    for l in ls[idx + 1:]:
        l = re.sub(r'^\[\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.(\d\d:\d{3})\]\[\s*\d+\]', r'\1 ', l)
        l = re.sub(r'Log\w+: (Warning: |Display: )?', '', l)
        if CHARACTER_CLASS:
            l = l.replace(CHARACTER_CLASS + '_', '')
        out.append(l[:160])
    return out[-last:]


async def ge_summary(ge_paths):
    """Duration, modifiers and granted tags of GameplayEffects, one short dict per effect.
    ge_paths: package paths. Granted tags live on the TargetTags component, not on the GE CDO."""
    import json, re
    out = {}
    for p in ge_paths:
        n = p.rsplit('/', 1)[-1]
        o = cdo_obj(p)
        num = r'ScalableFloatMagnitude=\(Value=([\d.\-]+)'
        mods = []
        for m in o.get_editor_property('modifiers'):
            t = m.export_text()
            mods.append((re.findall(r'AttributeName="([^"]+)"', t)[:1], re.findall(num, t)[:1]))
        comps = json.dumps(await cdo(f'{p}.{n}', ['gEComponents']), default=str)
        tags = set()
        for c in re.findall(r'"refPath": "([^"]+)"', comps):
            try:
                v = json.dumps(await props_of(c, ['inheritableGrantedTagsContainer.combinedTags']), default=str)
            except Exception:
                continue  # component without granted tags
            tags |= set(re.findall(r'"tagName": "([^"]+)"', v))
        # combinedTags also lists parent tags; keep the leaves
        leaves = sorted(t for t in tags if not any(x.startswith(t + '.') for x in tags))
        out[n] = {'policy': str(o.get_editor_property('duration_policy')).split('.')[-1].split(':')[0],
                  'dur': re.findall(num, o.get_editor_property('duration_magnitude').export_text())[:1],
                  'mods': mods, 'grants': leaves}
    return out


def attack_stats(seq_path, steps=24):
    """One line of facts for judging an attack animation: length, swing window, horizontal root
    travel (cm) at the end, min-max distance between the hands. Sync."""
    import unreal
    L = unreal.AnimationLibrary
    s = unreal.load_asset(seq_path)
    T = s.get_play_length()
    ts = [min(i * T / steps, T - 1e-3) for i in range(steps + 1)]
    d = L.get_bone_pose_for_time(s, 'root', ts[-1], False).translation - \
        L.get_bone_pose_for_time(s, 'root', 0.0, False).translation
    hd = [(bone_cs(s, ARM_CHAIN['r'] + SPINE_CHAIN, t) - bone_cs(s, ARM_CHAIN['l'] + SPINE_CHAIN, t)).length() for t in ts]
    return {'len': round(T, 2), 'swing': swing_window(seq_path), 'travel': round((d.x ** 2 + d.y ** 2) ** 0.5),
            'hands': f'{min(hd):.0f}-{max(hd):.0f}'}


def delete_folder(folder, max_assets=200, batch=25):
    """Delete a content folder asset by asset. EditorAssetLibrary.delete_directory is all or nothing:
    one unloadable asset (e.g. a legacy Rig 'Paragon_Proto_Retarget') makes it delete nothing.
    Refuses if anything outside the folder references it. Unloadable assets are returned in 'left';
    the editor may lock their files, so remove those on disk after the editor is closed.
    Deleting loads every asset. Loading a whole 1600-asset Paragon pack at once ended with the editor
    gone (2026-12-15), so folders over max_assets are refused: check the references here, close the
    editor and delete on disk (git rm). Smaller folders go in batches with GC in between. Sync."""
    import unreal
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                include_hard_package_references=True)
    assets = ar.get_assets_by_path(folder, recursive=True)
    ext = {str(r) for a in assets for r in (ar.get_referencers(a.package_name, opt) or [])
           if not str(r).startswith(folder + '/')}
    if ext:
        return {'refused': sorted(ext)[:20]}
    if len(assets) > max_assets:
        return {'refused': f'{len(assets)} assets, no outside references: close the editor and delete on disk'}
    ok, n = True, 0
    for i in range(0, len(assets), batch):
        objs = [o for o in (a.get_asset() for a in assets[i:i + batch]) if o]
        n += len(objs)
        ok = (unreal.EditorAssetLibrary.delete_loaded_assets(objs) if objs else True) and ok
        objs = None
        unreal.SystemLibrary.collect_garbage()
    left = [str(a.package_name) for a in ar.get_assets_by_path(folder, recursive=True)]
    return {'deleted': ok, 'count': n, 'left_n': len(left), 'left': left[:10]}


# ---------- scripted PIE tests and input mappings ----------


class ProbeCtx:
    """What pie_probe() hands to its callbacks: t (seconds since the pawn appeared), world, pawn, pc,
    asc (the pawn's AbilitySystemComponent or None), data (free dict kept for the whole run)."""

    def press(self, action, x=1.0, y=0.0):
        """Inject one frame of an Enhanced Input action; call it every frame (each=) to hold a stick."""
        import unreal
        subs = [o for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem)
                if 'Default__' not in o.get_name()]
        path = action if action.startswith('/') else INPUT_ACTIONS + action
        subs[-1].inject_input_vector_for_action(unreal.load_asset(path), unreal.Vector(x, y, 0), [], [])

    def tags(self, name, actor=None):
        """Count of a gameplay tag on the pawn (or another actor)."""
        import unreal
        a = (actor or self.pawn).get_component_by_class(unreal.AbilitySystemComponent)
        tag = unreal.GameplayTag()
        tag.import_text(f'(TagName="{name}")')
        return a.get_gameplay_tag_count(tag)

    def apply_ge(self, ge_path, actor=None, level=1.0):
        """Apply a GameplayEffect by package path (no hit or input needed)."""
        import unreal
        a = (actor or self.pawn).get_component_by_class(unreal.AbilitySystemComponent)
        cls = unreal.load_class(None, f'{ge_path}.{ge_path.rsplit("/", 1)[-1]}_C')
        a.apply_gameplay_effect_to_self(cls, level, a.make_effect_context())

    def others(self, part=''):
        """Other characters, nearest first; `part` filters by class name."""
        import unreal
        cs = unreal.GameplayStatics.get_all_actors_of_class(self.world, unreal.Character)
        return sorted([c for c in cs if c != self.pawn and part in c.get_class().get_name()],
                      key=lambda c: c.get_distance_to(self.pawn))

    def attr(self, name, actor=None):
        """Current value of the first GAS attribute whose name contains `name` ('Health')."""
        import unreal
        asc = (actor or self.pawn).get_component_by_class(unreal.AbilitySystemComponent)
        for at in asc.get_all_attributes():
            if name in at.export_text():
                v = asc.get_gameplay_attribute_value(at)
                return v[0] if isinstance(v, tuple) else v

    def montage(self, actor=None):
        """'MontageName@position' of the actor's active montage, or '-'."""
        ai = (actor or self.pawn).mesh.get_anim_instance()
        m = ai.get_current_active_montage() if ai else None
        return f'{m.get_name()}@{ai.montage_get_position(m):.2f}' if m else '-'

    def remove(self, part=''):
        """Destroy the other characters (class name contains `part`) with their controllers and
        attached weapons, so they don't interfere. Only the play world is touched."""
        gone = self.others(part)
        for x in gone:
            k = x.get_controller()
            for w in x.get_attached_actors():
                w.destroy_actor()
            x.destroy_actor()
            if k:
                k.destroy_actor()
        return len(gone)

    def dist(self, actor):
        """Horizontal distance between the pawn's and the actor's centres (cm)."""
        import math
        a, b = self.pawn.get_actor_location(), actor.get_actor_location()
        return math.hypot(a.x - b.x, a.y - b.y)

    def over(self, actor, up=450.0, off=10.0):
        """Put the player `up` cm above an actor, `off` cm to its side (landing and air-attack tests)."""
        import unreal
        q = actor.get_actor_location()
        self.pawn.set_actor_location(unreal.Vector(q.x, q.y + off, q.z + up), False, True)

    def state(self, actor):
        """One log line about the player relative to an actor: height, distance, velocity, movement mode, montage."""
        p, v = self.pawn, self.pawn.get_velocity()
        dz = p.get_actor_location().z - actor.get_actor_location().z
        mode = str(p.character_movement.movement_mode).split('.')[-1].split(':')[0].strip('<> ')
        return f'dz={dz:.0f} dist={self.dist(actor):.0f} v=({v.x:.0f},{v.y:.0f},{v.z:.0f}) {mode} {self.montage()}'

    def summon(self, cls):
        """Spawn a class ('/Game/.../BP_X.BP_X_C'); find it with others('BP_X') in the next step."""
        import unreal
        unreal.SystemLibrary.execute_console_command(self.world, 'summon ' + cls, self.pc)

    def place(self, actor, dist=250.0, up=25.0, ai=None):
        """Put an actor `dist` cm in front of the pawn, facing it. ai=False removes its controller
        (passive target), ai=True gives it one if missing, None leaves it."""
        import math, unreal
        f, p = self.pawn.get_actor_forward_vector(), self.pawn.get_actor_location()
        actor.set_actor_location(unreal.Vector(p.x + f.x * dist, p.y + f.y * dist, p.z + up), False, True)
        actor.set_actor_rotation(unreal.Rotator(0, 0, math.degrees(math.atan2(-f.y, -f.x))), True)
        k = actor.get_controller()
        if ai is False and k:
            k.destroy_actor()
        elif ai and not k:
            actor.spawn_default_controller()

    def face(self, actor, side=0.0, pitch=-10.0):
        """Turn the camera to an actor; side=80 looks at the pair from the side (good for shots)."""
        import unreal
        yaw = unreal.MathLibrary.find_look_at_rotation(
            self.pawn.get_actor_location(), actor.get_actor_location()).yaw
        self.pc.set_control_rotation(unreal.Rotator(0, pitch, yaw + side))

    def shot(self, path):
        """1280x720 screenshot to an absolute .png path (written a moment later)."""
        import unreal
        unreal.SystemLibrary.execute_console_command(self.world, f'HighResShot 1280x720 filename="{path}"')


def pie_probe(seconds, steps=(), sample=None, every=0.5, each=None):
    """Sync. Scripted PIE test in one call: starts PIE, runs steps=[(time, fn(ctx)), ...] once each,
    logs sample(ctx) every `every` seconds, calls each(ctx) every frame, stops PIE after `seconds`.
    A step's returned string is logged. Lines: '[PieTest] start', '[Probe] ...', '[Probe] end'.
    Does nothing if PIE already runs (the user is playing); aborts without stopping PIE if the
    play session is replaced mid-run, so results never mix two sessions.
    An unfocused editor runs ~3 fps: fine for tags/state/speeds, useless for hits and animation."""
    import builtins, time, traceback, unreal
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if les.is_in_play_in_editor():
        return 'PIE is running, probe not started'
    c = ProbeCtx()
    c.data, c.world, c.t = {}, None, 0.0
    s = {'t0': time.time(), 'g0': 0, 'done': set(), 'next': 0, 'frames': 0, 'errs': 0}

    def say(m):
        unreal.log(f'[Probe] {m}')

    def finish(msg, stop=True):
        unreal.unregister_slate_post_tick_callback(builtins._claude_probe)
        if stop:
            les.editor_request_end_play()
        say('end ' + msg)

    def guard(fn):
        try:
            return fn(c)
        except Exception:
            s['errs'] += 1
            if s['errs'] <= 4:
                say('ERR ' + traceback.format_exc()[-400:].replace('\n', ' / '))

    def tick(dt):
        w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if c.world is not None and w != c.world:
            return finish('ABORT: play session changed', stop=False)
        if time.time() - s['t0'] > seconds + 45:
            return finish('timeout')
        pawn = unreal.GameplayStatics.get_player_character(w, 0) if w else None
        if not pawn:
            return
        if c.world is None:
            c.world, s['g0'] = w, time.time()
        c.pawn, c.pc = pawn, unreal.GameplayStatics.get_player_controller(w, 0)
        c.asc = pawn.get_component_by_class(unreal.AbilitySystemComponent)
        c.t = time.time() - s['g0']
        s['frames'] += 1
        if each:
            guard(each)
        for i, (at, fn) in enumerate(steps):
            if c.t >= at and i not in s['done']:
                s['done'].add(i)
                r = guard(fn)
                say(f't={c.t:.2f} >> step {i}' + (f': {r}' if r is not None else ''))
        if sample and c.t >= s['next']:
            s['next'] = c.t + every
            r = guard(sample)
            if r is not None:
                say(f't={c.t:.2f} {r}')
        if c.t > seconds:
            finish(f'fps={s["frames"] / c.t:.0f} errors={s["errs"]}')

    unreal.log('[PieTest] start')
    les.editor_request_begin_play()
    builtins._claude_probe = unreal.register_slate_post_tick_callback(tick)
    return f'probe started, {seconds}s'


def imc_keys(imc_path, part=''):
    """Sync. [(action, key)] of an InputMappingContext; `part` filters by key name ('Gamepad')."""
    import unreal
    ms = unreal.load_asset(imc_path).get_editor_property('default_key_mappings').mappings
    out = [(m.action.get_name() if m.action else None, str(m.key.export_text())) for m in ms]
    return [x for x in out if part in x[1]]


def map_keys(rows):
    """Sync. Add key mappings: rows = [(imc package path, 'IA_X' or path, 'Gamepad_LeftShoulder'), ...].
    Skips invalid keys and keys already used in any of the given contexts, then saves.
    Returns {key: 'ok' | reason}."""
    import unreal
    imcs = sorted({r[0] for r in rows})
    used = {k: a for i in imcs for a, k in imc_keys(i)}
    out, dirty = {}, set()
    for imc, action, name in rows:
        key = unreal.Key()
        key.import_text(name)
        act = unreal.load_asset(action if action.startswith('/') else INPUT_ACTIONS + action)
        if name in used:
            out[name] = f'already used by {used[name]}'
        elif str(key.export_text()) != name or not unreal.InputLibrary.key_is_valid(key):
            out[name] = 'invalid key'
        elif not act:
            out[name] = f'no action {action}'
        else:
            unreal.load_asset(imc).map_key(act, key)
            used[name], out[name] = action, 'ok'
            dirty.add(imc)
    for imc in dirty:
        if not save(imc):
            out['save ' + imc] = 'FAILED'
    return out


def trail_shots(cases, out_dir, size=800, width=800.0):
    """Sync. Render weapon trails next to the weapon mesh without PIE: each Niagara trail is moved in
    a straight line with advance_simulation and shot to out_dir/m_<name>.png (orthographic, black sky).
    cases: [(name, niagara, scale, comp_z, mesh, mesh_z, mesh_scale)] in weapon Blueprint space.
    In the image the weapon's +Z points down, 1 px = width/size cm, actor origin = image centre.
    First call after loading a system can give an empty shot (still compiling): run it twice."""
    import unreal
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if les.is_in_play_in_editor():
        return 'PIE running'
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    base = unreal.Vector(0, 0, 60000)
    made, res = [], []
    try:
        cam = eas.spawn_actor_from_class(unreal.SceneCapture2D, base + unreal.Vector(0, 0, -600), unreal.Rotator(roll=0, pitch=90, yaw=0), True)
        made.append(cam)
        cc = cam.capture_component2d
        rt = unreal.RenderingLibrary.create_render_target2d(world, size, size, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cc.set_editor_property('texture_target', rt)
        cc.set_editor_property('projection_type', unreal.CameraProjectionMode.ORTHOGRAPHIC)
        cc.set_editor_property('ortho_width', width)
        cc.set_editor_property('capture_every_frame', False)
        cc.set_editor_property('capture_on_movement', False)
        cc.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property('primitive_render_mode', unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
        R = unreal.Rotator(roll=0, pitch=-90, yaw=0)      # local Z -> world X
        up = R.get_up_vector()
        res.append(('up', [round(v, 2) for v in up.to_tuple()]))
        for name, ns, sc, cz, mesh, mz, ms in cases:
            a = eas.spawn_actor_from_class(unreal.NiagaraActor, base, R, True)
            made.append(a)
            c = a.niagara_component
            c.set_asset(unreal.load_asset(ns))
            a.set_actor_scale3d(unreal.Vector(sc, sc, sc))
            c.set_force_solo(True)
            p = lambda y, z: base + up * z + unreal.Vector(0, y, 0)
            a.set_actor_location(p(-250, cz), False, True)
            c.activate(True)
            for i in range(19):
                a.set_actor_location(p(-250 + 25 * i, cz), False, True)
                c.advance_simulation(1, 1 / 60.)
            sw = eas.spawn_actor_from_object(unreal.load_asset(mesh), p(205, mz), unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=180, pitch=0, yaw=0), R), True)
            made.append(sw)
            sw.set_actor_scale3d(unreal.Vector(ms, ms, ms))
            cc.clear_show_only_components()
            cc.show_only_actor_components(a)
            cc.show_only_actor_components(sw)
            cc.capture_scene()
            cc.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, rt, out_dir, 'm_' + name + '.png')
            b = [round(v, 1) for v in (sw.get_actor_bounds(False)[0] - base).to_tuple()]
            res.append((name, 'sword center', b))
            for x in (a, sw):
                eas.destroy_actor(x)
                made.remove(x)
    finally:
        for m in made:
            eas.destroy_actor(m)
    return res


def import_textures(files, folder, max_size=0):
    """Sync. files = {asset name: (png path, 'color' | 'normal' | 'masks')}. Imports, sets compression/sRGB, saves and
    RELOADS the packages: a texture whose settings were changed right after import kept the 32x32 checker
    placeholder in the level although its settings and the material read back correct."""
    import unreal
    C = unreal.TextureCompressionSettings
    kinds = {'color': (C.TC_DEFAULT, True), 'normal': (C.TC_NORMALMAP, False), 'masks': (C.TC_MASKS, False)}
    pk = []
    for name, (path, kind) in files.items():
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = path, folder, name
        t.automated = t.replace_existing = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        a = unreal.load_asset(f'{folder}/{name}')
        if not a:
            raise RuntimeError('import_textures: nothing imported from ' + path)
        a.set_editor_property('compression_settings', kinds[kind][0])
        a.set_editor_property('srgb', kinds[kind][1])
        if max_size:
            a.set_editor_property('max_texture_size', max_size)
        save(f'{folder}/{name}')
        pk.append(a.get_outermost())
    unreal.EditorLoadingAndSavingUtils.reload_packages(pk)
    return [f'{folder}/{n}' for n in files]


def shots(cams, out_dir, frames=40, size=(1280, 720)):
    """Sync. Level screenshots that work while the editor window has NO focus (take_high_res_screenshot doesn't).
    cams = [(name, (x, y, z), (pitch, yaw)), ...] -> out_dir/<name>.png. Returns at once; the capture runs on
    editor ticks and logs '[Shots] done'. Collect in the same message with scripts/shots_sheet.py of the skill.
    `frames` captures per camera let Lumen/exposure settle. Colours are paler than in the viewport.
    Old PNGs with the same names are removed first; a call made while shots are running is queued."""
    import builtins, os, unreal
    os.makedirs(out_dir, exist_ok=True)
    for name, _, _ in cams:
        f = os.path.join(out_dir, name + '.png')
        if os.path.exists(f):
            os.remove(f)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not hasattr(builtins, '_claude_shots_queue'):
        builtins._claude_shots_queue = []
    if getattr(builtins, '_claude_shots', None):
        builtins._claude_shots_queue.append((cams, out_dir, frames, size))
        return f'queued, {len(cams)} shots after the running ones'
    rt = unreal.RenderingLibrary.create_render_target2d(world, size[0], size[1], unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0), unreal.Rotator(), True)  # transient
    c = cam.capture_component2d
    c.texture_target = rt
    c.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    c.set_editor_property('always_persist_rendering_state', True)
    c.set_editor_property('capture_every_frame', False)
    st = {'i': 0, 'k': 0}

    def stop(msg):
        unreal.unregister_slate_post_tick_callback(builtins._claude_shots)
        builtins._claude_shots = None
        eas.destroy_actor(cam)
        unreal.log('[Shots] ' + msg)
        if builtins._claude_shots_queue:
            shots(*builtins._claude_shots_queue.pop(0))

    def tick(dt):
        try:
            if st['i'] >= len(cams):
                return stop('done')
            name, loc, rot = cams[st['i']]
            if st['k'] == 0:
                cam.set_actor_location_and_rotation(unreal.Vector(*loc), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=0), False, True)
            c.capture_scene()
            st['k'] += 1
            if st['k'] >= frames:
                unreal.RenderingLibrary.export_render_target(world, rt, out_dir, name + '.png')
                st.update(i=st['i'] + 1, k=0)
        except Exception as e:
            stop('ERR ' + str(e))

    builtins._claude_shots = unreal.register_slate_post_tick_callback(tick)
    return f'started, {len(cams)} shots'


def melee_probe(enemy_cls, seconds=22, fx_prefix='', attack='IA_LightAttack', enemy_attacks=False,
                dist=130, shots_dir=None):
    """Sync. Scripted melee test: summons enemy_cls ('/Game/.../BP_X.BP_X_C') in front of the player, then
    either the player presses `attack` every 1.5 s at a passive enemy (controller removed), or with
    enemy_attacks=True the enemy keeps its AI and hits the player. Logs '[Probe] ... hp a -> b' for the
    victim, and the active-state list of Niagara components whose asset name starts with fx_prefix
    (spawn, count, offset from the victim, when each one finishes). shots_dir: a screenshot per hit.
    Read it with scripts/pie_wait.py. Verified 2026-12-21 (blood on hit, both directions)."""
    import unreal

    def summon(ctx):
        unreal.SystemLibrary.execute_console_command(ctx.world, 'summon ' + enemy_cls, ctx.pc)

    def place(ctx):
        part = enemy_cls.rsplit('.', 1)[-1].replace('_C', '')
        e = ctx.others(part)[0]
        k = e.get_controller()
        if enemy_attacks and not k:
            e.spawn_default_controller()
        elif not enemy_attacks and k:
            k.destroy_actor()
        f, p = ctx.pawn.get_actor_forward_vector(), ctx.pawn.get_actor_location()
        d = dist if not enemy_attacks else max(dist, 250)
        e.set_actor_location(unreal.Vector(p.x + f.x * d, p.y + f.y * d, p.z + 10), False, True)
        ctx.data['e'] = e
        ctx.face(e, side=80)
        return f'enemy {e.get_name()} ai={bool(e.get_controller())}'

    def each(ctx):
        d = ctx.data
        if 'later' in d and ctx.t >= d['later'][0]:
            ctx.shot(shots_dir.rstrip('/') + '/' + d.pop('later')[1] + '.png')
        e = d.get('e')
        if not e:
            return
        victim = ctx.pawn if enemy_attacks else e
        if not enemy_attacks and 3.5 < ctx.t < seconds - 8 and ctx.t > d.get('press', 0):
            d['press'] = ctx.t + 1.5
            ctx.press(attack)
        hp = ctx.attr('Health', victim)
        if hp != d.get('hp'):
            if 'hp' in d:
                unreal.log(f'[Probe] t={ctx.t:.2f} {"player" if enemy_attacks else "enemy"} hp {d["hp"]} -> {hp}')
                if shots_dir:
                    d['n'] = d.get('n', 0) + 1
                    d['later'] = (ctx.t + 0.05 * d['n'], f'hit{d["n"]}')
            d['hp'] = hp
        if fx_prefix and ctx.t > d.get('scan', 0):
            d['scan'] = ctx.t + 0.05
            r, pos = [], ''
            for c in unreal.ObjectIterator(unreal.NiagaraComponent):
                a = c.get_editor_property('asset')
                if a and 'UEDPIE' in c.get_path_name() and a.get_name().startswith(fx_prefix):
                    r.append(c.is_active())
                    l, v = c.get_world_location(), victim.get_actor_location()
                    pos = f' offset=({l.x - v.x:.0f},{l.y - v.y:.0f},{l.z - v.z:.0f})'
            if r != d.get('r', []):
                d['r'] = r
                unreal.log(f'[Probe] t={ctx.t:.2f} {fx_prefix}* active={r}{pos}')

    return pie_probe(seconds, steps=[(1.0, summon), (2.0, place)], each=each)
