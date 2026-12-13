from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class Clock:
    """Shop clock. Tests freeze it. The running app uses the shop timezone.

    The value is a naive wall time in that zone, which is what the rest of the
    app already stores. A host whose clock is UTC still reports India time when
    the zone is Asia/Kolkata.
    """

    def __init__(self, zone: str = "Asia/Kolkata") -> None:
        self.zone_name = zone
        try:
            self._zone = ZoneInfo(zone)
        except ZoneInfoNotFoundError as error:
            raise RuntimeError(f"SHOP_TIMEZONE {zone!r} is not a valid IANA timezone.") from error
        self._frozen: datetime | None = None

    def freeze(self, moment: datetime) -> None:
        self._frozen = moment.replace(microsecond=0)

    def now(self) -> datetime:
        if self._frozen is not None:
            return self._frozen
        return datetime.now(self._zone).replace(tzinfo=None, microsecond=0)
