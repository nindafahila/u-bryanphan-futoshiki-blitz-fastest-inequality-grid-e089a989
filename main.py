"""Futoshiki solver: bitmask domains, bound propagation, MRV search.

Each cell carries a bitmask of the values it can still take (bit v set
means value v is possible).  Three deductions run to a fixed point:

* a cell pinned to one value removes that value from its row/column;
* an inequality a < b trims b to values above a's smallest possible
  value and a to values below b's largest, so bounds travel through
  empty cells along inequality chains (the initial domains already
  respect each cell's longest chain below/above it);
* a value that fits in only one cell of a row or column (a hidden
  single, found with once/twice mask arithmetic) is placed there.

Search then branches on the undecided cell with fewest values left,
ties broken by inequality degree.  At the root, when many cells are
still open, each candidate value is probed once: a value whose
placement contradicts itself under the deductions above is deleted
before searching, which collapses the minimal-clue puzzles.
"""

import os
import sys

# ABOVE[v] = mask of values > v, BELOW[v] = mask of values < v.
ABOVE = [0] * 10
BELOW = [0] * 10
for _v in range(10):
    ABOVE[_v] = sum(1 << u for u in range(_v + 1, 10))
    BELOW[_v] = sum(1 << u for u in range(1, _v))

_PEERS = {}


def peers_for(n):
    """Row+column neighbours of every cell, cached per grid size."""
    got = _PEERS.get(n)
    if got is None:
        got = []
        for r in range(n):
            for c in range(n):
                cell = r * n + c
                got.append(
                    [r * n + k for k in range(n) if k != c]
                    + [k * n + c for k in range(n) if k != r]
                )
        _PEERS[n] = got
    return got


class Puzzle:
    __slots__ = ("n", "peers", "units", "greater", "smaller", "degree")

    def __init__(self, n, inequalities):
        self.n = n
        self.peers = peers_for(n)
        self.units = (
            [[r * n + c for c in range(n)] for r in range(n)]
            + [[r * n + c for r in range(n)] for c in range(n)]
        )
        self.greater = [[] for _ in range(n * n)]  # cells that must exceed me
        self.smaller = [[] for _ in range(n * n)]  # cells that must be below me
        for a, b in inequalities:  # a < b
            self.greater[a].append(b)
            self.smaller[b].append(a)
        self.degree = [
            len(self.greater[i]) + len(self.smaller[i]) for i in range(n * n)
        ]

    def initial_domains(self, givens):
        n = self.n
        full = (1 << (n + 1)) - 2  # bits 1..n
        # Longest inequality chain ending / starting at each cell gives
        # a hard floor / ceiling: a cell with k cells forced below it
        # is at least k+1, with k forced above it at most n-k.
        floor = [0] * (n * n)
        ceil = [0] * (n * n)

        def depth(cell, links, memo):
            if memo[cell]:
                return memo[cell]
            memo[cell] = 1  # guard; the graph is acyclic (unique solution)
            best = 0
            for nxt in links[cell]:
                best = max(best, depth(nxt, links, memo))
            memo[cell] = best + 1
            return memo[cell]

        dom = []
        for cell in range(n * n):
            lo = depth(cell, self.smaller, floor)
            hi = n + 1 - depth(cell, self.greater, ceil)
            mask = full & ABOVE[lo - 1] & BELOW[hi + 1]
            given = givens[cell]
            if given:
                mask &= 1 << given
            dom.append(mask)
        return dom

    def propagate(self, dom, seeds):
        """Run singleton + inequality deductions; False on contradiction."""
        stack = list(seeds)
        queued = bytearray(len(dom))
        for cell in stack:
            queued[cell] = 1
        peers, greater, smaller = self.peers, self.greater, self.smaller
        while stack:
            cell = stack.pop()
            queued[cell] = 0
            mask = dom[cell]
            if mask == 0:
                return False
            if mask & (mask - 1) == 0:  # pinned: peers lose this value
                for peer in peers[cell]:
                    if dom[peer] & mask:
                        dom[peer] &= ~mask
                        if dom[peer] == 0:
                            return False
                        if not queued[peer]:
                            queued[peer] = 1
                            stack.append(peer)
            low = (mask & -mask).bit_length() - 1
            high = mask.bit_length() - 1
            for big in greater[cell]:  # big > cell >= low
                trimmed = dom[big] & ABOVE[low]
                if trimmed != dom[big]:
                    if trimmed == 0:
                        return False
                    dom[big] = trimmed
                    if not queued[big]:
                        queued[big] = 1
                        stack.append(big)
            for small in smaller[cell]:  # small < cell <= high
                trimmed = dom[small] & BELOW[high]
                if trimmed != dom[small]:
                    if trimmed == 0:
                        return False
                    dom[small] = trimmed
                    if not queued[small]:
                        queued[small] = 1
                        stack.append(small)
        return True

    def hidden_singles(self, dom):
        """Place values that fit in one cell of a unit; repeat via caller.

        Returns the list of cells changed, or None on contradiction.
        """
        changed = []
        for unit in self.units:
            once = twice = placed = 0
            for cell in unit:
                mask = dom[cell]
                twice |= once & mask
                once |= mask
                if mask & (mask - 1) == 0:
                    placed |= mask
            if once != (1 << (self.n + 1)) - 2:
                return None  # some value fits nowhere in this unit
            singles = once & ~twice & ~placed
            while singles:
                bit = singles & -singles
                singles ^= bit
                for cell in unit:
                    if dom[cell] & bit:
                        dom[cell] = bit
                        changed.append(cell)
                        break
        return changed

    def settle(self, dom, seeds):
        """Propagate + hidden singles until nothing moves."""
        while True:
            if not self.propagate(dom, seeds):
                return False
            seeds = self.hidden_singles(dom)
            if seeds is None:
                return False
            if not seeds:
                return True

    def search(self, dom):
        # Pick the undecided cell with fewest candidates (MRV),
        # most-constrained first on ties.
        best, best_size, best_degree = -1, 99, -1
        for cell, mask in enumerate(dom):
            size = mask.bit_count()
            if 1 < size < best_size or (
                size == best_size and self.degree[cell] > best_degree
            ):
                best, best_size, best_degree = cell, size, self.degree[cell]
                if size == 2 and best_degree >= 4:
                    break
        if best == -1:
            return dom  # every cell pinned
        mask = dom[best]
        while mask:
            bit = mask & -mask
            mask ^= bit
            trial = dom[:]
            trial[best] = bit
            if self.settle(trial, [best]):
                solved = self.search(trial)
                if solved is not None:
                    return solved
        return None

    def solve(self, givens):
        dom = self.initial_domains(givens)
        if not self.settle(dom, range(len(dom))):
            return None
        open_cells = [c for c, m in enumerate(dom) if m & (m - 1)]
        if len(open_cells) > self.n * 2:
            # Root probing: delete values that contradict themselves.
            for cell in open_cells:
                mask = dom[cell]
                if mask & (mask - 1) == 0:
                    continue
                keep = mask
                probe = mask
                while probe:
                    bit = probe & -probe
                    probe ^= bit
                    trial = dom[:]
                    trial[cell] = bit
                    # Propagation alone is the cheap contradiction test;
                    # hidden singles run again once probing finishes.
                    if not self.propagate(trial, [cell]):
                        keep &= ~bit
                if keep == 0:
                    return None
                if keep != mask:
                    dom[cell] = keep
                    if not self.settle(dom, [cell]):
                        return None
        return self.search(dom)


