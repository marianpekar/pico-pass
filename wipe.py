import os
import sys

def wipe(path):
    size = os.stat(path)[6]
    junk = b"\xff" * 512
    with open(path, "r+b") as f:
        while size > 0:
            f.write(junk[:min(size, 512)])
            size -= 512
        f.flush()
    os.sync()
    os.remove(path)
    os.sync()


def main():
    path = sys.argv[1]
    if not path:
        print("usage: wipe.py <file>")
        sys.exit(2)

    try:
        wipe(path)
        print("wiped:", path)
        sys.exit(0)
    except OSError as e:
        print("failed:", path, e)
        sys.exit(1)

if __name__ == "__main__":
    main()

