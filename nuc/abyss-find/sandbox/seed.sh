#!/bin/bash
# seed.sh (2026-11-24, abyssfind-sb SANDBOX): known test files for the PC stand-in folders and the Pi's real
# download folder. Synthetic only (no personal files): a hand-written PDF and a 4 s test-pattern video made with the
# jellyfin image's ffmpeg. The Pi file goes into ~/abyss-find-test/ on the Pi over Jason's normal NUC->Pi login and
# is removed at teardown (see README-FIND.md). Not /mnt/downloads: the Pi's SD-card guard keeps that folder
# immutable (chattr +i, pi-sdcard-guard.sh) since the download lane moved to the NAS; it stays untouched.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p pc-standin/documents/Taxes pc-standin/downloads pc-standin/videos pc-standin/desktop pc-standin/documents/.hidden
python3 - <<'EOF'
def pdf(text):
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            None, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    stream = ("BT /F1 14 Tf 20 100 Td (%s) Tj ET" % text).encode()
    objs[3] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    return out
open("pc-standin/documents/Taxes/Sandbox-Known-Report.pdf", "wb").write(pdf("Abyss Find sandbox: known PDF"))
open("pc-standin/documents/.hidden/secret-not-listed.pdf", "wb").write(pdf("hidden"))
open("pc-standin/downloads/sandbox-download.pdf", "wb").write(pdf("download"))
open("pc-standin/desktop/sandbox-notes.docx", "wb").write(b"PK sandbox docx")
open("/tmp/abyss-find-pi-test.pdf", "wb").write(pdf("Abyss Find sandbox: Pi file"))
EOF
[ -f pc-standin/videos/Sandbox-Known-Clip.mp4 ] || docker run --rm --user 1000:1000 --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg \
  -v "$PWD/pc-standin/videos:/out" jellyfin/jellyfin:10.11.9 -loglevel error -f lavfi -i testsrc=size=640x360:rate=25 \
  -t 4 -pix_fmt yuv420p -c:v libx264 -movflags +faststart /out/Sandbox-Known-Clip.mp4
[ -f pc-standin/desktop/Sandbox-Known-Photo.jpg ] || docker run --rm --user 1000:1000 --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg   -v "$PWD/pc-standin/desktop:/out" jellyfin/jellyfin:10.11.9 -loglevel error -f lavfi -i testsrc2=size=800x600   -frames:v 1 /out/Sandbox-Known-Photo.jpg
# Photos stand-in in the Synology Photos layout (the live source is \NAS\home\Photos as jay, read-only).
mkdir -p photos-standin/Library/2026/11 photos-standin/MobileBackup/Pixel
[ -f photos-standin/Library/2026/11/Sandbox-Library-Photo.jpg ] || docker run --rm --user 1000:1000 --entrypoint /usr/lib/jellyfin-ffmpeg/ffmpeg   -v "$PWD/photos-standin:/out" jellyfin/jellyfin:10.11.9 -loglevel error -f lavfi -i testsrc2=size=640x480   -frames:v 1 /out/Library/2026/11/Sandbox-Library-Photo.jpg
cp -n photos-standin/Library/2026/11/Sandbox-Library-Photo.jpg photos-standin/MobileBackup/Pixel/Sandbox-Phone-Backup.jpg
ssh -o BatchMode=yes -p 1143 jason@100.64.0.11 'mkdir -p ~/abyss-find-test && cat > ~/abyss-find-test/Pi-Known-Test.pdf' < /tmp/abyss-find-pi-test.pdf
trash-put /tmp/abyss-find-pi-test.pdf
find pc-standin photos-standin -type f | sort
