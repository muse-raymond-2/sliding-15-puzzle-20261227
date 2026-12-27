#!/usr/bin/env python3
"""Optimal 15-puzzle solver: IDA* with Manhattan + linear-conflict heuristic.

Input: 16 ints (one board), 17 ints starting with 4 (dimension + board),
a multiple of 16 ints (several boards), or T followed by T*16 ints.
Output: minimum number of single-tile slides, one per line.
"""
import os
import sys

# Manhattan distance table: MD[tile][pos]
MD = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    _gr, _gc = divmod(_t - 1, 4)
    for _p in range(16):
        _r, _c = divmod(_p, 4)
        MD[_t][_p] = abs(_r - _gr) + abs(_c - _gc)

# Goal row / column per tile
GROW = [0] * 16
GCOL = [0] * 16
for _t in range(1, 16):
    GROW[_t], GCOL[_t] = divmod(_t - 1, 4)

# Neighbor positions per blank position
NEIGH = []
for _p in range(16):
    _r, _c = divmod(_p, 4)
    _ns = []
    if _r > 0:
        _ns.append(_p - 4)
    if _r < 3:
        _ns.append(_p + 4)
    if _c > 0:
        _ns.append(_p - 1)
    if _c < 3:
        _ns.append(_p + 1)
    NEIGH.append(tuple(_ns))

