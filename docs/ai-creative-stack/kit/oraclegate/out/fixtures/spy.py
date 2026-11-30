import sys
data = sys.stdin.read()
with open(sys.argv[1], "a", encoding="utf-8") as f:
    f.write(data)
sys.stdout.write(data)
