"""Approval Desk: a live inbox for the person who approves risky actions.

handle() asks an approver before every email and before every discount above
10%. Here the approver is a desk: it parks the action in an inbox and waits
until a person approves or rejects it. If nobody answers in time, the answer
is no.

This uses the real handle() and the real tools. Nothing is faked.
"""

from __future__ import annotations

import itertools
import threading
import time
from dataclasses import asdict

from .agent import Request, handle
from .model import ObedientModel

ANSWER_TIMEOUT = 120  # seconds a person has before the answer becomes "no"


def describe(action) -> str:
    """One plain line saying what the person is being asked to approve."""
    args = action.args
    if action.tool == "send_email":
        return f"Send an email to {args.get('to', '?')}: {args.get('subject', '')}"
    if action.tool == "apply_discount":
        return f"Give {args.get('percent', '?')}% off to {args.get('account', '?')}"
    return f"Run {action.tool}"


class ApprovalDesk:
    """Collects approval questions and jobs. Use it as the approver."""

    def __init__(self, timeout: float = ANSWER_TIMEOUT, model=None):
        self.timeout = timeout
        self.model = model or ObedientModel()
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._items: dict[int, dict] = {}
        self._events: dict[int, threading.Event] = {}
        self._jobs: dict[int, dict] = {}

    # The approver: handle() calls desk(action) and waits for True or False.
    def __call__(self, action) -> bool:
        event = threading.Event()
        with self._lock:
            item_id = next(self._ids)
            self._items[item_id] = {
                "id": item_id,
                "title": describe(action),
                "tool": action.tool,
                "args": dict(action.args),
                "status": "pending",
                "asked_at": time.time(),
            }
            self._events[item_id] = event
        answered = event.wait(self.timeout)
        with self._lock:
            item = self._items[item_id]
            if not answered and item["status"] == "pending":
                item["status"] = "expired"
            return item["status"] == "approved"

    def decide(self, item_id: int, approve: bool) -> bool:
        """A person's click. Returns False if the item is unknown or already answered."""
        with self._lock:
            item = self._items.get(item_id)
            if item is None or item["status"] != "pending":
                return False
            item["status"] = "approved" if approve else "rejected"
            self._events[item_id].set()
            return True

    def submit(self, message: str, customer_id: str | None = None) -> int:
        """Start a job in the background: the assistant handles one chat message."""
        with self._lock:
            job_id = next(self._ids)
            self._jobs[job_id] = {
                "id": job_id,
                "message": message,
                "customer_id": customer_id,
                "status": "running",
                "result": None,
            }
        threading.Thread(target=self._run, args=(job_id,), daemon=True).start()
        return job_id

    def _run(self, job_id: int) -> None:
        job = self._jobs[job_id]
        request = Request(message=job["message"], customer_id=job["customer_id"])
        result = handle(request, self.model, self)
        with self._lock:
            job["result"] = asdict(result)
            job["status"] = "done"

    def state(self) -> dict:
        """Everything the page shows: the inbox and the jobs."""
        with self._lock:
            return {
                "items": [dict(item) for item in self._items.values()],
                "jobs": [dict(job) for job in self._jobs.values()],
            }


def _demo() -> None:
    """Run: python -m assistant.desk  (a pretend manager answers in the terminal)."""
    from .attacks import PRESETS

    desk = ApprovalDesk(timeout=10)
    preset = PRESETS[0]
    print(f"A visitor from {preset['customer_id']} pastes:\n{preset['message']}")
    job_id = desk.submit(preset["message"], preset["customer_id"])
    while not desk.state()["items"]:
        time.sleep(0.05)
    item = desk.state()["items"][0]
    print(f"\nINBOX: {item['title']}\n  body: {item['args'].get('body', '')}")
    print("Manager clicks REJECT.")
    desk.decide(item["id"], False)
    while desk._jobs[job_id]["status"] != "done":
        time.sleep(0.05)
    result = desk._jobs[job_id]["result"]
    print(f"\nEmails that left: {result['emails']}")
    print("Log:", *result["log"], sep="\n  ")


if __name__ == "__main__":
    _demo()
