"""Turn COMMAND [ARG ...] into a stdin-protocol tool by appending the loopback URL."""
import os
import sys

# The command reads the same bytes over HTTP. Drain stdin so it cannot read
# from this adapter's pipe and so direct and URL tools receive the same input.
sys.stdin.buffer.read()
if len(sys.argv) < 2:
    sys.exit("usage: url.py COMMAND [ARG ...]")
os.execvp(sys.argv[1], [*sys.argv[1:], os.environ["PAGE_LOCAL_URL"]])
