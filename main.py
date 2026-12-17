"""Futoshiki Blitz solver.

Reads a batch of Futoshiki puzzles from the single file in /input and
writes the solved grids to the matching file in /output.  When /input
does not exist (running by hand, as in the brief's sample command) it
reads standard input and writes standard output instead.

Method: each cell keeps a bitmask of its still-possible values.
A work queue propagates every shrinkage: a cell reduced to one value
removes that value from its row and column, and an inequality a < b
trims b to values above a's smallest possible value and a to values
below b's largest possible value, so bounds travel through empty
cells along inequality chains.  After the queue drains, hidden
singles are looked for in every row and column (a value that fits in
only one cell of the unit goes there), which can restart propagation.
Search branches on the undecided cell with the fewest values left
(ties broken by the cell in the most inequalities), trying its
largest value first and copying the mask list for each branch.
"""

import os
import sys

# Per-size tables, built once and reused for every puzzle of that size:
# peers[i] = row/column mates of cell i, units = all rows and columns.
_TABLES = {}


def tables(n):
    t = _TABLES.get(n)
    if t is None:
        peers = []
        for r in range(n):
            for c in range(n):
                ps = [r * n + cc for cc in range(n) if cc != c]
                ps += [rr * n + c for rr in range(n) if rr != r]
                peers.append(tuple(ps))
        units = [tuple(r * n + c for c in range(n)) for r in range(n)]
        units += [tuple(r * n + c for r in range(n)) for c in range(n)]
        t = (tuple(peers), tuple(units))
        _TABLES[n] = t
    return t


class Solver:
    __slots__ = ("n", "nn", "full", "peers", "units", "gt", "lt", "degree")

    def __init__(self, n, gt, lt):
        self.n = n
        self.nn = n * n
        self.full = (1 << n) - 1
        self.peers, self.units = tables(n)
        self.gt = gt  # gt[i]: cells that must hold a larger value than i
        self.lt = lt  # lt[i]: cells that must hold a smaller value than i
        self.degree = [len(gt[i]) + len(lt[i]) for i in range(self.nn)]

    def propagate(self, dom, stack):
        """Drain the work queue; return False on a contradiction."""
        peers = self.peers
        gt = self.gt
        lt = self.lt
        inq = bytearray(self.nn)
        for i in stack:
            inq[i] = 1
        while stack:
            i = stack.pop()
            inq[i] = 0
            m = dom[i]
            if m == 0:
                return False
            if m & (m - 1) == 0:  # single value: leave row and column
                keep = ~m
                for p in peers[i]:
                    pm = dom[p]
                    if pm & m:
                        pm &= keep
                        if pm == 0:
                            return False
                        dom[p] = pm
                        if not inq[p]:
                            inq[p] = 1
                            stack.append(p)
            # Inequalities: neighbours above i must exceed i's minimum,
            # neighbours below i must stay under i's maximum.
            above = ~((1 << (m & -m).bit_length()) - 1)
            for j in gt[i]:
                jm = dom[j]
                nj = jm & above
                if nj != jm:
                    if nj == 0:
                        return False
                    dom[j] = nj
                    if not inq[j]:
                        inq[j] = 1
                        stack.append(j)
            below = (1 << (m.bit_length() - 1)) - 1
            for j in lt[i]:
                jm = dom[j]
                nj = jm & below
                if nj != jm:
                    if nj == 0:
                        return False
                    dom[j] = nj
                    if not inq[j]:
                        inq[j] = 1
                        stack.append(j)
        return True

    def settle(self, dom, stack):
        """Propagate, then apply hidden singles until neither fires."""
        full = self.full
        while True:
            if not self.propagate(dom, stack):
                return False
            assign = {}
            for unit in self.units:
                once = 0
                twice = 0
                for i in unit:
                    m = dom[i]
                    twice |= once & m
                    once |= m
                if once != full:
                    return False  # some value fits nowhere in this unit
                singles = once & ~twice
                while singles:
                    bit = singles & -singles
                    singles ^= bit
                    for i in unit:
                        if dom[i] & bit:
                            if dom[i] != bit:
                                prev = assign.get(i)
                                if prev is not None and prev != bit:
                                    return False
                                assign[i] = bit
                            break
            if not assign:
                return True
            stack = []
            for i, bit in assign.items():
                dom[i] = bit
                stack.append(i)

    def search(self, dom):
        """Return a solved domain list, or None. dom is already settled."""
        best = -1
        best_key = None
        degree = self.degree
        for i, m in enumerate(dom):
            c = m.bit_count()
            if c > 1:
                key = (c, -degree[i])
                if best_key is None or key < best_key:
                    best_key = key
                    best = i
        if best < 0:
            return dom
        m = dom[best]
        bits = []
        while m:
            bit = m & -m
            m ^= bit
            bits.append(bit)
        for bit in reversed(bits):
            child = dom[:]
            child[best] = bit
            if self.settle(child, [best]):
                solved = self.search(child)
                if solved is not None:
                    return solved
        return None

    def solve(self, givens):
        full = self.full
        dom = [full] * self.nn
        for i, v in enumerate(givens):
            if v:
                dom[i] = 1 << (v - 1)
        if not self.settle(dom, list(range(self.nn))):
            return None
        return self.search(dom)


def solve_batch(data):
    nums = list(map(int, data.split()))
    pos = 0
    t = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        nn = n * n
        givens = nums[pos:pos + nn]
        pos += nn
        gt = [[] for _ in range(nn)]
        lt = [[] for _ in range(nn)]
        for _ in range(k):
            a = nums[pos] * n + nums[pos + 1]
            b = nums[pos + 2] * n + nums[pos + 3]
            pos += 4
            gt[a].append(b)
            lt[b].append(a)
        dom = Solver(n, gt, lt).solve(givens)
        # Every puzzle has exactly one solution, so dom is never None.
        for r in range(n):
            base = r * n
            out_lines.append(
                " ".join(str(dom[base + c].bit_length()) for c in range(n))
            )
    return "\n".join(out_lines) + "\n"


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = [f for f in os.listdir(in_dir) if f.endswith(".in")]
    except OSError:
        names = []
    if names:
        name = sorted(names)[0]
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
        result = solve_batch(data)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
            fh.write(result)
    else:
        sys.stdout.write(solve_batch(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
