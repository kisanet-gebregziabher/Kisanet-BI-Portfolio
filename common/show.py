import json, sys
t = open(f"docs/{sys.argv[1]}/data.js").read()
D = json.loads(t[t.index('{'):t.rindex('}')+1])
for k in (sys.argv[2:] or D):
    print('==', k); [print(r) for r in D[k]]
