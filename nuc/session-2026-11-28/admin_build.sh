#!/bin/sh
# admin_build.sh - copy the PC admin crate into the NUC sandbox and cargo-check it there (no openssl on the PC).
# Prints the dead-code warnings (names) and any errors. Usage (PC, git bash): sh admin_build.sh [test]
set -e
SRC="/c/Jasons New Site/www/ai-stack/rust"
cd "$SRC" && tar -czf - admin/src admin/templates admin/Cargo.toml common Cargo.toml Cargo.lock | ssh server@100.64.0.10 'tar -xzf - -C ~/sandbox/t1081/rust.new'
CMD="cargo check -p admin --message-format short"
[ "$1" = test ] && CMD="cargo test -p admin"
ssh server@100.64.0.10 "cd ~/sandbox/t1081/rust.new && docker run --rm -v \$PWD:/build -v auth-cargo-reg:/usr/local/cargo/registry -v auth-cargo-target:/build/target -w /build rust:1.99-slim-trixie sh -c 'apt-get update -qq >/dev/null && apt-get install -y -qq --no-install-recommends pkg-config libssl-dev >/dev/null 2>&1 && $CMD 2>&1'" > /tmp/admin_build.log 2>&1 || true
grep -E "^admin/src.*(error|warning)" /tmp/admin_build.log | head -80
grep -E "^test result|^error: could not|FAILED" /tmp/admin_build.log | head
