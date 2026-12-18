"""Two more rounds of every bench.py test in random order, so each speed is the best of three rounds spread over a night.
Sizes must match round 1 exactly. Resumes where it stopped. Output: rounds.jsonl, then DONE2."""
import json, os, random, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); f = H + '/rounds.jsonl'
first = {(r['corpus'], r['codec'], r['level']): r for r in map(json.loads, open(H + '/results.jsonl'))}
done = {(r['round'], r['corpus'], r['codec'], r['level']) for r in map(json.loads, open(f))} if os.path.exists(f) else set()
bad = 0
for n in (2, 3):
    keys = sorted(first); random.Random(n).shuffle(keys)
    for k in keys:
        if (n, *k) in done: continue
        p = subprocess.run([sys.executable, '-I', H + '/bench.py', 'one', k[0], k[1], str(k[2])], capture_output=True, text=True)
        if p.returncode: bad += 1; print(time.strftime('%F %T'), n, *k, 'FAILED', p.stderr[-300:], flush=True); continue
        r = json.loads(p.stdout); same = r['out'] == first[k]['out']; bad += not same
        with open(f, 'a') as o: o.write(json.dumps({'round': n, **r}) + '\n')
        print(time.strftime('%F %T'), n, *k, round(r['compress_s'], 3), '' if same else 'SIZE DIFFERS', flush=True)
if not bad: open(H + '/DONE2', 'w').close()
sys.exit(bool(bad))
