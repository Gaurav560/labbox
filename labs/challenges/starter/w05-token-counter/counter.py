class TokenCounter:
    """Tokens for a counter: priority visitors first, each group first come, first served."""

    def __init__(self) -> None:
        self.next_token = 1

    def issue(self, name: str, priority: bool = False) -> int:
        # TODO (task token_counter): give the visitor the next token, and let them wait
        return 0

    def call(self) -> tuple[int, str] | None:
        # TODO (task token_counter): (token, name) of the visitor who is next, or None
        return None

    def waiting(self) -> int:
        # TODO (task token_counter): how many are waiting, both groups together
        return 0
