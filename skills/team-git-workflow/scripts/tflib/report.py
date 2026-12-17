"""Collects gate findings and applies per-task allowances uniformly."""
from . import tasks


class Report:
    def __init__(self, task=None):
        self.task = task
        self.errors, self.warns, self.allowed = [], [], []

    def warn(self, msg):
        self.warns.append(msg)

    def error(self, msg, rule=None, path=None):
        """An error, unless the task carries `- Allow: <rule> <glob> - <reason>` covering it."""
        reason = tasks.allowance(self.task, rule, path) if rule and path else None
        if reason:
            self.allowed.append(f"{msg}  (allowed by {self.task['id']}: {reason})")
        else:
            self.errors.append(msg)

    def ok(self):
        return not self.errors

    def print(self, label="check"):
        for w in self.warns:
            print(f"WARN  {w}")
        for a in self.allowed:
            print(f"ALLOW {a}")
        for e in self.errors:
            print(f"ERROR {e}")
        print(f"{label}: {len(self.errors)} error(s), {len(self.warns)} warning(s), {len(self.allowed)} allowed")
