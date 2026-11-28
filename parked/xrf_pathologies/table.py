import json, sys
S = json.load(open(sys.argv[1]))
V = [v for v in ['base', 'kev', 'init', 'pin', 'wt', 'ml', 'c2', 'bg', 'c2bg', 'narrow', 'narrow_wt'] if any(s['variant'] == v for s in S)]
order = []
for s in S:
    if s['condition'] not in order:
        order.append(s['condition'])
for meth in ('larch', 'larch_each'):
    print('\n', meth, ': bias %')
    print('%-13s' % 'cond' + ''.join('%10s' % v for v in V))
    acc = {v: 0 for v in V}
    for c in order:
        cells = []
        for v in V:
            r = [s for s in S if s['condition'] == c and s['method'] == meth and s['variant'] == v]
            if not r:
                cells.append('%10s' % '-'); continue
            r = r[0]
            b = r['bias']
            ok = abs(b) <= max(0.02, 2 * r['bias_se']) and r['failed'] <= 0.05 * r['n']
            acc[v] += ok
            cells.append('%9.1f%s' % (100 * b, '*' if ok else ' '))
        print('%-13s' % c + ''.join(cells))
    print('%-13s' % 'accurate' + ''.join('%10d' % acc[v] for v in V))
