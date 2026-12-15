"""
collect_sessions — what did every Claude Code session of this project do in a period?

Reads the transcripts in ~/.claude/projects (the project folder, its subfolders and its git
worktrees) and prints a compact digest to write release notes from:

  - per session: title, and per user request: the request, how it ended, commits made
  - files each session edited, and which of them are still uncommitted
  - git commits of the period, marked with the session that made them (or none)

Usage (from anywhere inside the project):
  python collect_sessions.py                          # today
  python collect_sessions.py yesterday
  python collect_sessions.py 2d                       # last 2 calendar days: yesterday + today
  python collect_sessions.py 2026-07-08
  python collect_sessions.py 2026-07-01..2026-07-08   # inclusive; "2026-07-01.." = until now
  python collect_sessions.py 2d --session 63a09899    # one session, long texts
  python collect_sessions.py --project PATH           # another project (repeatable)

Days are local time. A request counts for the day its work ended, so it never lands in two
daily notes. Standard library only; read-only.
"""

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

EDIT_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit'}
COMMIT_LINE = re.compile(r'^\[[^\]\n]*?\b([0-9a-f]{7,40})\] (.+)$', re.M)
COMMIT_CMD = re.compile(r'\bgit\b[^\n|;&]*\b(commit|merge|cherry-pick|revert|rebase)\b')
PR_URL = re.compile(r'https://[^\s"\'<>)\]]+/(?:pull|merge_requests)/\d+')


def parse_period(s):
    """-> (start, end) aware local datetimes, end exclusive."""
    today = dt.date.today()
    day = dt.timedelta(days=1)

    def date(x):
        x = x.strip().lower()
        if x == 'today':
            return today
        if x == 'yesterday':
            return today - day
        try:
            return dt.date.fromisoformat(x)
        except ValueError:
            sys.exit(f'bad date "{x}": use today, yesterday, Nd, YYYY-MM-DD or A..B')

    m = re.fullmatch(r'(\d+)d', s.strip().lower())
    if m:
        a, b = today - day * (max(1, int(m.group(1))) - 1), today
    elif '..' in s:
        left, right = s.split('..', 1)
        a, b = date(left), date(right) if right.strip() else today
    else:
        a = b = date(s)
    if a > b:
        a, b = b, a

    def midnight(d):
        return dt.datetime.combine(d, dt.time()).astimezone()
    return midnight(a), midnight(b + day)


