"""Hidden check for one challenge: the token counter. Here stand a right class, the typical slips and what to try; class_check.py plays it
all with the learner's class and says what went wrong."""
from class_check import Play, check_class, grows


class TokenCounter:
    def __init__(self):
        self.token, self.first, self.others = 0, [], []

    def issue(self, name, priority=False):
        self.token += 1
        self.queue(priority).append((self.token, name))
        return self.token

    def call(self):
        return (self.first or self.others).pop(0) if self.waiting() else None

    def waiting(self):
        return len(self.first) + len(self.others)

    def queue(self, priority):
        return self.first if priority else self.others


# ---------- what people typically get wrong: one slip each, and everything else right ----------

class NoPriority(TokenCounter):
    def queue(self, priority):
        return self.others


class OthersFirst(TokenCounter):
    def queue(self, priority):
        return self.others if priority else self.first


class LastFirst(TokenCounter):
    def call(self):
        return (self.first or self.others).pop() if self.waiting() else None


class LastPriorityFirst(TokenCounter):
    def call(self):
        return self.first.pop() if self.first else super().call()


class LastOtherFirst(TokenCounter):
    def call(self):
        return super().call() if self.first or not self.others else self.others.pop()


class InTurn(TokenCounter):
    """One of these, one of those."""
    turn = True  # the next one may have priority

    def call(self):
        queue = (self.first if self.turn else self.others) or self.first or self.others
        self.turn = not self.turn
        return queue.pop(0) if queue else None


class ByName(TokenCounter):
    def call(self):
        queue = self.first or self.others
        queue.sort(key=lambda visitor: visitor[1])
        return queue.pop(0) if queue else None


class OneOfEachName(TokenCounter):
    def issue(self, name, priority=False):
        token = super().issue(name, priority)
        queue = self.queue(priority)
        at = next(i for i, visitor in enumerate(queue) if visitor[1] == name)
        queue[at] = queue[-1]
        if at < len(queue) - 1:
            queue.pop()
        return token


class TwoRows(TokenCounter):
    def __init__(self):
        super().__init__()
        self.rows = {True: 0, False: 0}

    def issue(self, name, priority=False):
        self.rows[bool(priority)] += 1
        self.queue(priority).append((self.rows[bool(priority)], name))
        return self.rows[bool(priority)]


class FromTheLength(TokenCounter):
    def issue(self, name, priority=False):
        self.token = self.waiting()
        return super().issue(name, priority)


class FromZero(TokenCounter):
    def __init__(self):
        super().__init__()
        self.token = -1


class GivesTheNext(TokenCounter):
    def issue(self, name, priority=False):
        return super().issue(name, priority) + 1


class BeginsAgain(TokenCounter):
    def call(self):
        visitor = super().call()
        if visitor is None:
            self.token = 0
        return visitor


class BeginsAgainAtOnce(TokenCounter):
    def call(self):
        visitor = super().call()
        if not self.waiting():
            self.token = 0
        return visitor


class StaysInTheQueue(TokenCounter):
    def call(self):
        return (self.first or self.others)[0] if self.waiting() else None


class EmptyIsAnError(TokenCounter):
    def call(self):
        return (self.first or self.others).pop(0)


class CountsEverybody(TokenCounter):
    def waiting(self):
        return self.token

    def call(self):
        return (self.first or self.others).pop(0) if self.first or self.others else None


class CountsTheOthers(TokenCounter):
    def waiting(self):
        return len(self.others)

    def call(self):
        return (self.first or self.others).pop(0) if self.first or self.others else None


class CountsTheFirst(CountsTheOthers):
    def waiting(self):
        return len(self.first)


class CallsWhileCounting(TokenCounter):
    def waiting(self):
        n = len(self.first) + len(self.others)
        self.first, self.others = [], []
        return n

    def call(self):
        return (self.first or self.others).pop(0) if self.first or self.others else None


LAST = ("Who came first is served first, and your queue hands out the newest one. New visitors stand at the right end, and pop() takes from there "
        "too: popleft() takes from the left.")
SLIPS = [
    (NoPriority, "Your counter calls everybody in the order of the tokens. priority is True for visitors who are served before all the others."),
    (OthersFirst, "Your counter calls the others before the priority visitors. (When values are put in order, False comes before True.)"),
    (LastFirst, LAST),
    (LastPriorityFirst, "Among the priority visitors, the one who came first goes first too. Yours calls the newest of them."),
    (LastOtherFirst, "Among the visitors without priority, the one who came first goes first. Yours calls the newest of them."),
    (InTurn, "Your counter takes the two groups in turn. As long as a priority visitor is waiting, nobody else is called."),
    (ByName, "Within a group, the first to come is the first to go, and your counter goes by the name. When pairs or heaps are put in order, what stands first in "
             "them decides: let that be the token."),
    (OneOfEachName, "Two visitors can have the same name, and in a dictionary under that name the second takes the place of the first. The token is "
                    "what nobody shares."),
    (TwoRows, "Two visitors have the same number now. Both groups get their tokens from one row of numbers."),
    (FromTheLength, "After a call, your next number is one that was given out already. The numbers only count up, however many people are waiting."),
    (FromZero, "The first token is 1. Yours begin at 0."),
    (GivesTheNext, "issue gives back the number of the next visitor. This one needs the number that was theirs, from before you counted on."),
    (BeginsAgain, "When nobody is waiting, your numbers begin again at 1. They go on counting: no number is given out twice."),
    (BeginsAgainAtOnce, "When nobody is waiting, your numbers begin again at 1. They go on counting: no number is given out twice."),
    (StaysInTheQueue, "call looks at the first visitor and leaves them in the queue, so the same one is called again and again."),
    (EmptyIsAnError, "Nobody is waiting, and at an office that happens every day. It is no error: the answer is None. Ask before you take somebody out."),
    (CountsEverybody, "waiting counts everybody who ever got a token. Whoever was called is not waiting any more."),
    (CountsTheOthers, "waiting counts only the visitors without priority. Both groups are waiting."),
    (CountsTheFirst, "waiting counts only the visitors with priority. Both groups are waiting."),
    (CallsWhileCounting, "waiting only counts. Yours takes the visitors out while it does so, and then nobody is left to be called."),
]

