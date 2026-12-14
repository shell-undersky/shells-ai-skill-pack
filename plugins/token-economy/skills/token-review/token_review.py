"""
token_review — where did this session's tokens go?

Reads the Claude Code transcript (~/.claude/projects/<project>/<session>.jsonl) and prints
a compact report for the last N user prompts (default: the current task):

  - token totals from API usage (output, cache write, cache read)
  - the biggest tool payloads (results that went back into context), with what produced them
  - per-tool totals and failure counts (retry loops)
  - files read more than once
  - the longest assistant turns (thinking + text)

Usage (from the project root; the script ships in the token-economy plugin):
  python "$CLAUDE_PLUGIN_ROOT/skills/token-review/token_review.py"            # since the last user prompt
  python "$CLAUDE_PLUGIN_ROOT/skills/token-review/token_review.py" --turns 3  # last 3 user prompts
  python "$CLAUDE_PLUGIN_ROOT/skills/token-review/token_review.py" --all      # whole transcript
  python "$CLAUDE_PLUGIN_ROOT/skills/token-review/token_review.py" --session <id-or-path> --top 15

Sizes are characters; ~4 chars ≈ 1 token for English/code, ~2–3 for Russian.
"""

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path


def project_dir(cwd):
    return Path.home() / '.claude' / 'projects' / re.sub(r'[^A-Za-z0-9]', '-', cwd)


def pick_session(arg, cwd):
    if arg:
        p = Path(arg)
        if p.exists():
            return p
        p = project_dir(cwd) / (arg if arg.endswith('.jsonl') else arg + '.jsonl')
        if p.exists():
            return p
        sys.exit(f'session not found: {arg}')
    files = sorted(project_dir(cwd).glob('*.jsonl'), key=os.path.getmtime, reverse=True)
    if not files:
        sys.exit(f'no transcripts in {project_dir(cwd)}')
    return files[0]


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return ''.join(c.get('text', '') if isinstance(c, dict) else str(c) for c in content)
    return str(content)


def is_human_prompt(entry):
    """A real user prompt: user text that is not a tool result, notification or system note."""
    m = entry.get('message') or {}
    c = m.get('content')
    if isinstance(c, str):
        t = c
    elif isinstance(c, list):
        if any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
            return False
        t = ''.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
    else:
        return False
    t = t.strip()
    if not t:
        return False
    return not t.startswith(('<task-notification', '<system-reminder', '[SYSTEM NOTIFICATION',
                             '<local-command', '<command-name', '<side-sessions'))


