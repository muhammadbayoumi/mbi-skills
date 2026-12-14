"""The tiny model the builder skeleton's tests build a page from: one row of bars, set
evenly across a beam inside its link."""
import math

COVER_MM = 40
LINK_MM = 10


def clear_gap_mm(width_mm, bars, bar_mm):
    """The clear gap between two neighbouring bars."""
    inside = width_mm - 2 * (COVER_MM + LINK_MM)
    return (inside - bars * bar_mm) / (bars - 1)


def area_mm2(bars, bar_mm):
    """The steel area of the row."""
    return bars * math.pi * bar_mm ** 2 / 4
