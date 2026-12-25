"""Gearlog as a conversation: the quartermaster types, Gearlog answers, and it remembers what was said.

  python chat.py
"""
import agent


def main() -> None:
    messages: list[dict] = []  # the whole conversation. It belongs to this loop, so it outlives every single question
    print("Gearlog is listening. An empty line does nothing, bye ends the conversation.")
    while True:
        try:
            line = input("You: ").strip()
        except EOFError:  # Ctrl+D
            print()
            break
        if line.lower() == "bye":
            break
        if line:
            print("Gearlog:", agent.run(line, confirm=agent.ask, messages=messages))
    print("Goodbye. Come back safely.")


if __name__ == "__main__":
    main()
