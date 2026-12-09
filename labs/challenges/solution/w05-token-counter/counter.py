from collections import deque


class TokenCounter:
    """Tokens for a counter: priority visitors first, each group first come, first served."""

    def __init__(self) -> None:
        self.next_token = 1
        self.priority: deque = deque()
        self.general: deque = deque()

    def issue(self, name: str, priority: bool = False) -> int:
        token = self.next_token
        self.next_token += 1
        (self.priority if priority else self.general).append((token, name))
        return token

    def call(self):
        if self.priority:
            return self.priority.popleft()
        if self.general:
            return self.general.popleft()
        return None

    def waiting(self) -> int:
        return len(self.priority) + len(self.general)
