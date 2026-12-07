from typing import List, Tuple, Callable, Sequence
import math


Point = Sequence[float]

def euclidean(a: Point, b: Point) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

def greedy_closest_pairs(
    items: List[Point],
    dist: Callable[[Point, Point], float] = euclidean,
) -> List[Tuple[int, int]]:
    """
    Returns a list of index pairs (i, j) that form greedy closest pairs.
    items: list of points (each point can be 1D like [x] or kD like [x,y,...])
    dist: distance function
    """
    n = len(items)
    if n % 2 != 0:
        raise ValueError("N must be even to split into N/2 pairs.")

    remaining = set(range(n))
    pairs: List[Tuple[int, int]] = []

    while remaining:
        rem_list = list(remaining)

        best_i = best_j = None
        best_d = float("inf")

        # Find closest pair among remaining
        for a_idx in range(len(rem_list)):
            i = rem_list[a_idx]
            for b_idx in range(a_idx + 1, len(rem_list)):
                j = rem_list[b_idx]
                d = dist(items[i], items[j])
                if d < best_d:
                    best_d = d
                    best_i, best_j = i, j

        # Record and remove
        pairs.append((best_i, best_j))
        remaining.remove(best_i)
        remaining.remove(best_j)

    return pairs

# Example 1: 1D numbers
vals = [1.0, 2.2, 10.0, 10.3, 5.0, 5.1]
pts_1d = [[x] for x in vals]
print(greedy_closest_pairs(pts_1d))

# # Example 2: 2D points
# pts_2d = [(0,0), (1,1), (10,10), (10.2, 9.9)]
# print(greedy_closest_pairs(pts_2d))

