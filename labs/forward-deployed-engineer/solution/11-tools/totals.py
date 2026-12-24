"""One exact question, asked in two ways, and then worked out by Python: what do these claims add up to?
Run it with: python totals.py          (three short answers from your agent)
        or: python totals.py slowly   (one answer, with every step written down)"""
import sys

from agent import MODEL, client, run_agent

CLAIMS = ["12,500", "45,000", "8,900", "18,000", "4,20,000", "6,200", "32,000", "4,500", "5,60,000", "3,800", "9,750",
          "11,200", "68,000", "7,000"]

if __name__ == "__main__":
    amounts = "Rs " + "; Rs ".join(CLAIMS) + "."
    if "slowly" in sys.argv:  # asked directly, without SYSTEM, which wants at most three sentences
        question = "Add these amounts one at a time, and write down every running total: " + amounts
        completion = client().chat.completions.create(model=MODEL, temperature=0, messages=[{"role": "user", "content": question}])
        print(completion.choices[0].message.content)
        print("tokens written:", completion.usage.completion_tokens)
    else:
        question = "What do these claims add up to? " + amounts
        print("Q:", question)
        for _ in range(3):
            print("   the model:", run_agent(question)[0])
    print("   Python:   ", sum(int(amount.replace(",", "")) for amount in CLAIMS))
