# Chapter 19: a finished converter, to show how argparse works. Try it: python3 convert.py 42.195 --decimals 1
import argparse

parser = argparse.ArgumentParser(description="Convert kilometres to miles")
parser.add_argument("km", type=float, help="the distance in kilometres")
parser.add_argument("--decimals", type=int, default=2, help="how many decimals to show (default 2)")
args = parser.parse_args()

print(round(args.km * 0.621371, args.decimals), "miles")
