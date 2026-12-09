"""A program with a memory leak: it keeps 10 MB more every half second and never lets go.

Busboard's first feed worker had a bug like this (it kept every GPS ping it ever saw). On a server with no limits,
a leak like this one slowly eats the memory every other program needs. In a container with a memory limit, the
kernel stops it at the limit. Run it and see which happens."""
import time

kept = []
for step in range(1, 41):
    kept.append(b"x" * (10 * 1024 * 1024))  # 10 MB, every byte written, so it really is in memory
    print(f"holding {step * 10} MB", flush=True)
    time.sleep(0.5)
print("done: held 400 MB without being stopped", flush=True)
