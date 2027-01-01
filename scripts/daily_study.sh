#!/bin/bash
# The unattended daily study (content/STUDIES.md), started by a systemd user timer.
#   scripts/daily_study.sh              today's session and its review, unless done today
#   scripts/daily_study.sh --try        set everything up and ask Claude one harmless question; changes nothing
#   scripts/daily_study.sh --install    install the timer; --uninstall removes it
# It works in the study's own checkout. It never pushes, approves or merges: those are the lead's.
set -u
SELF=$(realpath "$0"); HERE=$(dirname "$(dirname "$SELF")")
export QRC_STUDIES=${QRC_STUDIES:-${XDG_DATA_HOME:-$HOME/.local/share}/qrc-studies}
UNITS=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user; LOGS=$QRC_STUDIES/logs; TODAY=$(date +%F); LOG=$LOGS/$TODAY.log

case ${1:-} in
--install)
    mkdir -p "$UNITS"
    printf '[Unit]\nDescription=Research: the daily study\n\n[Service]\nType=oneshot\nExecStart="%s"\nNice=10\nTimeoutStartSec=6h\n' "$SELF" >"$UNITS/qrc-daily-study.service"
    printf '[Unit]\nDescription=Research: the daily study, once a day\n\n[Timer]\nOnCalendar=*-*-* 11:00\nPersistent=true\nRandomizedDelaySec=10min\n\n[Install]\nWantedBy=timers.target\n' >"$UNITS/qrc-daily-study.timer"
    systemctl --user daemon-reload && systemctl --user enable --now qrc-daily-study.timer
    systemctl --user list-timers qrc-daily-study.timer; exit ;;
--uninstall)
    systemctl --user disable --now qrc-daily-study.timer
    rm -f "$UNITS/qrc-daily-study.service" "$UNITS/qrc-daily-study.timer"; systemctl --user daemon-reload; exit ;;
''|--try) ;;
*) echo "Unknown option $1"; exit 2 ;;
esac

mkdir -p "$LOGS"
exec 9>"$QRC_STUDIES/lock"; flock -n 9 || { echo "A session is already running."; exit 0; }
[ "${1:-}" = --try ] && LOG=$LOGS/try.log
[ "${1:-}" != --try ] && [ "$(cat "$QRC_STUDIES/done" 2>/dev/null)" = "$TODAY" ] && { echo "Today's study is done."; exit 0; }
exec > >(tee -a "$LOG") 2>&1
say() { echo "[$(date +%T)] $*"; }
tell() { say "$*"; notify-send 'Research: daily study' "$*" 2>/dev/null; }
fail() { tell "Stopped: $* (log: $LOG)"; exit 1; }

export PATH="$HOME/.local/bin:$PATH"
claude=$(command -v claude || ls -d "$HOME"/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude 2>/dev/null | sort -V | tail -1)
[ -x "$claude" ] || fail "no claude command found"
# Nothing here can push, whatever is asked of it.
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=remote.origin.pushurl GIT_CONFIG_VALUE_0=file:///pushing-is-left-to-the-owner GIT_TERMINAL_PROMPT=0
# An unattended session is not a person's contribution: its commits are not made in the owner's name.
export GIT_AUTHOR_NAME=Claude GIT_AUTHOR_EMAIL=noreply@anthropic.com QRC_UNATTENDED=1
studies() { python3 "$HERE/scripts/studies.py" "$@"; }
ask() { timeout "$1" "$claude" -p "$2" --permission-mode auto --add-dir "$HERE" --disallowedTools 'Bash(git push:*)' 'Bash(gh:*)' </dev/null; }

repo=$(studies next) || fail "no study to work on"
if [ "${1:-}" = --try ]; then
    cd "$HERE" || exit 1
    ask 10m "A trial of the scheduled run. Read content/STUDIES.md, change nothing, and answer in two lines: which study is next (python3 scripts/studies.py next), and what its question is." || fail "Claude did not answer"
    say "Trial done; nothing was changed."; exit 0
fi
studies open "$repo" || fail "the branch of $repo could not be opened"
branch=$(ls -t "$QRC_STUDIES/$repo" | head -1); work=$QRC_STUDIES/$repo/$branch
cd "$work" || fail "no checkout of $repo"
rules="The procedure is $HERE/content/STUDIES.md: read it in full first. The study is branches/$branch/ of this repository, $repo; you are in its own checkout, on its branch.
This is unattended: nobody can answer questions. Write only in this checkout, do not push, do not merge, and commit your work."

say "Study: $repo/$branch"
ask 3h "Do today's session on this study, from its present stage as far as it can honestly be taken. $rules
If there is a direction.md, it is the lead's guidance: follow its latest entries before anything else. If review.md asks for a revision, do that next. Prove in Lean what can be proved there. Do not write review.md yourself. End with at most five lines on what was shown and what is missing." || fail "the session ended early; its commits, if any, are on the branch"
if grep -q '"stage": "review"' "branches/$branch/study.json"; then
    say "Review"
    ask 90m "Review this study as a referee who did not write it, trying to refute it. $rules
Rederive each proof, run and read the checks, test the claims on cases of your own, and search for the results in the literature. Do not change the study. Write branches/$branch/review.md with the lines 'Reviewer: a separate Claude session' and 'Verdict: accept' or 'Verdict: revise', then what you checked, how, and every fault. Accept only if you found no error and nothing overstated. Commit it." || fail "the review ended early"
fi
echo "$TODAY" >"$QRC_STUDIES/done"
if grep -q '^Verdict: accept *$' "branches/$branch/review.md" 2>/dev/null && grep -q '"stage": "review"' "branches/$branch/study.json"; then
    studies stage "$repo" approval "The review found no error. The study waits for the lead's reading." || fail "the stage could not be set"
    studies check "$repo"
    tell "$repo: the study waits for your reading and approval."
else tell "$repo: the study goes on tomorrow."; fi
