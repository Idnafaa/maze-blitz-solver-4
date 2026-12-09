# Solver for the 64-Maze Blitz bounty.
#
# Input:  /input/<id>.in  -- T mazes, each "R C" plus R rows over
#         '.', '#', 'S', 'E'.
# Output: /output/<id>.out -- one line per maze, the shortest
#         4-directional S-to-E step count, or -1 when unreachable.
# Without a mounted /input file the batch is read from stdin and the
# answers written to stdout (the public sample mode).
#
# Strategy per maze, chosen by shape:
#   * no walls at all        -> Manhattan distance, no search;
#   * corridor maze          -> bidirectional Dijkstra over the
#     junction graph, walking one-cell-wide corridors in a tight
#     loop and queueing only junctions;
#   * everything else        -> bidirectional BFS with the grid
#     packed into a single Python int, so one BFS layer costs a few
#     C-speed shifts/masks instead of a Python loop over cells.
# Corridor mazes (perfect / serpentine / spiral) have very long
# answers, which is exactly where layer-by-layer bitset expansion
# loses; open and random-wall mazes have short answers, where the
# bitset wins by a wide margin.

from os import listdir, makedirs

# '#' maps to '0'/0, every other byte to '1'/1.
_BIT_TEXT = bytes(48 if byte == 35 else 49 for byte in range(256))
_OPEN_FLAG = bytes(0 if byte == 35 else 1 for byte in range(256))


def _layered_search(open_mask, stride, start_bit, exit_bit):
    """Bidirectional BFS on a grid packed into one int.

    Rows are joined with a wall column (stride = C + 1) so horizontal
    shifts cannot wrap into the next row.  The two frontiers take
    turns expanding; total layers equal the answer length, and a
    walled-in endpoint simply runs out of frontier.  Seen sets are
    disjoint before each expansion, so the first touch between a new
    layer and the other seen set gives the exact distance: the sum
    of both depths, minus one when the touch is only with layers
    older than the other frontier.
    """
    front = [start_bit, exit_bit]
    seen = [start_bit, exit_bit]
    depth = [0, 0]
    turn = 0
    while front[0] and front[1]:
        side = turn if depth[0] == depth[1] else (0 if depth[0] < depth[1] else 1)
        other = 1 - side
        f = front[side]
        layer = ((f << 1) | (f >> 1) | (f << stride) | (f >> stride))
        layer &= open_mask & ~seen[side]
        depth[side] += 1
        if layer & seen[other]:
            return depth[0] + depth[1] - (0 if layer & front[other] else 1)
        seen[side] |= layer
        front[side] = layer
        turn = other
    return -1


def _corridor_shaped(open_mask, stride, open_cells):
    """True if >85% of open cells have exactly two open neighbours.

    That is the fingerprint of perfect/serpentine/spiral mazes.
    Lightly braided mazes score lower and are faster on the bitset
    engine.  Neighbour masks make this a few big-int operations.
    """
    a = open_mask & (open_mask << 1)
    b = open_mask & (open_mask >> 1)
    c = open_mask & (open_mask << stride)
    d = open_mask & (open_mask >> stride)
    exactly_two = (open_mask & ~(a ^ b ^ c ^ d)
                   & ((a & b) | (c & d) | ((a ^ b) & (c ^ d)))
                   & ~(a & b & c & d))
    return exactly_two.bit_count() * 20 > open_cells * 17


