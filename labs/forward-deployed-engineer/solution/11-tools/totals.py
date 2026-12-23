"""One exact question, asked three times, and then worked out by Python: what do these claims add up to?
Run it with: python totals.py"""
from agent import run_agent

CLAIMS = ["12,500", "45,000", "8,900", "18,000", "4,20,000", "6,200", "32,000", "4,500", "5,60,000", "3,800", "9,750",
          "11,200", "68,000", "7,000"]

if __name__ == "__main__":
    question = "What do these claims add up to? Rs " + "; Rs ".join(CLAIMS) + "."
    print("Q:", question)
    for _ in range(3):
        print("   the model:", run_agent(question)[0])
    print("   Python:   ", sum(int(amount.replace(",", "")) for amount in CLAIMS))
