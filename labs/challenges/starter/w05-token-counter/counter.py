class TokenCounter:
    """Tokens for a counter: priority visitors first, each group first come, first served."""

    def __init__(self) -> None:
        self.next_token = 1

    def issue(self, name: str, priority: bool = False) -> int:
        # TODO (task token_counter): give the next token number and queue the visitor
        return 0

    def call(self):
        # TODO (task token_counter): (token, name) of the next visitor, priority first, or None
        return None

    def waiting(self) -> int:
        # TODO (task token_counter): how many are waiting
        return 0
