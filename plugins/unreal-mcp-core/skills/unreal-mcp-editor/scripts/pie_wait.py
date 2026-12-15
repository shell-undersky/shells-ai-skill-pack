"""Wait for the pie_probe() run that was just started, then print a compact result.

  python pie_wait.py <Project>/Saved/Logs/<Project>.log [--last] [--max 90] [--width 240]

Prints the [Probe] lines (bare "step N" lines dropped) and each distinct Blueprint runtime
error once with its count. --last: don't wait, print the latest run in the log.
Run it right after the execute_python call that starts the probe: it waits for a
'[PieTest] start' no older than 15 s, then for '[Probe] end', then 4 s more, because the editor
refuses tool calls while PIE is shutting down."""
import argparse, collections, datetime as dt, re, sys, time

a = argparse.ArgumentParser()
a.add_argument('log'); a.add_argument('--last', action='store_true')
a.add_argument('--max', type=float, default=90); a.add_argument('--width', type=int, default=240)
o = a.parse_args()
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
since = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(seconds=15)


def run():
    lines = open(o.log, encoding='utf-8', errors='replace').read().splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if '[PieTest] start' in lines[i]:
            m = re.match(r'\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d)', lines[i])
            t = dt.datetime.strptime(m.group(1), '%Y.%m.%d-%H.%M.%S') if m else None
            return lines[i:] if o.last or (t and t >= since) else None
    return None


t0, r = time.time(), run()
while not o.last and time.time() - t0 < o.max and not (r and any('[Probe] end' in x for x in r)):
    time.sleep(2)
    r = run()
if not r:
    sys.exit('no probe run found: read the execute_python result (skipped, failed or still queued?)')
done = any('[Probe] end' in x for x in r)
if done and not o.last:
    time.sleep(4)
for x in r:
    if '[Probe]' in x and not re.search(r'step \d+$', x):
        print(x.split('[Probe] ', 1)[1][:o.width])
errs = collections.Counter(x.split('Runtime Error: ', 1)[1] for x in r if 'Blueprint Runtime Error: ' in x)
print(f'-- runtime errors: {sum(errs.values())}')
for e, n in errs.most_common(8):
    print(f'{n}x {e[:300]}')
if not done:
    print('-- NOT FINISHED: no "[Probe] end" yet')
