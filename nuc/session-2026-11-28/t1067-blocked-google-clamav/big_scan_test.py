"""T1067 proof: does clamd (1.5.x, StreamMaxLength/MaxFileSize 4000M) really scan PAST 2 GB?
A file of SIZE_MB zero bytes with the harmless EICAR test string at the very END: FOUND means the whole
file was read; OK means it stopped early. Also a clean file of the same size. Runs inside intake."""
import os
import pathlib
import sys
import time

import scan

size_mb = int(sys.argv[1])
p = pathlib.Path("/tmp/t1067-big.bin")
eicar = ("X5O!P%@AP[4\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*").encode()
with p.open("wb") as f:
    f.truncate(size_mb * 1048576)
    f.seek(0, os.SEEK_END)
    f.write(eicar)
t = time.time()
print(size_mb, "MB + EICAR at end:", scan.scan(p), f"{time.time() - t:.0f}s", flush=True)
with p.open("r+b") as f:
    f.truncate(size_mb * 1048576)
t = time.time()
print(size_mb, "MB clean:", scan.scan(p), f"{time.time() - t:.0f}s", flush=True)
p.unlink()
