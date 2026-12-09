"""Shortest Path Blitz: fastest single-source shortest-path solver.

Grading channel (per the competition rules, which override the brief's
stdin/stdout description): the program runs once per test, reads that
test's case from /input/<id>.in (the only file in /input) and writes
its answers to /output/<id>.out. Standard input is closed in grading
and standard output is not read, so a program that only prints its
answers writes none.

Local fallback: if /input holds no .in file but stdin has data, read
stdin and write stdout, so the program can still be tested locally.

Input (one case per run):
    N M Q
    M lines: u v w   (directed edge u -> v, non-negative integer weight w)
    Q lines: s t     (query: shortest distance s -> t, or -1 if unreachable)
Nodes are numbered 0 to N-1 (per the rules). Output: one line per query,
the exact minimum total weight as a decimal integer, or -1.

Algorithm (all standard library, deterministic, no randomness):
  * Fast C-level parsing: read all input, split, map(int, ...).
  * CSR adjacency (flat to[] / w[] arrays with start offsets) so the
    inner Dijkstra loop touches contiguous memory, no tuple objects.
  * Queries grouped by source: one Dijkstra run per distinct source,
    not one per query.  Early stop as soon as every distinct target
    of that source is settled.
  * Stamp arrays for distances (no O(N) reset per source).
  * Weights 0/1: 0-1 BFS with a deque (no heap at all).
  * Otherwise: binary-heap Dijkstra (heapq) with local bindings.
"""

import os
import sys
from collections import deque
from heapq import heappush, heappop
from itertools import accumulate


def read_case():
    """Return (data_bytes, output_path_or_None)."""
    try:
        names = sorted(os.listdir("/input"))
    except OSError:
        names = []
    in_names = [n for n in names if n.endswith(".in")]
    if in_names:
        name = in_names[0]
        with open(os.path.join("/input", name), "rb") as f:
            data = f.read()
        stem = name[:-3]
        os.makedirs("/output", exist_ok=True)
        return data, os.path.join("/output", stem + ".out")
    data = sys.stdin.buffer.read()
    return data, None


def solve() -> None:
    data, out_path = read_case()
    if not data:
        if out_path:
            with open(out_path, "w", encoding="utf-8") as handle:
                handle.write("")
        return

    ints = list(map(int, data.split()))
    if len(ints) < 3:
        if out_path:
            with open(out_path, "w", encoding="utf-8") as handle:
                handle.write("")
        return
    n, m, q = ints[0], ints[1], ints[2]
    if n <= 0:
        text = "\n".join(["-1"] * q)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as handle:
                handle.write(text + ("\n" if q else ""))
        else:
            sys.stdout.write(text + ("\n" if q else ""))
        return

    need = 3 + 3 * m + 2 * q
    if len(ints) < need:
        m = max(0, (len(ints) - 3) // 3)
        q = max(0, (len(ints) - 3 - 3 * m) // 2)

    e0 = 3
    us = ints[e0:e0 + 3 * m:3]
    vs = ints[e0 + 1:e0 + 3 * m:3]
    ws = ints[e0 + 2:e0 + 3 * m:3]
    q0 = e0 + 3 * m
    qs = ints[q0:q0 + 2 * q:2]
    qt = ints[q0 + 1:q0 + 2 * q:2]

    ans = [-1] * q

    # --- CSR adjacency ---
    outdeg = [0] * n
    for u in us:
        if 0 <= u < n:
            outdeg[u] += 1
    start = [0] + list(accumulate(outdeg))
    # Keep only in-range edges.
    kept_u, kept_v, kept_w = [], [], []
    for u, v, w in zip(us, vs, ws):
        if 0 <= u < n and 0 <= v < n:
            kept_u.append(u)
            kept_v.append(v)
            kept_w.append(w)
    m = len(kept_u)
    to_arr = [0] * m
    w_arr = [0] * m
    cursor = start[:n]
    max_w = 0
    for u, v, w in zip(kept_u, kept_v, kept_w):
        if w > max_w:
            max_w = w
        p = cursor[u]
        to_arr[p] = v
        w_arr[p] = w
        cursor[u] = p + 1

    # --- group queries by source ---
    by_src = {}
    for qi in range(q):
        s = qs[qi]
        t = qt[qi]
        if s == t and 0 <= s < n:
            ans[qi] = 0
            continue
        if not (0 <= s < n and 0 <= t < n):
            ans[qi] = -1
            continue
        d = by_src.get(s)
        if d is None:
            by_src[s] = {t: [qi]}
        else:
            lst = d.get(t)
            if lst is None:
                d[t] = [qi]
            else:
                lst.append(qi)

    text = None
    if by_src:
        dist = [0] * n
        seen = [0] * n
        mark = 0

        if max_w <= 1:
            # 0-1 BFS: deque, pushleft on weight 0, pushright on weight 1.
            for s, tgt in by_src.items():
                mark += 1
                dist[s] = 0
                seen[s] = mark
                dq = deque([(0, s)])
                remaining = len(tgt)
                while dq:
                    du, u = dq.popleft()
                    if du != dist[u]:
                        continue
                    lst = tgt.get(u)
                    if lst is not None:
                        for qi in lst:
                            ans[qi] = du
                        remaining -= 1
                        if remaining == 0:
                            break
                        del tgt[u]
                    for i in range(start[u], start[u + 1]):
                        v = to_arr[i]
                        w = w_arr[i]
                        nd = du + w
                        if seen[v] != mark or nd < dist[v]:
                            dist[v] = nd
                            seen[v] = mark
                            if w:
                                dq.append((nd, v))
                            else:
                                dq.appendleft((nd, v))
        else:
            # Heap Dijkstra, one run per distinct source, early stop.
            push = heappush
            pop = heappop
            for s, tgt in by_src.items():
                mark += 1
                dist[s] = 0
                seen[s] = mark
                heap = [(0, s)]
                remaining = len(tgt)
                while heap:
                    du, u = pop(heap)
                    if du != dist[u]:
                        continue
                    lst = tgt.get(u)
                    if lst is not None:
                        for qi in lst:
                            ans[qi] = du
                        remaining -= 1
                        if remaining == 0:
                            break
                        del tgt[u]
                    lo_i = start[u]
                    hi_i = start[u + 1]
                    for i in range(lo_i, hi_i):
                        v = to_arr[i]
                        nd = du + w_arr[i]
                        if seen[v] != mark or nd < dist[v]:
                            dist[v] = nd
                            seen[v] = mark
                            push(heap, (nd, v))

    text = "\n".join(map(str, ans)) + ("\n" if q else "")
    if out_path:
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    solve()
