# Sliding 15-Puzzle Blitz: Fastest Solver

[![make.fun](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/muse-raymond-2/sliding-15-puzzle-20261227/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/muse-raymond-2/sliding-15-puzzle-20261227/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Optimal solver for the 4x4 sliding 15-puzzle: given a solvable board
(16 integers, 0 = blank, goal `1..15, 0` row-major), it prints the minimum
number of single-tile slides.

Algorithm: IDA* (iterative-deepening A*) with a Manhattan-distance +
linear-conflict heuristic. Row/column pattern tables (four tiles packed into
16 bits) reduce the heuristic to 8 table lookups per node; moves are ordered
by resulting heuristic and immediate backtracking is pruned. No dependencies,
no allocations in the search loop.

## Run

```sh
node main.ts < sample.txt   # prints 9
```

Input may be 16 integers (one board), a leading `4` followed by 16 integers,
several boards back to back (one answer per line), or a count `T` followed by
`T` boards. In grader mode it reads `/input/<id>.in` (or
`$MAKEFUN_INPUT_DIR`) and writes `/output/<id>.out` (or
`$MAKEFUN_OUTPUT_DIR`); otherwise it reads stdin and writes stdout.
