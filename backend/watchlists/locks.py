import asyncio


class ScanLockRegistry:
    """Prevent overlapping manual and scheduled scans per target."""

    def __init__(self) -> None:
        self._guard = asyncio.Lock()
        self._active: set[str] = set()

    async def try_acquire(self, target_id: str) -> bool:
        async with self._guard:
            if target_id in self._active:
                return False
            self._active.add(target_id)
            return True

    async def release(self, target_id: str) -> None:
        async with self._guard:
            self._active.discard(target_id)

    @property
    def active_target_ids(self) -> set[str]:
        return set(self._active)