def run(data):
    numbers = list(map(int, data.split()))
    if not numbers:
        return b""
    pos = 1
    out_lines = []
    for _ in range(numbers[0]):
        n, k = numbers[pos], numbers[pos + 1]
        pos += 2
        givens = numbers[pos:pos + n * n]
        pos += n * n
        inequalities = []
        for _ in range(k):
            r1, c1, r2, c2 = numbers[pos:pos + 4]
            pos += 4
            inequalities.append((r1 * n + c1, r2 * n + c2))
        solved = Puzzle(n, inequalities).solve(givens)
        for r in range(n):
            row = solved[r * n:(r + 1) * n]
            out_lines.append(
                " ".join(str(mask.bit_length() - 1) for mask in row)
            )
    return ("\n".join(out_lines) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if in_dir and os.path.isdir(in_dir):
        names = [name for name in os.listdir(in_dir) if name.endswith(".in")]
        if names:
            os.makedirs(out_dir or "/output", exist_ok=True)
            for name in names:
                with open(os.path.join(in_dir, name), "rb") as fh:
                    answer = run(fh.read())
                target = os.path.join(
                    out_dir or "/output", name[:-3] + ".out"
                )
                with open(target, "wb") as fh:
                    fh.write(answer)
            return
    if os.path.isdir("/input"):
        names = [name for name in os.listdir("/input") if name.endswith(".in")]
        if names:
            os.makedirs("/output", exist_ok=True)
            for name in names:
                with open(os.path.join("/input", name), "rb") as fh:
                    answer = run(fh.read())
                with open(os.path.join("/output", name[:-3] + ".out"), "wb") as fh:
                    fh.write(answer)
            return
    sys.stdout.buffer.write(run(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
