"""What a model really reads: tokens, counted with OpenAI's o200k_base vocabulary."""
import tiktoken

ENCODING = tiktoken.get_encoding("o200k_base")


def count_tokens(text: str) -> int:
    # TODO (task count_tokens): return how many tokens the model reads for this text.
    return 0


def pieces(text: str) -> list[str]:
    """The text cut into its tokens, each decoded back to text."""
    return [ENCODING.decode([t]) for t in ENCODING.encode(text)]


def fit_window(messages: list[str], budget: int) -> list[str]:
    # TODO (task fit_window): keep the newest messages whose tokens together fit in the budget, in their original order.
    #   No gaps: once a message does not fit, nothing older is kept.
    return messages
