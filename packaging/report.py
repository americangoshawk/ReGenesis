"""For GitHub Actions: runs a command, and puts the end of what it says on the page of the run, where anyone can read it.

    python packaging/report.py <title> <command> ...
"""
import subprocess
import sys

title, *command = sys.argv[1:]
done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200)
text = done.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
sys.stdout.reconfigure(encoding="utf-8")
print(text)
kind, parts = ("error", 9) if done.returncode else ("notice", 1)
size = 3500         # a longer note is cut off
last = text[-parts * size:] if done.returncode else text[-size:]
for i in range(0, max(len(last), 1), size):
    note = last[i:i + size].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{kind} title={title} {i // size + 1} (ended with {done.returncode})::{note or 'It said nothing.'}")
sys.exit(1 if done.returncode else 0)