def git(root, *args):
    try:
        r = subprocess.run(['git', '-c', 'core.quotepath=off', '-C', str(root), *args],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
    except OSError:
        return ''
    return r.stdout if r.returncode == 0 else ''


def norm(p):
    return os.path.normcase(os.path.normpath(str(p)))


def inside(path, root):
    path, root = norm(path), norm(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def project_roots(path):
    """The project folder plus its git worktrees."""
    top = git(path, 'rev-parse', '--show-toplevel').strip() or os.path.abspath(path)
    roots = [top]
    for line in git(top, 'worktree', 'list', '--porcelain').splitlines():
        if line.startswith('worktree ') and norm(line[9:]) != norm(top):
            roots.append(line[9:])
    return roots


def transcript_cwd(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if '"cwd"' in line:
                try:
                    cwd = json.loads(line).get('cwd')
                except ValueError:
                    continue
                if cwd:
                    return cwd
    return None


def find_transcripts(roots, start):
    base = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / 'projects'
    if not base.is_dir():
        sys.exit(f'no transcripts folder: {base}')
    encoded = [re.sub(r'[^A-Za-z0-9]', '-', os.path.normpath(r)).lower() for r in roots]
    found = []
    for d in base.iterdir():
        name = d.name.lower()
        if not d.is_dir() or not any(name == e or name.startswith(e + '-') for e in encoded):
            continue
        for f in d.glob('*.jsonl'):
            if f.stat().st_mtime < start.timestamp():
                continue
            # "foo-bar" may be a subfolder of foo or a sibling project: the cwd decides
            if name not in encoded:
                cwd = transcript_cwd(f)
                if not cwd or not any(inside(cwd, r) for r in roots):
                    continue
            found.append(f)
    return found


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(c.get('text', '') for c in content
                         if isinstance(c, dict) and c.get('type') in (None, 'text'))
    return ''


def prompt_text(e):
    """Text of a real request, or None for tool results, notifications and harness records."""
    if e.get('isMeta') or e.get('isCompactSummary'):
        return None
    content = (e.get('message') or {}).get('content')
    if isinstance(content, list) and any(
            isinstance(c, dict) and c.get('type') == 'tool_result' for c in content):
        return None
    if (e.get('origin') or {}).get('kind') == 'task-notification':
        return None
    t = re.sub(r'<system-reminder>.*?</system-reminder>', '', text_of(content), flags=re.S).strip()
    cmd = re.search(r'<command-name>(.*?)</command-name>', t, re.S)
    if cmd:
        args = re.search(r'<command-args>(.*?)</command-args>', t, re.S)
        # built-in commands (/compact, /model...) carry no origin and are not work
        if not e.get('origin') and '<command-message>' not in t:
            return None
        if cmd.group(1).strip().lstrip('/') in ('compact', 'clear', 'model', 'reload-plugins', 'reload-skills'):
            return None
        return ('/' + cmd.group(1).strip().lstrip('/') + ' ' + (args.group(1) if args else '')).strip()
    if not t or t.startswith(('<task-notification', '<local-command', '<side-sessions', '[SYSTEM NOTIFICATION')):
        return None
    return t


def when(e):
    try:
        return dt.datetime.fromisoformat(e['timestamp'].replace('Z', '+00:00')).astimezone()
    except (KeyError, ValueError, AttributeError):
        return None


def read_session(path):
    s = {'id': path.stem, 'title': '', 'turns': []}
    turn = None
    commit_calls = set()
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            kind = e.get('type')
            if kind == 'custom-title':
                s['title'] = e.get('customTitle') or s['title']
                continue
            if kind in ('ai-title', 'summary') and not s['title']:
                s['title'] = e.get('aiTitle') or e.get('summary') or ''
                continue
            if kind not in ('user', 'assistant') or e.get('isSidechain'):
                continue
            ts = when(e)
            if not ts:
                continue
            if kind == 'user':
                p = prompt_text(e)
                if p is not None and p.startswith('[Request interrupted'):
                    if turn:
                        turn['interrupted'] = True
                    continue
                if p is not None:
                    turn = {'start': ts, 'end': ts, 'prompt': p, 'final': '', 'recap': '', 'ask': '',
                            'commits': {}, 'commit_cmd': False, 'files': set(), 'prs': set(),
                            'interrupted': False}
                    s['turns'].append(turn)
                    continue
            if not turn:
                continue
            content = (e.get('message') or {}).get('content')
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if c.get('type') == 'text' and kind == 'assistant' and c.get('text', '').strip():
                    turn['final'], turn['end'] = c['text'].strip(), ts
                elif c.get('type') == 'tool_use':
                    turn['end'] = ts
                    name, inp = c.get('name', ''), c.get('input') or {}
                    if name in EDIT_TOOLS:
                        fp = inp.get('file_path') or inp.get('notebook_path')
                        if fp:
                            turn['files'].add(fp)
                    elif name.endswith('wrap_up'):
                        turn['recap'], turn['ask'] = inp.get('recap', ''), inp.get('ask', '')
                    cmd = str(inp.get('command', ''))
                    if COMMIT_CMD.search(cmd):
                        turn['commit_cmd'] = True
                        commit_calls.add(c.get('id'))
                    elif re.search(r'\b(gh pr|glab mr) create\b', cmd):
                        commit_calls.add(c.get('id'))
                elif c.get('type') == 'tool_result' and c.get('tool_use_id') in commit_calls:
                    out = text_of(c.get('content'))
                    for h, subj in COMMIT_LINE.findall(out):
                        turn['commits'][h] = subj
                    turn['prs'].update(PR_URL.findall(out))
    return s


def git_commits(root, start, end):
    """Commits of the period on any local branch, oldest first."""
    fmt = '--format=%H%x09%ct%x09%s'
    # git filters on --since per walk, so ask for a wider range and filter here
    since = f'--since={(start - dt.timedelta(days=1)).isoformat()}'
    on_head = set(git(root, 'log', since, '--format=%H', 'HEAD').split())
    out = []
    for line in git(root, 'log', '--branches', 'HEAD', '--no-merges', since, fmt).splitlines():
        h, ct, subj = line.split('\t', 2)
        t = dt.datetime.fromtimestamp(int(ct)).astimezone()
        if start <= t < end:
            out.append({'hash': h, 'time': t, 'subject': subj, 'on_head': h in on_head, 'by': set()})
    return sorted(out, key=lambda c: c['time'])


def uncommitted(root):
    files = set()
    parts = git(root, 'status', '--porcelain', '-z', '-uall').split('\0')
    i = 0
    while i < len(parts):
        p = parts[i]
        if len(p) > 3:
            files.add(norm(os.path.join(root, p[3:])))
            if p[0] in 'RC':        # -z puts the old name of a rename in the next field
                i += 1
        i += 1
    return files


def clip(t, n):
    t = re.sub(r'\s+', ' ', t).strip()
    return t if len(t) <= n else t[:n].rstrip() + '…'


def short_path(p, roots):
    for r in sorted(roots, key=len, reverse=True):
        if inside(p, r):
            return os.path.relpath(p, r).replace('\\', '/')
    return None


def report(project, start, end, only, scale):
    roots = project_roots(project)
    sessions = [read_session(f) for f in find_transcripts(roots, start)]
    sessions = [s for s in sessions if s['turns']]
    sessions.sort(key=lambda s: s['turns'][0]['start'])

    # a forked session starts with a copy of its parent's history
    seen = set()
    for s in sessions:
        fresh = []
        for t in s['turns']:
            key = (t['start'], t['prompt'][:200])
            if key not in seen:
                seen.add(key)
                fresh.append(t)
        s['turns'] = [t for t in fresh if start <= t['end'] < end]
    sessions = [s for s in sessions if s['turns']]

    commits = git_commits(roots[0], start, end)
    for s in sessions:
        for t in s['turns']:
            for c in commits:
                named = any(c['hash'].startswith(h) for h in t['commits'])
                # "git commit -q" prints nothing: match by time; padding covers clock rounding
                quiet = (t['commit_cmd'] and not t['commits'] and
                         t['start'] - dt.timedelta(seconds=1) <= c['time'] <= t['end'] + dt.timedelta(seconds=60))
                if named or quiet:
                    c['by'].add(s['id'][:8])
                    if quiet:
                        t['commits'][c['hash'][:7]] = c['subject']

    dirty = set()
    for r in roots:
        dirty |= uncommitted(r)

    last = end - dt.timedelta(seconds=1)
    span = f'{start:%Y-%m-%d}' + ('' if start.date() == last.date() else f'..{last:%Y-%m-%d}')
    print(f'# {Path(roots[0]).name}: {span} — {len(sessions)} session(s), {len(commits)} commit(s)')

    for s in sessions:
        if only and not s['id'].startswith(only):
            continue
        print(f'\n## {s["title"] or "(untitled)"} [{s["id"][:8]}]')
        files = set()
        for t in s['turns']:
            files |= t['files']
            print(f'\n- {t["start"]:%m-%d %H:%M}–{t["end"]:%H:%M} REQUEST: {clip(t["prompt"], 260 * scale)}')
            result = t['recap'] or t['final']
            print(f'  RESULT: {clip(result, (400 if t["recap"] else 600) * scale) or "(no reply)"}')
            if t['recap'] and scale > 1 and t['final'] != t['recap']:
                print(f'  ANSWER: {clip(t["final"], 600 * scale)}')
            if t['ask']:
                print(f'  ASKED USER: {clip(t["ask"], 200)}')
            if t['interrupted']:
                print('  INTERRUPTED by the user')
            for h, subj in t['commits'].items():
                print(f'  COMMIT {h[:7]} {clip(subj, 160)}')
            for u in sorted(t['prs']):
                print(f'  PR {u}')
        own = {f: short_path(f, roots) for f in files}
        rel = sorted({v for v in own.values() if v})
        if rel:
            cap = 15 * scale
            print(f'\n  Files edited ({len(rel)}): {", ".join(rel[:cap])}{" …" if len(rel) > cap else ""}')
            left = sorted({v for f, v in own.items() if v and norm(f) in dirty})
            if left:
                print(f'  STILL UNCOMMITTED ({len(left)}): {", ".join(left[:cap])}{" …" if len(left) > cap else ""}')

    if only:
        return
    print('\n## Git commits of the period')
    if not commits:
        print('(none)')
    for c in commits:
        by = ', '.join(sorted(c['by'])) or 'no session found'
        print(f'- {c["hash"][:7]} {c["time"]:%m-%d %H:%M} {c["subject"]} [{by}]'
              f'{"" if c["on_head"] else " NOT ON CURRENT BRANCH"}')
    if dirty:
        print(f'\nWorking tree: {len(dirty)} uncommitted file(s)')


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description='Digest of Claude Code sessions for a period')
    ap.add_argument('period', nargs='?', default='today',
                    help='today | yesterday | Nd | YYYY-MM-DD | A..B (default: today)')
    ap.add_argument('--project', action='append', help='project folder (default: current); repeatable')
    ap.add_argument('--session', help='only this session (id prefix), with long texts')
    a = ap.parse_args()
    start, end = parse_period(a.period)
    for i, p in enumerate(a.project or [os.getcwd()]):
        if not os.path.isdir(p):
            sys.exit(f'no such folder: {p}')
        if i:
            print()
        report(p, start, end, a.session, 5 if a.session else 1)


if __name__ == '__main__':
    main()
