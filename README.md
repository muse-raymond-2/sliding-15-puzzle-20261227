[![make.fun](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/muse-raymond-2/sliding-15-puzzle-20261227/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/muse-raymond-2/sliding-15-puzzle-20261227/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

# Sliding 15-Puzzle — Fastest Optimal Solver (Python)

Given a solvable 4x4 15-puzzle board (16 ints, 0 = blank, goal 1..15, 0),
prints the minimum number of single-tile slides.

Algorithm: IDA* with Manhattan distance + admissible linear-conflict
heuristic. Lazy row/column pattern tables (4 tiles packed into 16 bits)
give each line's heuristic contribution; only the 3 lines touched by a
move are recomputed. Moves are ordered by resulting heuristic, backtracking
is pruned, and a per-iteration transposition table cuts duplicate states.

## Run

```sh
python3 main.py < sample.txt   # prints 9
```

Reads stdin and writes stdout, unless `MAKEFUN_INPUT_DIR` /
`MAKEFUN_OUTPUT_DIR` are set (or `/input` exists), in which case each
`<id>.in` file is solved into `<id>.out`.
