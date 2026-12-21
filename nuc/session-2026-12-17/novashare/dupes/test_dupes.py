"""Tests for dupes.py (12-17): fingerprint bytes, record/check, privacy, stale rows, rate limit, counters.
Run in the image: docker run --rm --entrypoint python IMAGE test_dupes.py"""
import hashlib, os, pathlib, sys, tempfile
tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["INTAKE_DUPES_DB"] = str(tmp / "d.db")
os.environ["INTAKE_PRIVATE_ROOTS"] = str(tmp / "private")
os.environ["INTAKE_CONSUME_ROOT"] = str(tmp / "consume")
sys.path.insert(0, "/app")
import dupes  # noqa: E402
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
S = 1 << 20
def mk(path, data):
    p = tmp / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); return p
small = mk("lib/a.txt", b"hello world" * 1000)
check("small fp = sha256(size|whole)", dupes.sample_fp(small) == hashlib.sha256(f"{small.stat().st_size}|".encode() + small.read_bytes()).hexdigest())
big_data = os.urandom(5 * S + 123)
big = mk("lib/big.bin", big_data)
sz = len(big_data); mid = (sz - S) // 2
want = hashlib.sha256(f"{sz}|".encode() + big_data[:S] + big_data[mid:mid + S] + big_data[sz - S:]).hexdigest()
check("big fp = start + middle + end", dupes.sample_fp(big) == want)
full_small = hashlib.sha256(small.read_bytes()).hexdigest()
dupes.record(small, dupes.prepare(small), full_small)
r = dupes.check([{"size": small.stat().st_size, "fp": dupes.sample_fp(small), "full": full_small}], "a@x", False)
check("exact match on full sha256", r[0]["match"] == "exact" and "name" not in r[0])
r = dupes.check([{"size": small.stat().st_size, "fp": dupes.sample_fp(small), "full": full_small}], "j@x", True)
check("privileged sees the name", r[0].get("name") == "a.txt")
r = dupes.check([{"size": small.stat().st_size, "fp": dupes.sample_fp(small), "full": "0" * 64}], "a@x", False)
check("different full = no match", r[0]["match"] is None)
# a big file (> 64 MiB) matches by sample only -> likely; build it sparse so the test stays fast
huge = tmp / "lib/huge.bin"
with huge.open("wb") as f:
    f.write(b"A" * S); f.seek(70 * S); f.write(b"B" * S)
dupes.record(huge, dupes.prepare(huge), None)
r = dupes.check([{"size": huge.stat().st_size, "fp": dupes.sample_fp(huge)}], "a@x", False)
check("big file sample match = likely", r[0]["match"] == "likely")
r = dupes.check([{"size": small.stat().st_size, "fp": dupes.sample_fp(small)}], "a@x", False)
check("small file without full never matches by sample", r[0]["match"] is None)
priv = mk("private/v.mp4", b"secret" * 500); fullp = hashlib.sha256(priv.read_bytes()).hexdigest()
dupes.record(priv, dupes.prepare(priv), fullp)
q = [{"size": priv.stat().st_size, "fp": dupes.sample_fp(priv), "full": fullp}]
check("private file hidden from others", dupes.check(q, "a@x", False)[0]["match"] is None)
check("private file found for PRIVATE_OK", dupes.check(q, "j@x", True)[0]["match"] == "exact")
gone = mk("lib/gone.txt", b"bye" * 100); fullg = hashlib.sha256(gone.read_bytes()).hexdigest()
info = dupes.prepare(gone); dupes.record(gone, info, fullg); gone.unlink()
check("deleted file no longer matches", dupes.check([{"size": info[0], "fp": info[1], "full": fullg}], "a@x", False)[0]["match"] is None)
cons = mk("consume/doc.pdf", b"%PDF" * 300); fullc = hashlib.sha256(cons.read_bytes()).hexdigest()
infoc = dupes.prepare(cons); dupes.record(cons, infoc, fullc); cons.unlink()
check("Paperless-consumed file still matches", dupes.check([{"size": infoc[0], "fp": infoc[1], "full": fullc}], "a@x", False)[0]["match"] == "exact")
check("bad input answers no match", dupes.check([{"size": "x"}, "junk", {"size": 5, "full": "zz"}], "a@x", False) == [{"match": None}] * 3)
check("rate limit after 20 a minute", all(dupes.allowed("r@x") for _ in range(20)) and not dupes.allowed("r@x"))
dupes.count_saved(2, 3000)
st = dupes.stats()
check("stats count known + saved", st["known"] >= 4 and st["skipped"] == 2 and st["bytes_saved"] == 3000)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
