"""Global frame-to-frame association of secondary spray droplets.

The default algorithm follows the collaborator's Hungarian assignment followed by
an absolute 45-pixel distance cutoff. This can change droplet identities and
all derived per-ID reports compared with the historical greedy algorithm.
"""
import math
import numpy as np
from scipy.optimize import linear_sum_assignment


def associate_global_droplets(previous, detected, next_id, max_distance=45.0):
    """Associate all previous/current candidates globally, then enforce cutoff.

    previous: ID -> {'pos': (x, y)} (old tuples are accepted for compatibility)
    detected: ordered list of {'pos': (x, y), ...}
    Returns (active_by_id, next_id). Unmatched detections get new IDs.

    Unlike gated/dummy-column matching, this intentionally replicates the
    collaborator's full rectangular cost matrix and post-assignment threshold.
    """
    if not math.isfinite(max_distance) or max_distance <= 0:
        raise ValueError("Maximum matching distance must be finite and positive.")
    ids = list(previous)
    updated = {}
    matched_indices = set()
    if ids and detected:
        cost = np.zeros((len(ids), len(detected)), dtype=float)
        for i, ident in enumerate(ids):
            prev_data = previous[ident]
            x1, y1 = prev_data['pos'] if isinstance(prev_data, dict) else prev_data
            for j, current in enumerate(detected):
                x2, y2 = current['pos']
                cost[i, j] = math.hypot(x2-x1, y2-y1)
        rows, cols = linear_sum_assignment(cost)
        for i, j in zip(rows, cols):
            if cost[i, j] < max_distance:
                updated[ids[i]] = detected[j]
                matched_indices.add(j)
    for index, current in enumerate(detected):
        if index not in matched_indices:
            updated[next_id] = current
            next_id += 1
    return updated, next_id