def _junction_search(joined, stride, start, exit_):
    """Bidirectional Dijkstra over junctions, walking corridors.

    Nodes are junction cells (more than one way onward), dead ends,
    S and E; edges are corridors walked cell by cell, always
    following the single way onward until a node is reached.  Each
    direction keeps its own distance table -- the shortest path can
    pass through two neighbouring nodes first discovered from
    opposite ends, so neither search may claim a node exclusively.
    Whenever a node's distance from one origin is set or improves
    while its distance from the other origin is known, their sum is
    a candidate answer.  The search stops when the two queue heads
    cannot beat the best candidate; meeting only at queued nodes,
    never mid-corridor, keeps that rule exact.
    """
    from heapq import heappop, heappush

    border = b'#' * stride
    grid = (border + joined + border).translate(_OPEN_FLAG)
    start += stride
    exit_ += stride
    size = len(grid)
    dist = [[size] * size, [size] * size]
    settled = [bytearray(size), bytearray(size)]
    dist[0][start] = 0
    dist[1][exit_] = 0
    queues = [[(0, start)], [(0, exit_)]]
    best = size
    while queues[0] and queues[1]:
        if queues[0][0][0] + queues[1][0][0] >= best:
            break
        side = 0 if queues[0][0][0] <= queues[1][0][0] else 1
        queue = queues[side]
        my_dist = dist[side]
        their_dist = dist[1 - side]
        my_settled = settled[side]
        base, cell = heappop(queue)
        if my_settled[cell] or base != my_dist[cell]:
            continue
        my_settled[cell] = 1
        for step in (1, -1, stride, -stride):
            if not grid[cell + step]:
                continue
            cur = cell + step
            heading = step
            walked = 1
            while True:
                if cur == start or cur == exit_:
                    ways_on = 2
                    break
                sideways = stride if heading in (1, -1) else 1
                on_a = grid[cur + sideways]
                on_b = grid[cur - sideways]
                ahead = grid[cur + heading]
                ways_on = on_a + on_b + ahead
                if ways_on != 1:
                    break
                if ahead:
                    cur += heading
                elif on_a:
                    heading = sideways
                    cur += sideways
                else:
                    heading = -sideways
                    cur -= sideways
                walked += 1
            here = base + walked
            if here < my_dist[cur] and not my_settled[cur]:
                my_dist[cur] = here
                if ways_on > 1:
                    heappush(queue, (here, cur))
                total = here + their_dist[cur]
                if total < best:
                    best = total
    return best if best < size else -1


def _answer(rows, row_count, col_count):
    stride = col_count + 1
    joined = b'#'.join(rows)
    start = joined.find(b'S')
    exit_ = joined.find(b'E')
    open_mask = int(joined.translate(_BIT_TEXT), 2)
    open_cells = open_mask.bit_count()
    cells = row_count * col_count
    if open_cells == cells:
        sr, sc = divmod(start, stride)
        er, ec = divmod(exit_, stride)
        return abs(sr - er) + abs(sc - ec)
    if (cells - open_cells) * 5 >= cells * 2 and _corridor_shaped(
            open_mask, stride, open_cells):
        return _junction_search(joined, stride, start, exit_)
    width = len(joined)
    return _layered_search(open_mask, stride,
                           1 << (width - 1 - start),
                           1 << (width - 1 - exit_))


def _solve_batch(data):
    if data.startswith(b'\xef\xbb\xbf'):
        data = data[3:]
    tokens = data.split()
    if not tokens:
        return b''
    answers = []
    pos = 1
    for _ in range(int(tokens[0])):
        row_count = int(tokens[pos])
        col_count = int(tokens[pos + 1])
        pos += 2
        rows = tokens[pos:pos + row_count]
        pos += row_count
        answers.append(str(_answer(rows, row_count, col_count)))
    return ('\n'.join(answers) + '\n').encode()


def main():
    try:
        names = [name for name in listdir('/input') if name.endswith('.in')]
    except OSError:
        names = []
    if not names:
        import sys
        sys.stdout.buffer.write(_solve_batch(sys.stdin.buffer.read()))
        return
    for name in names:
        with open('/input/' + name, 'rb') as handle:
            result = _solve_batch(handle.read())
        out_path = '/output/' + name[:-3] + '.out'
        try:
            out = open(out_path, 'wb')
        except OSError:
            makedirs('/output', exist_ok=True)
            out = open(out_path, 'wb')
        with out:
            out.write(result)


if __name__ == '__main__':
    main()
