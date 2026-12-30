"""
Smart Rail Reservation Table.

Records which running lines and station tracks are booked, and when. Times are
seconds and every interval is half-open.
"""

import bisect
import math
from typing import Dict, List, Tuple

Booking = Tuple[float, float, str, int]  # (start, end, entry station, train id)


class ReservationTable:
    """Bookings of running lines and station tracks, plus planned closures."""

    def __init__(self, safety_margin: float = 180.0):
        """Initializes an empty table with the required headway."""
        self.safety_margin = safety_margin
        self.reservations: Dict[Tuple[str, str, int], List[Booking]] = {}
        self.stays: Dict[Tuple[str, int], List[Tuple[float, float]]] = {}
        self.closed: Dict[object, List[Tuple[float, float]]] = {}
        self._longest: Dict[Tuple[str, str, int], float] = {}
        self._windows: Dict[Tuple[str, int], List[Tuple[float, float]]] = {}

    def reset(self) -> None:
        """Clears every booking and closure."""
        for table in (self.reservations, self.stays, self.closed, self._longest, self._windows):
            table.clear()

    def close(self, key: object, start: float, end: float) -> None:
        """Closes a section (frozenset of its ends) or a station (its name)."""
        self.closed.setdefault(key, []).append((start, end))
        self._windows.clear()

    def get_edge_key(self, u: str, v: str, line: int = 0) -> Tuple[str, str, int]:
        """Canonical key of one running line of a section."""
        return (u, v, line) if u < v else (v, u, line)

    def reserve(self, u: str, v: str, start: float, end: float, train_id: int, line: int = 0) -> None:
        """Books a run from u to v."""
        key = self.get_edge_key(u, v, line)
        bisect.insort(self.reservations.setdefault(key, []), (start, end, u, train_id))
        self._longest[key] = max(self._longest.get(key, 0), end - start)

    def earliest_clear(
        self, u: str, v: str, start: float, duration: float,
        margin: float = None, line: int = 0, blocks: int = 1
    ) -> float:
        """
        Returns start if a run from u to v may begin then, else a later time to retry.

        Opposing trains never share a section. A following train may enter once the
        one ahead has cleared the first signalling block.
        """
        margin = self.safety_margin if margin is None else margin
        key = self.get_edge_key(u, v, line)
        closures = self.closed.get(frozenset((u, v)), ())
        bookings = self.reservations.get(key)
        if not bookings:
            if not closures:
                return start
            bookings = []
        reach = self._longest.get(key, 0) + margin

        clear = start
        while True:
            before = clear
            for low, high in closures:
                if clear < high and clear + duration > low:
                    clear = high
            i = bisect.bisect_left(bookings, (clear - reach,))
            while i < len(bookings) and bookings[i][0] < clear + duration + margin:
                r_start, r_end, entry, _ = bookings[i]
                i += 1
                if entry == u and blocks > 1:
                    ahead = (r_end - r_start) / blocks
                    mine = duration / blocks
                    follows = clear >= r_start + ahead + margin and clear + duration >= r_end + mine + margin
                    leads = r_start >= clear + mine + margin and r_end >= clear + duration + ahead + margin
                    if not (follows or leads):
                        clear = max(r_start + ahead + margin, r_end + mine + margin - duration)
                        clear = math.ceil(clear)
                elif clear < r_end + margin and clear + duration > r_start - margin:
                    clear = r_end + margin
            if clear == before:
                return clear

    def check_conflict(
        self, u: str, v: str, start: float, end: float,
        margin: float = None, line: int = 0, blocks: int = 1
    ) -> bool:
        """True if a run from u to v during [start, end] is not allowed."""
        return self.earliest_clear(u, v, start, end - start, margin, line, blocks) > start

    def occupy(self, station: str, start: float, end: float, track: int = 0) -> None:
        """Books one station track during [start, end)."""
        bisect.insort(self.stays.setdefault((station, track), []), (start, end))
        self._windows.pop((station, track), None)

    def free_windows(self, station: str, track: int = 0) -> List[Tuple[float, float]]:
        """Time windows in which a station track is free."""
        cached = self._windows.get((station, track))
        if cached is None:
            busy = sorted(self.stays.get((station, track), []) + self.closed.get(station, []))
            cached = []
            free_from = -math.inf
            for start, end in busy:
                if start > free_from:
                    cached.append((free_from, start))
                free_from = max(free_from, end)
            cached.append((free_from, math.inf))
            self._windows[(station, track)] = cached
        return cached

    def cleanup_old(self, current_time: int) -> None:
        """Forgets bookings that can no longer affect anything."""
        limit = current_time - self.safety_margin
        for table in (self.reservations, self.stays):
            for key in list(table):
                table[key] = [b for b in table[key] if b[1] > limit]
                if not table[key]:
                    del table[key]
        self._windows.clear()
