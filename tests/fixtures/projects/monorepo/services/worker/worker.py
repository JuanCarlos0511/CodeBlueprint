"""Background worker: a Python package inside a JavaScript monorepo."""

import time


class Job:
    def __init__(self, name: str) -> None:
        self.name = name

    def run(self) -> bool:
        return True


def loop(jobs: list[Job], interval: float = 1.0) -> None:
    while True:
        for job in jobs:
            job.run()
        time.sleep(interval)