def label_for(name, inp):
    """Short human label for a tool call."""
    if not isinstance(inp, dict):
        return name
    for key in ('file_path', 'path', 'pattern', 'command', 'query', 'skill', 'tool_name', 'url'):
        if key in inp and inp[key]:
            v = str(inp[key])
            if key == 'tool_name' and isinstance(inp.get('arguments'), dict):
                script = (inp['arguments'].get('script') or {}).get('content', '')
                first = [ln for ln in script.splitlines()
                         if ln.strip() and not ln.startswith(('import ', 'h.bind', 'p = ', 'if p', '    sys.path'))]
                if first:
                    v += ' | ' + first[0].strip()
            return f'{name}: {v[:110]}'
    return f'{name}: {json.dumps(inp, ensure_ascii=False)[:110]}'


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--session')
    ap.add_argument('--turns', type=int, default=1, help='last N user prompts (default 1)')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--cwd', default=os.getcwd())
    a = ap.parse_args()

    path = pick_session(a.session, a.cwd)
    entries = []
    for line in open(path, encoding='utf-8'):
        try:
            entries.append(json.loads(line))
        except Exception:
            pass
    norm = []
    for e in entries:
        if e.get('type') in ('user', 'assistant'):
            norm.append(e)
        elif e.get('type') == 'attachment':
            # newer transcripts store async task results as queued_command attachments
            p = (e.get('attachment') or {}).get('prompt')
            if isinstance(p, str) and '<task-notification>' in p:
                norm.append({'type': 'user', 'message': {'content': p}})
    entries = norm

    start = 0
    if not a.all:
        prompts = [i for i, e in enumerate(entries) if e['type'] == 'user' and is_human_prompt(e)]
        if prompts:
            start = prompts[-a.turns] if len(prompts) >= a.turns else prompts[0]
    rng = entries[start:]

    calls = {}             # tool_use_id -> (name, label)
    bg = {}                # background task id -> tool_use_id
    payloads = []          # (chars, label, failed)
    per_tool = collections.defaultdict(lambda: [0, 0, 0])   # calls, chars, failures
    reads = collections.Counter()
    turns = []             # (chars, preview)
    usage = collections.Counter()
    seen_msg = set()

    for e in rng:
        m = e.get('message') or {}
        content = m.get('content')
        if e['type'] == 'assistant':
            mid = m.get('id')
            u = m.get('usage') or {}
            if mid not in seen_msg:
                seen_msg.add(mid)
                for k in ('output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'input_tokens'):
                    usage[k] += u.get(k, 0) or 0
            if isinstance(content, list):
                size = 0
                preview = ''
                for c in content:
                    if not isinstance(c, dict):
                        continue
                    if c.get('type') == 'tool_use':
                        lbl = label_for(c.get('name', '?'), c.get('input'))
                        calls[c['id']] = (c.get('name', '?'), lbl)
                        per_tool[c.get('name', '?')][0] += 1
                        if c.get('name') == 'Read':
                            reads[(c.get('input') or {}).get('file_path', '?')] += 1
                    elif c.get('type') in ('text', 'thinking'):
                        t = c.get('text') or c.get('thinking') or ''
                        size += len(t)
                        if c.get('type') == 'text' and not preview:
                            preview = t.strip().replace('\n', ' ')[:90]
                if size:
                    turns.append((size, preview or '(thinking only)'))
        else:
            if isinstance(content, str):
                content = [{'type': 'text', 'text': content}]
            if not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                if c.get('type') == 'tool_result':
                    name, lbl = calls.get(c.get('tool_use_id'), ('?', '?'))
                    t = text_of(c.get('content'))
                    failed = bool(c.get('is_error'))
                    mt = re.search(r'background as task (\w+)', t)
                    if mt:
                        bg[mt.group(1)] = c.get('tool_use_id')
                    payloads.append((len(t), lbl, failed))
                    per_tool[name][1] += len(t)
                    per_tool[name][2] += failed
                elif c.get('type') == 'text' and '<task-notification>' in c.get('text', ''):
                    t = c['text']
                    tid = re.search(r'<task-id>(\w+)</task-id>', t)
                    src = bg.get(tid.group(1)) if tid else None
                    name, lbl = calls.get(src, ('background', 'background task'))
                    failed = '<status>failed</status>' in t
                    body = re.search(r'<result>(.*)</result>', t, re.S)
                    n = len(body.group(1)) if body else len(t)
                    payloads.append((n, lbl + '  [async result]', failed))
                    per_tool[name][1] += n
                    per_tool[name][2] += failed

    tot_in = usage['cache_read_input_tokens'] + usage['cache_creation_input_tokens'] + usage['input_tokens']
    print(f'# Token review — {path.name}, {"whole transcript" if a.all else f"last {a.turns} prompt(s)"}')
    print(f'API calls: {len(seen_msg)} | output tokens: {usage["output_tokens"]:,} | '
          f'cache write: {usage["cache_creation_input_tokens"]:,} | cache read: {usage["cache_read_input_tokens"]:,} '
          f'| input processed total: {tot_in:,}')
    if seen_msg:
        print(f'Average context per API call: {tot_in // max(1, len(seen_msg)):,} tokens '
              f'(every extra round trip re-reads this much)')

    print(f'\n## Biggest tool payloads (top {a.top})')
    for n, lbl, failed in sorted(payloads, reverse=True)[:a.top]:
        print(f'{n:>8,} ch {"FAIL " if failed else ""}{lbl}')

    print('\n## Per tool: calls | result chars | failures')
    for name, (cnt, ch, fl) in sorted(per_tool.items(), key=lambda x: -x[1][1]):
        print(f'{name[:60]:60} {cnt:>4} {ch:>10,} {fl:>4}')

    rep = [(f, k) for f, k in reads.items() if k > 1]
    if rep:
        print('\n## Files read more than once')
        for f, k in sorted(rep, key=lambda x: -x[1]):
            print(f'{k}x {f}')

    fails = [p for p in payloads if p[2]]
    if fails:
        print(f'\n## Failed calls: {len(fails)} (each is a wasted round trip)')
        for n, lbl, _ in fails[:a.top]:
            print(f'  {lbl}')

    print(f'\n## Longest assistant turns (top {min(5, a.top)})')
    for n, prev in sorted(turns, reverse=True)[:min(5, a.top)]:
        print(f'{n:>8,} ch  {prev}')


if __name__ == '__main__':
    main()
