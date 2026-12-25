from collections import deque


class TokenCounter:
    """Tokens for a counter: priority visitors first, each group first come, first served."""

    def __init__(self) -> None:
        self.next_token = 1
        self.first: deque = deque()  # (token, name) of the visitors with priority
        self.others: deque = deque()

    def issue(self, name: str, priority: bool = False) -> int:
        token = self.next_token
        self.next_token += 1
        if priority:
            self.first.append((token, name))
        else:
            self.others.append((token, name))
        return token

    def call(self) -> tuple[int, str] | None:
        if self.first:
            return self.first.popleft()
        if self.others:
            return self.others.popleft()
        return None

    def waiting(self) -> int:
        return len(self.first) + len(self.others)
