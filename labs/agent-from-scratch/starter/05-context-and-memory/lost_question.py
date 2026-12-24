"""An experiment: what does Gearlog answer when its question is cut out of the conversation?

  python lost_question.py
"""
import agent
import context


def cut_the_question(messages, budget):
    """A bad trim: from the second call on, it leaves out the oldest message after the system message, the question."""
    if len(messages) == 2:  # the first call: only the system message and the question
        return messages
    return [messages[0]] + messages[2:]


context.trim = cut_the_question  # in this program only: context.py stays as it is
print(agent.run("How many ropes are free on 2026-12-05? We are 14 rescuers and need one each: is that enough?"))