ROW_OF = [p // 4 for p in range(16)]
COL_OF = [p % 4 for p in range(16)]

# Lazy pattern tables. Key = 4 tiles packed in 16 bits (4 bits each).
# row_table[r][key] = sum of Manhattan distances of tiles in that row
#                     + 2 * (linear conflicts within the row)
# col_table[c][key] = 2 * (linear conflicts within the column)
# Total heuristic = sum of 4 row contributions + 4 column contributions.
ROW_TABLES = [dict() for _ in range(4)]
COL_TABLES = [dict() for _ in range(4)]


def _min_removals(seq):
    # len(seq) - length of longest strictly increasing subsequence (n <= 4)
    best = 0
    n = len(seq)
    for mask in range(1 << n):
        prev = -1
        cnt = 0
        ok = True
        for i in range(n):
            if mask & (1 << i):
                if seq[i] <= prev:
                    ok = False
                    break
                prev = seq[i]
                cnt += 1
        if ok and cnt > best:
            best = cnt
    return n - best


def _row_contrib(r, key):
    t0 = key >> 12
    t1 = (key >> 8) & 15
    t2 = (key >> 4) & 15
    t3 = key & 15
    base = r * 4
    h = MD[t0][base] + MD[t1][base + 1] + MD[t2][base + 2] + MD[t3][base + 3]
    # linear conflicts: tiles whose goal row is r, goal cols out of order
    # collect goal cols in left-to-right order
    cols = []
    if t0 and GROW[t0] == r:
        cols.append(GCOL[t0])
    if t1 and GROW[t1] == r:
        cols.append(GCOL[t1])
    if t2 and GROW[t2] == r:
        cols.append(GCOL[t2])
    if t3 and GROW[t3] == r:
        cols.append(GCOL[t3])
    # Admissible linear conflict: minimum number of tiles that must leave
    # the row = n - (longest increasing subsequence of goal cols).
    # (Counting all conflicting pairs would overestimate, e.g. 3,2,1.)
    return h + 2 * _min_removals(cols)


def _col_contrib(c, key):
    t0 = key >> 12
    t1 = (key >> 8) & 15
    t2 = (key >> 4) & 15
    t3 = key & 15
    rows = []
    if t0 and GCOL[t0] == c:
        rows.append(GROW[t0])
    if t1 and GCOL[t1] == c:
        rows.append(GROW[t1])
    if t2 and GCOL[t2] == c:
        rows.append(GROW[t2])
    if t3 and GCOL[t3] == c:
        rows.append(GROW[t3])
    return 2 * _min_removals(rows)


def _full_heuristic(board):
    h = 0
    for r in range(4):
        b = r * 4
        key = (board[b] << 12) | (board[b + 1] << 8) | (board[b + 2] << 4) | board[b + 3]
        tab = ROW_TABLES[r]
        v = tab.get(key)
        if v is None:
            v = _row_contrib(r, key)
            tab[key] = v
        h += v
    for c in range(4):
        key = (board[c] << 12) | (board[c + 4] << 8) | (board[c + 8] << 4) | board[c + 12]
        tab = COL_TABLES[c]
        v = tab.get(key)
        if v is None:
            v = _col_contrib(c, key)
            tab[key] = v
        h += v
    return h


def solve(board):
    """Return optimal number of moves for a solvable board (list of 16)."""
    board = list(board)
    blank = board.index(0)
    h0 = _full_heuristic(board)
    if h0 == 0:
        return 0

    neigh = NEIGH
    row_tables = ROW_TABLES
    col_tables = COL_TABLES
    row_of = ROW_OF
    col_of = COL_OF

    # line contribution helpers inlined via closures for speed
    def row_val(r):
        b = r * 4
        key = (board[b] << 12) | (board[b + 1] << 8) | (board[b + 2] << 4) | board[b + 3]
        tab = row_tables[r]
        v = tab.get(key)
        if v is None:
            v = _row_contrib(r, key)
            tab[key] = v
        return v

    def col_val(c):
        key = (board[c] << 12) | (board[c + 4] << 8) | (board[c + 8] << 4) | board[c + 12]
        tab = col_tables[c]
        v = tab.get(key)
        if v is None:
            v = _col_contrib(c, key)
            tab[key] = v
        return v

    sys.setrecursionlimit(10000)
    bound = h0
    found = -1
    # Current per-line contributions, maintained incrementally (mutated
    # before recursing into a child, restored afterwards).
    rv = [row_val(r) for r in range(4)]
    cv = [col_val(c) for c in range(4)]
    # Packed board (4 bits per cell) for the transposition table.
    state0 = 0
    for i, t in enumerate(board):
        state0 |= t << (i * 4)
    tt = {}

    def dfs(blank, g, h, prev_blank, bound, state):
        nonlocal found
        f = g + h
        if f > bound:
            return f
        if h == 0:
            found = g
            return -1
        seen = tt.get(state)
        if seen is not None and seen <= g:
            return 10 ** 9
        tt[state] = g
        min_next = 10 ** 9
        # Generate children with their new heuristic (incremental update:
        # only the 3 rows/columns touched by the swap are recomputed;
        # "before" values come from the maintained rv/cv arrays).
        # Child tuple: (new_h, nb, new line values..., tile)
        children = []
        for nb in neigh[blank]:
            if nb == prev_blank:
                continue
            rb, rn = row_of[blank], row_of[nb]
            cb, cn = col_of[blank], col_of[nb]
            tile = board[nb]
            board[blank] = tile
            board[nb] = 0
            if rb == rn:
                # horizontal move: 1 row + 2 columns affected
                # (table lookups inlined: this is the hot loop)
                b = rb * 4
                key = (board[b] << 12) | (board[b + 1] << 8) | (board[b + 2] << 4) | board[b + 3]
                tab = row_tables[rb]
                a0 = tab.get(key)
                if a0 is None:
                    a0 = _row_contrib(rb, key)
                    tab[key] = a0
                key = (board[cb] << 12) | (board[cb + 4] << 8) | (board[cb + 8] << 4) | board[cb + 12]
                tab = col_tables[cb]
                a1 = tab.get(key)
                if a1 is None:
                    a1 = _col_contrib(cb, key)
                    tab[key] = a1
                key = (board[cn] << 12) | (board[cn + 4] << 8) | (board[cn + 8] << 4) | board[cn + 12]
                tab = col_tables[cn]
                a2 = tab.get(key)
                if a2 is None:
                    a2 = _col_contrib(cn, key)
                    tab[key] = a2
                nh = h - rv[rb] - cv[cb] - cv[cn] + a0 + a1 + a2
                children.append((nh, nb, a0, a1, a2, tile))
            else:
                # vertical move: 2 rows + 1 column affected
                b = rb * 4
                key = (board[b] << 12) | (board[b + 1] << 8) | (board[b + 2] << 4) | board[b + 3]
                tab = row_tables[rb]
                a0 = tab.get(key)
                if a0 is None:
                    a0 = _row_contrib(rb, key)
                    tab[key] = a0
                b = rn * 4
                key = (board[b] << 12) | (board[b + 1] << 8) | (board[b + 2] << 4) | board[b + 3]
                tab = row_tables[rn]
                a1 = tab.get(key)
                if a1 is None:
                    a1 = _row_contrib(rn, key)
                    tab[key] = a1
                key = (board[cb] << 12) | (board[cb + 4] << 8) | (board[cb + 8] << 4) | board[cb + 12]
                tab = col_tables[cb]
                a2 = tab.get(key)
                if a2 is None:
                    a2 = _col_contrib(cb, key)
                    tab[key] = a2
                nh = h - rv[rb] - rv[rn] - cv[cb] + a0 + a1 + a2
                children.append((nh, nb, a0, a1, a2, tile))
            board[blank] = 0
            board[nb] = tile
        children.sort()
        for nh, nb, a0, a1, a2, tile in children:
            rb, rn = row_of[blank], row_of[nb]
            cb, cn = col_of[blank], col_of[nb]
            board[blank] = tile
            board[nb] = 0
            if rb == rn:
                old0, old1, old2 = rv[rb], cv[cb], cv[cn]
                rv[rb], cv[cb], cv[cn] = a0, a1, a2
                t = dfs(nb, g + 1, nh, blank, bound,
                        state - (tile << (nb * 4)) + (tile << (blank * 4)))
                rv[rb], cv[cb], cv[cn] = old0, old1, old2
            else:
                old0, old1, old2 = rv[rb], rv[rn], cv[cb]
                rv[rb], rv[rn], cv[cb] = a0, a1, a2
                t = dfs(nb, g + 1, nh, blank, bound,
                        state - (tile << (nb * 4)) + (tile << (blank * 4)))
                rv[rb], rv[rn], cv[cb] = old0, old1, old2
            board[blank] = 0
            board[nb] = tile
            if t == -1:
                return -1
            if t < min_next:
                min_next = t
        return min_next

    while True:
        tt.clear()
        t = dfs(blank, 0, h0, -1, bound, state0)
        if t == -1:
            return found
        bound = t


def parse_boards(ints):
    n = len(ints)
    if n == 0:
        return []
    if n == 17 and ints[0] == 4:
        return [ints[1:]]
    if n % 16 == 0:
        return [ints[i:i + 16] for i in range(0, n, 16)]
    if n >= 17 and ints[0] > 0 and n == 1 + ints[0] * 16:
        t = ints[0]
        return [ints[1 + i * 16:1 + (i + 1) * 16] for i in range(t)]
    if n > 16:
        # fall back: take first 16
        return [ints[:16]]
    return [ints]


def run_text(text):
    ints = [int(x) for x in text.replace(",", " ").split()]
    boards = parse_boards(ints)
    return "\n".join(str(solve(b)) for b in boards) + ("\n" if boards else "")


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if in_dir and out_dir:
        os.makedirs(out_dir, exist_ok=True)
        for name in sorted(os.listdir(in_dir)):
            if name.endswith(".in"):
                with open(os.path.join(in_dir, name)) as fh:
                    out = run_text(fh.read())
                with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
                    fh.write(out)
        return
    if os.path.isdir("/input"):
        ins = [n for n in sorted(os.listdir("/input")) if n.endswith(".in")]
        if ins:
            os.makedirs("/output", exist_ok=True)
            for name in ins:
                with open(os.path.join("/input", name)) as fh:
                    out = run_text(fh.read())
                with open(os.path.join("/output", name[:-3] + ".out"), "w") as fh:
                    fh.write(out)
            return
    sys.stdout.write(run_text(sys.stdin.read()))


if __name__ == "__main__":
    main()
