#!/data/data/com.termux/files/usr/bin/env python3
"""Smoke checks for fluffless.zsh-theme."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "fluffless.zsh-theme"


def zsh(code: str, cwd: Path | None = None,
       extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"TERM": "xterm-256color"}
    if extra_env:
        env |= extra_env
    return subprocess.run(
        ["zsh", "-df", "-c", code],
        cwd=cwd or ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def render_prompt(cwd: Path, extra_env: dict[str, str] | None = None) -> str:
    """Source the theme, run the precmd hook, render PROMPT (and RPROMPT)."""
    return zsh(
        f'source "{THEME}"; _fluffless_prompt_precmd; '
        'print -P -- "$PROMPT"; print -P -- "$RPROMPT"',
        cwd=cwd,
        extra_env=extra_env,
    ).stdout


def main() -> int:
    zsh(f'zsh -n "{THEME}"')

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        repo = tmp_path / "repo"
        repo.mkdir()
        zsh("git init -b main >/dev/null 2>&1", cwd=repo)
        zsh("git config user.email test@example.com && git config user.name Test", cwd=repo)
        (repo / "tracked").write_text("clean\n")
        zsh("git add tracked && git commit -m init >/dev/null", cwd=repo)

        out = zsh(
            f'source "{THEME}"; _fluffless_prompt_precmd; print -P -- "${{(%%)PROMPT}}\\n${{(%%)RPROMPT}}"',
            cwd=repo,
        ).stdout

        assert "main" in out, out
        assert "❯" in out, out
        assert re.search(r"\d{2}:\d{2}", out), out
        assert "repo" in out, out
        assert "${_fluffless_prompt_git_cache_out" not in out, out
        assert "•" not in out, out  # clean repo: no dirty dot
        # No remote/upstream configured: ahead/behind markers stay hidden.
        assert "↑" not in out and "↓" not in out, out

        # --- fork-free hot path ----------------------------------------------
        # The raw PROMPT/RPROMPT must contain no command substitution:
        # git runs in precmd, drawing only reads cached variables.
        raw = zsh(
            f'source "{THEME}"; print -r -- "$PROMPT"; print -r -- "$RPROMPT"',
            cwd=repo,
        ).stdout
        assert "$(" not in raw and "`" not in raw, raw

        # --- hook registration -------------------------------------------------
        # Sourcing twice must not register the hooks twice (add-zsh-hook
        # dedupes); both hooks must be present exactly once.
        hooks = zsh(
            f'source "{THEME}"; source "{THEME}"; '
            'print -r -- "$precmd_functions"; print -r -- "$preexec_functions"',
            cwd=repo,
        ).stdout
        assert hooks.split().count("_fluffless_prompt_precmd") == 1, hooks
        assert hooks.split().count("_fluffless_prompt_preexec") == 1, hooks

        (repo / "tracked").write_text("changed\n")
        dirty = zsh(
            f'source "{THEME}"; _fluffless_prompt_precmd; print -P -- "${{(%%)PROMPT}}"',
            cwd=repo,
        ).stdout
        assert "•" in dirty, dirty  # modified tracked file: dot shows

        quiet = zsh(
            f'FLUFFLESS_SHOW_CLOCK=0; FLUFFLESS_SHOW_GIT=0; source "{THEME}"; '
            '_fluffless_prompt_precmd; print -P -- "${(%)PROMPT}\\n${(%)RPROMPT}"',
            cwd=repo,
        ).stdout
        assert "❯" in quiet, quiet
        assert "main" not in quiet, quiet
        assert not re.search(r"\d{2}:\d{2}", quiet), quiet

        # --- dirty detection: untracked-only and staged-only changes --------
        zsh("git checkout -q -- tracked", cwd=repo)
        (repo / "untracked.txt").write_text("x\n")
        out = render_prompt(repo)
        assert "•" in out, out  # untracked file alone counts as dirty
        (repo / "untracked.txt").unlink()

        (repo / "tracked").write_text("staged change\n")
        zsh("git add tracked", cwd=repo)
        out = render_prompt(repo)
        assert "•" in out, out  # staged-only change counts as dirty
        zsh("git reset -q && git checkout -q -- tracked", cwd=repo)
        out = render_prompt(repo)
        assert "•" not in out, out  # restored: clean again

        # --- dirty detection: staged rename -----------------------------------
        zsh("echo r > renameme.txt && git add renameme.txt && git commit -qm rename-base", cwd=repo)
        zsh("git mv renameme.txt renamed.txt", cwd=repo)
        out = render_prompt(repo)
        assert "•" in out, out  # staged rename counts as dirty
        zsh("git reset -q --hard", cwd=repo)
        out = render_prompt(repo)
        assert "•" not in out, out  # restored: clean again

        # --- dirty detection: status.showUntrackedFiles=no --------------------
        # A user git config that hides untracked files from status must not
        # hide the dirty dot.
        nun = tmp_path / "nuntracked"
        nun.mkdir()
        zsh("git init -q -b main .", cwd=nun)
        zsh("git config user.email test@example.com && git config user.name Test", cwd=nun)
        zsh("git config status.showUntrackedFiles no", cwd=nun)
        (nun / "only-untracked.txt").write_text("x\n")
        out = render_prompt(nun)
        assert "•" in out, out  # untracked-only change still marks dirty

        # --- branch names containing % ----------------------------------------
        # % is legal in git branch names; it must render literally and must
        # not be able to inject prompt escapes.
        pct = tmp_path / "pct"
        pct.mkdir()
        zsh("git init -q -b main .", cwd=pct)
        zsh("git config user.email test@example.com && git config user.name Test", cwd=pct)
        (pct / "f").write_text("x\n")
        zsh("git add f && git commit -qm init", cwd=pct)
        zsh("git checkout -q -b '50%'", cwd=pct)
        out = render_prompt(pct)
        assert "50%" in out, out   # the branch name still shows
        assert "50%f" not in out, out  # no leaked escape residue

        # --- command duration ----------------------------------------------
        # Formatting: 1s, 45s, 1m, 2m5s, 1h, 1h2m, 0s.
        out = zsh(
            f'source "{THEME}"; '
            '_fluffless_format_duration 1; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 45; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 60; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 125; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 3600; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 3725; printf "%s " "$_fluffless_duration_text"; '
            '_fluffless_format_duration 0; printf "%s\\n" "$_fluffless_duration_text"'
        ).stdout
        assert out.split() == ["1s", "45s", "1m", "2m5s", "1h", "1h2m", "0s"], out

        # Below the threshold (default 2s): segment stays hidden.
        out = zsh(
            f'source "{THEME}"; '
            '_fluffless_prompt_now; _fluffless_prompt_cmd_start=$((_fluffless_prompt_now - 1)); '
            '_fluffless_prompt_precmd; print -r -- "[$_fluffless_prompt_cmdtime_out]"',
            cwd=repo,
        ).stdout
        assert out.strip() == "[]", out

        # Above the threshold: segment shows in the rendered prompt.
        out = zsh(
            f'source "{THEME}"; '
            '_fluffless_prompt_now; _fluffless_prompt_cmd_start=$((_fluffless_prompt_now - 65)); '
            '_fluffless_prompt_precmd; print -P -- "$PROMPT"',
            cwd=repo,
        ).stdout
        assert "1m5s" in out, out

        # preexec wiring: start recorded, duration shown at threshold 0,
        # and the start is reset after being used.
        out = zsh(
            f'FLUFFLESS_CMD_TIME_MIN=0; source "{THEME}"; '
            '_fluffless_prompt_preexec "true"; _fluffless_prompt_precmd; '
            'first=$_fluffless_prompt_cmdtime_out; _fluffless_prompt_precmd; '
            'print -r -- "$first|$_fluffless_prompt_cmdtime_out"',
            cwd=repo,
        ).stdout
        first, _, second = out.strip().partition("|")
        assert "0s" in first, out
        assert second == "", out

        # Toggle off: no duration even for a long command.
        out = zsh(
            f'FLUFFLESS_SHOW_CMD_TIME=0; source "{THEME}"; '
            '_fluffless_prompt_now; _fluffless_prompt_cmd_start=$((_fluffless_prompt_now - 65)); '
            '_fluffless_prompt_precmd; print -r -- "[$_fluffless_prompt_cmdtime_out]"',
            cwd=repo,
        ).stdout
        assert out.strip() == "[]", out

        # A command started at second 0 on the SECONDS fallback must still be
        # timed (regression: the old 0 sentinel meant "no command started").
        out = zsh(
            f'FLUFFLESS_CMD_TIME_MIN=0; source "{THEME}"; '
            'zmodload -u zsh/datetime; SECONDS=0; '
            '_fluffless_prompt_preexec true; _fluffless_prompt_precmd; '
            'print -r -- "[$_fluffless_prompt_cmdtime_out]"',
            cwd=repo,
        ).stdout
        assert re.search(r"\d+s", out), out  # any duration: it was timed

        # --- numeric config sanitization --------------------------------------
        # Non-integer values fall back to the documented defaults; valid
        # integers pass through.
        out = zsh(
            f'FLUFFLESS_GIT_CACHE_TTL=abc FLUFFLESS_CMD_TIME_MIN=5.5 source "{THEME}"; '
            'print -r -- "$_fluffless_prompt_git_ttl|$_fluffless_prompt_cmd_time_min"',
            cwd=repo,
        ).stdout
        assert out.strip() == "5|2", out

        out = zsh(
            f'FLUFFLESS_GIT_CACHE_TTL=9 source "{THEME}"; '
            'print -r -- "$_fluffless_prompt_git_ttl|$_fluffless_prompt_cmd_time_min"',
            cwd=repo,
        ).stdout
        assert out.strip() == "9|2", out

        out = zsh(
            f'FLUFFLESS_GIT_CACHE_TTL=-3 source "{THEME}"; '
            'print -r -- "$_fluffless_prompt_git_ttl"',
            cwd=repo,
        ).stdout
        assert out.strip() == "5", out

        # --- time source fallback ---------------------------------------------
        # Without zsh/datetime the theme must fall back to SECONDS.
        out = zsh(
            f'source "{THEME}"; zmodload -u zsh/datetime; SECONDS=0; '
            '_fluffless_prompt_now; '
            'print -r -- "$(( ${+EPOCHSECONDS} )):$_fluffless_prompt_now"',
            cwd=repo,
        ).stdout
        assert out.strip() == "0:0", out  # EPOCHSECONDS gone, now == SECONDS

        # --- SSH identity segment -------------------------------------------
        no_ssh = render_prompt(repo, extra_env={"SSH_TTY": "", "SSH_CONNECTION": ""})
        assert "@" not in no_ssh, no_ssh  # hidden when not over SSH

        ssh = render_prompt(repo, extra_env={"SSH_TTY": "/dev/pts/0"})
        assert "@" in ssh, ssh  # user@host shown over SSH

        conn_only = render_prompt(repo, extra_env={
            "SSH_TTY": "", "SSH_CONNECTION": "198.51.100.1 50000 198.51.100.2 22"})
        assert "@" in conn_only, conn_only  # SSH_CONNECTION alone also triggers

        ssh_off = render_prompt(repo, extra_env={
            "SSH_TTY": "/dev/pts/0", "FLUFFLESS_SHOW_SSH": "0"})
        assert "@" not in ssh_off, ssh_off

        # --- zstyle overrides (win over the environment) ---------------------
        has_zstyle = "zstyle: builtin" in zsh("whence -w zstyle").stdout
        if has_zstyle:
            out = zsh(
                f"zstyle ':fluffless' show-git no; FLUFFLESS_SHOW_GIT=1; "
                f'source "{THEME}"; _fluffless_prompt_precmd; print -P -- "$PROMPT"',
                cwd=repo,
            ).stdout
            assert "main" not in out, out  # zstyle off beats env on

            out = zsh(
                f"zstyle ':fluffless' show-git yes; FLUFFLESS_SHOW_GIT=0; "
                f'source "{THEME}"; _fluffless_prompt_precmd; print -P -- "$PROMPT"',
                cwd=repo,
            ).stdout
            assert "main" in out, out  # zstyle on beats env off

            out = zsh(
                f"zstyle ':fluffless' show-clock off; "
                f'source "{THEME}"; _fluffless_prompt_precmd; print -P -- "$RPROMPT"',
                cwd=repo,
            ).stdout
            assert not re.search(r"\d{2}:\d{2}", out), out

        # --- clock variants ----------------------------------------------------
        ansi = re.compile(r"\x1b\[[0-9;]*m")
        out = zsh(
            f'FLUFFLESS_SHOW_SECONDS=1; FLUFFLESS_SHOW_DATE=1; source "{THEME}"; '
            'print -P -- "$RPROMPT"',
            cwd=repo,
        ).stdout
        assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", ansi.sub("", out)), out

        out = zsh(
            f'FLUFFLESS_SHOW_SECONDS=1; source "{THEME}"; '
            'print -P -- "$RPROMPT"',
            cwd=repo,
        ).stdout
        assert re.search(r"\d{2}:\d{2}:\d{2}", ansi.sub("", out)), out  # HH:MM:SS

        # --- time source regression ------------------------------------------
        # The theme must load zsh/datetime so EPOCHSECONDS exists; the git
        # cache epoch must be a real timestamp (regression: it used to be
        # empty, which silently disabled the cache TTL).
        out = zsh(
            f'source "{THEME}"; '
            'if (( $+EPOCHSECONDS )); then print -r -- loaded; fi'
        ).stdout
        assert "loaded" in out, out

        out = zsh(
            f'source "{THEME}"; _fluffless_prompt_precmd; '
            'if [[ "$_fluffless_prompt_git_cache_epoch" == <-> ]]; then '
            'print -r -- numeric-epoch; fi',
            cwd=repo,
        ).stdout
        assert "numeric-epoch" in out, out

        # With TTL 0 the cache refreshes on every prompt: a file made dirty
        # between two precmd calls must gain the dot.
        out = zsh(
            f'FLUFFLESS_GIT_CACHE_TTL=0; source "{THEME}"; '
            '_fluffless_prompt_precmd; first=$_fluffless_prompt_git_cache_out; '
            'echo dirty >> tracked; _fluffless_prompt_precmd; '
            'second=$_fluffless_prompt_git_cache_out; '
            'git checkout -q -- tracked; '
            'if [[ "$first" != *"•"* && "$second" == *"•"* ]]; then '
            'print -r -- refreshed; fi',
            cwd=repo,
        ).stdout
        assert "refreshed" in out, out

        # --- graceful outside a git repo -------------------------------------
        plain = tmp_path / "plain"
        plain.mkdir()
        out = zsh(
            f'source "{THEME}"; _fluffless_prompt_precmd; '
            'print -P -- "$PROMPT"; print -r -- "[$_fluffless_prompt_git_cache_out]"',
            cwd=plain,
        ).stdout
        assert "❯" in out, out
        assert "[]" in out, out  # no git segment outside a repo

        # --- git ahead/behind -------------------------------------------------
        up = tmp_path / "up.git"
        work = tmp_path / "work"
        clone2 = tmp_path / "clone2"
        zsh(f'git init -q --bare "{up}"')
        zsh(f'git --git-dir="{up}" symbolic-ref HEAD refs/heads/main')
        zsh(f'git clone -q "{up}" "{work}"')
        zsh("git config user.email test@example.com && git config user.name Test", cwd=work)
        zsh("git checkout -q -B main", cwd=work)
        (work / "a").write_text("a\n")
        zsh("git add a && git commit -qm one", cwd=work)
        zsh("git push -qu origin main", cwd=work)

        out = render_prompt(work)
        assert "main" in out, out
        assert "↑" not in out and "↓" not in out, out  # in sync: no markers

        (work / "b").write_text("b\n")
        zsh("git add b && git commit -qm two", cwd=work)
        out = render_prompt(work)
        assert "↑1" in out, out  # one local commit ahead
        assert "↓" not in out, out

        zsh(f'git clone -q "{up}" "{clone2}"')
        zsh("git config user.email test@example.com && git config user.name Test", cwd=clone2)
        (clone2 / "c").write_text("c\n")
        zsh("git add c && git commit -qm three", cwd=clone2)
        zsh("git push -q", cwd=clone2)
        zsh("git fetch -q", cwd=work)

        out = render_prompt(work)
        assert "↑1↓1" in out, out  # ahead and behind at once

        out = render_prompt(work, extra_env={"FLUFFLESS_SHOW_AHEAD_BEHIND": "0"})
        assert "↑" not in out, out  # toggle hides the counts

    print("fluffless theme check OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
