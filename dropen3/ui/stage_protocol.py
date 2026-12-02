"""Selection stage navigation is distinct from video frame navigation."""

STAGE_PREVIOUS = -3
STAGE_NEXT = -4


def stage_direction(key):
    if key == STAGE_PREVIOUS:
        return -1
    if key == STAGE_NEXT:
        return 1
    return 0
