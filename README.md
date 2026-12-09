# 64-Maze Blitz: Fastest Python Solver Wins

![make.fun bounty](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)
![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Idnafaa/maze-blitz-solver-4/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Idnafaa/maze-blitz-solver-4/reward.svg)

Entry for the make.fun bounty [64-Maze Blitz: Fastest Python Solver Wins](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142).

`main.py` (Python 3.13, standard library only) reads a batch of up to 64
mazes from `/input/<id>.in` and writes, for each maze, the minimum number
of 4-directional steps from `S` to `E` (or `-1` if unreachable) to
`/output/<id>.out`. With no `/input` file mounted it falls back to
stdin/stdout, so the public sample works as
`python3 main.py < sample.txt`.

## Approach

The engine is picked per maze by shape:

- **Bit-parallel bidirectional BFS** — the grid is packed into a single
  Python int, so expanding one BFS layer is a few C-speed shifts and
  masks. Best when the answer is short relative to the grid (open,
  random-wall, room and cave mazes); alternating frontiers also let a
  walled-in `S` or `E` run out of frontier in a few layers.
- **Corridor-walking bidirectional Dijkstra** — for one-cell-wide
  corridor mazes (perfect, serpentine, spiral) whose answers run to
  thousands of steps. The search runs on the junction graph: corridors
  are walked cell by cell and only junction cells are queued.
- A wall-free maze is answered directly with the Manhattan distance.

The picker counts degree-2 open cells with bitset neighbour masks
(corridor-shaped above 85%). Parsing is one `bytes.split()`, tolerant of
a BOM and CRLF endings.

Verified against a reference BFS on thousands of fuzz cases (random
walls at many densities, perfect/braided, serpentine, rooms, enclosed
pockets, thin 2x120 / 120x2, lattice, open and unreachable mazes) with
zero mismatches, and against the kit's public examples including the
40-maze practice pack.

---

Built with [make.fun](https://make.fun/?ref=01tnmm85) — referral `01tnmm85`.
