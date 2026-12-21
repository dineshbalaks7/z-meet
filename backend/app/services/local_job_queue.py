"""Shared single-worker task ownership, queue bounds and graceful cancellation."""

import asyncio


class LocalJobQueue:
    def __init__(self, capacity=16):
        self.capacity = capacity
        self.tasks = {}
        self.semaphore = asyncio.Semaphore(1)

    def schedule(self, key, coroutine):
        if key in self.tasks or len(self.tasks) >= self.capacity:
            coroutine.close()
            raise OverflowError("Local background queue is full or job is active")
        task = asyncio.create_task(coroutine, name=f"local-job:{key}")
        self.tasks[key] = task
        task.add_done_callback(lambda done: self.tasks.pop(key, None))
        return task

    async def close(self):
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
