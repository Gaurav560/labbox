# Chapter 19: ask a web server for exchange rates. The answer is JSON, so json.load makes a dictionary of it.
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def main():
    address = sys.argv[1]
    try:
        with urlopen(address, timeout=5) as answer:
            print("status:", answer.status)
            data = json.load(answer)
    except HTTPError as error:
        print("The server answered, but with an error:", error.code, error.reason, file=sys.stderr)
        sys.exit(1)
    except (URLError, TimeoutError) as error:
        print("No answer:", error, file=sys.stderr)
        sys.exit(1)
    for money, rate in data["rates"].items():
        print(f"1000 rupees = {1000 * rate:,.2f} {money}")


if __name__ == "__main__":
    main()