PLAYS = [
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Kamala", priority=True)', 't.issue("Sunil")', "t.waiting()",
         tip="Everybody gets the next number, and all three are waiting."),
    Play("t = TokenCounter()", 't.issue("Ravi")', "t.call()", "t.waiting()", tip="Ravi has token 1. After the call, nobody is waiting."),
    Play("t = TokenCounter()", "t.call()", "t.waiting()", tip="Nobody has come yet."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Kamala", priority=True)', 't.issue("Sunil")', 't.issue("Gopal", priority=True)',
         "t.call()", "t.call()", "t.call()", "t.call()", "t.call()", tip="First Kamala and Gopal, who have priority, and then Ravi and Sunil."),
    Play("t = TokenCounter()", 't.issue("Sunil")', 't.issue("Ravi")', "t.call()", "t.call()", tip="Sunil came first."),
    Play("t = TokenCounter()", 't.issue("Meera", priority=True)', 't.issue("Gopal", priority=True)', "t.call()", "t.call()",
         tip="Both have priority, and Meera came first."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Sunil")', "t.call()", 't.issue("Meera")', "t.call()", "t.call()",
         tip="1 and 2 have been given out, so Meera gets 3."),
    Play("t = TokenCounter()", 't.issue("Ravi")', "t.call()", 't.issue("Meera")', tip="1 has been given out already, so Meera gets 2."),
    Play("t = TokenCounter()", 't.issue("Ravi")', "t.call()", "t.call()", 't.issue("Meera")', tip="1 has been given out already, so Meera gets 2."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Ravi")', "t.waiting()", "t.call()", "t.call()", tip="Two visitors, who happen to have the same name."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Kamala", priority=True)', "t.waiting()", "t.waiting()", "t.call()", "t.waiting()",
         tip="Two were waiting, and one of them has been called."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Sunil")', "t.call()", 't.issue("Kamala", priority=True)', "t.call()", "t.call()",
         tip="Kamala came later, and she has priority over Sunil."),
    Play("t = TokenCounter()", 't.issue("Ravi")', 't.issue("Kamala", priority=True)', 't.issue("Gopal", priority=True)', "t.call()", "t.call()", "t.call()",
         tip="Ravi waits until nobody with priority is left."),
    Play("t = TokenCounter()", 't.issue("Ravi", priority=False)', 't.issue("Kamala", priority=True)', "t.call()", tip="False says that Ravi has no priority."),
]


def look(cls, line, got, want) -> str:
    """What the answer itself shows."""
    if line == "t.call()" and isinstance(want, tuple):
        if got == want[1]:
            return "That is the name alone. call gives two things together: the token, and behind it the name."
        if got == want[0] and not isinstance(got, bool):
            return "That is the token alone. call gives two things together: the token, and behind it the name."
        if isinstance(got, (tuple, list)) and list(got) == [want[1], want[0]]:
            return "The name stands in front. The token comes first, and behind it the name."
    if line == "t.call()" and want is None and got in ((None, None), (), [], "", 0, False):
        return "When nobody is waiting, the answer is None itself."
    return ""


def mixed(rng):
    """A morning at the counter: people come, somebody is called, somebody counts."""
    lines = ["t = TokenCounter()"]
    for _ in range(rng.randint(6, 16)):
        name = rng.choice(["Ravi", "Kamala", "Sunil", "Gopal", "Meera"])
        lines.append(rng.choice([f't.issue("{name}")', f't.issue("{name}", priority=True)', f't.issue("{name}", priority={rng.choice([True, False])})',
                                 "t.call()", "t.call()", "t.waiting()"]))
    return lines + ["t.waiting()"] + ["t.call()"] * 4


def slow(cls) -> str:
    """A remark for a counter whose work grows with the number of people. It is no mistake: the task does not speak of size."""
    def full(size):
        counter = cls()
        for n in range(size):
            counter.issue("Ravi")
        return counter

    def step(counter, n):
        counter.issue("Kamala", n % 2 == 0)
        counter.call()

    return ("One thing to know: the more people are waiting, the longer an issue or a call of yours takes, because somewhere it goes through all of them. For an "
            "office that does not matter. With one deque for each group, both always take one step.") if grows(full, step) else ""


check_class("token_counter", "w05-token-counter/counter.py", "TokenCounter", TokenCounter, PLAYS, asks=("waiting",), slips=SLIPS, look=look, mixed=mixed, also=slow,
            pair=Play("a = TokenCounter()", "b = TokenCounter()", 'a.issue("Ravi")', "b.waiting()", 'b.issue("Kamala")', "b.call()",
                      tip="Every counter has its own visitors and its own numbers."),
            done="Solved. Two orders are kept at the same time: priority first, and within each group nobody is overtaken. The queues for urgent jobs in real "
                 "systems work the same way.")
