#!/usr/bin/env bash
# Tests tools/hooks/pre-commit in a throwaway git repo using fake data only.
# Usage: bash tools/test_hook.sh
hook_dir=$(cd "$(dirname "$0")/hooks" && pwd)
pass=0; failn=0

check() { # name expected(ALLOWED|BLOCKED) setup-command
    local name=$1 want=$2 setup=$3 d got
    d=$(mktemp -d)
    (
        cd "$d" || exit 1
        git init -q
        git config core.hooksPath "$hook_dir"
        git config user.email "test@""test.invalid"
        git config user.name test
        echo "Ahmad Testname" > ../"$(basename "$d")".personal
        eval "$setup"
        git add -A >/dev/null 2>&1
        if PERSONAL_FILE=${PF:-../$(basename "$d").personal} git commit -q -m t >/dev/null 2>&1; then echo ALLOWED; else echo BLOCKED; fi
    ) > "$d.out"
    got=$(tail -1 "$d.out")
    if [ "$got" = "$want" ]; then echo "PASS  $name ($got)"; pass=$((pass+1)); else echo "FAIL  $name (wanted $want, got $got)"; failn=$((failn+1)); fi
}

check "plain file"            ALLOWED 'echo hello > ok.txt'
check "file under data/xml/"  BLOCKED 'mkdir -p data/xml; echo x > data/xml/a.xml; git add -f data/xml/a.xml'
check "personal.txt staged"   BLOCKED 'echo x > personal.txt'
check "personal line"         BLOCKED 'echo "name: AHMAD testname" > a.xml'
check "phone, local format" BLOCKED 'echo "call 0""12-345 6789" > a.txt'
check "phone, +60 format"  BLOCKED 'echo "tel +601""23456789" > a.txt'
check "email address"         BLOCKED 'echo "mail someone@""example.com" > a.txt'
check "price RM12.90"         ALLOWED 'echo "RM12.90 RM1,234.00" > a.txt'
check "binary png skipped"    ALLOWED 'printf "\x89PNG\x00\x01 01""23456789" > a.png'
PF=/nonexistent check "missing personal.txt" BLOCKED 'echo hi > b.txt'

echo "$pass passed, $failn failed"
[ "$failn" -eq 0 ]
