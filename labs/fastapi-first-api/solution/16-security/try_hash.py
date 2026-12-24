"""A password hash, seen from close up. Run it: python3 try_hash.py"""
import time

from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()

first = password_hash.hash("blue-tram-7")
second = password_hash.hash("blue-tram-7")
print(first)
print(second)
print("Are the two texts equal?", first == second)

print("blue-tram-7 against the first: ", password_hash.verify("blue-tram-7", first))
print("blue-tram-7 against the second:", password_hash.verify("blue-tram-7", second))
print("blue-tram-8 against the first: ", password_hash.verify("blue-tram-8", first))

start = time.perf_counter()
password_hash.verify("blue-tram-7", first)
print(f"One check took {(time.perf_counter() - start) * 1000:.0f} ms")
