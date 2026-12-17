# Futoshiki Blitz: Fastest Inequality Grid Solver

Entry for the make.fun bounty
`u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989`.

`main.py` (Python 3.13, standard library only) reads a batch of
Futoshiki puzzles from the single `.in` file in `/input` (or
`$MAKEFUN_INPUT_DIR`) and writes the solved grids to the matching
`.out` file in `/output` (or `$MAKEFUN_OUTPUT_DIR`). Run by hand with
no `/input`, it reads standard input and writes standard output, as in
the brief's sample command.

Each cell keeps a bitmask of its still-possible values. A work queue
propagates every shrinkage: a cell reduced to one value removes that
value from its row and column, and an inequality `a < b` trims `b` to
values above `a`'s smallest possible value and `a` to values below
`b`'s largest possible value, so bounds travel through empty cells
along inequality chains. After the queue drains, hidden singles are
looked for in every row and column (a value that fits in only one
cell of the unit goes there), which can restart propagation. Search
branches on the undecided cell with the fewest values left, ties
broken by the cell in the most inequalities, trying its largest
value first.

[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/nindafahila/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/rank.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
[![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/nindafahila/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/reward.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)

Bounty page: https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989
