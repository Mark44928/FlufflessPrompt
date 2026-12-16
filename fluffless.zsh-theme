# Fluffless Prompt — Oh My Zsh theme
# Warm, quiet and dense. No boxes, no glyphs, no retro phosphor glow.
#
# Segments: optional SSH identity, directory, git branch with dirty dot and
# ahead/behind counts, command duration, exit code, clock. Every segment has
# a FLUFFLESS_SHOW_* toggle (and a matching ':fluffless' zstyle override).
# Drawing the prompt never forks: git state is refreshed in precmd and cached
# per directory for FLUFFLESS_GIT_CACHE_TTL seconds.

setopt PROMPT_SUBST

# EPOCHSECONDS comes from zsh/datetime; load it so the git cache TTL and the
# command-duration segment work even when nothing else loaded the module.
zmodload zsh/datetime 2>/dev/null

: ${FLUFFLESS_FG:=250}
: ${FLUFFLESS_DIM:=244}
: ${FLUFFLESS_MUTED:=238}
: ${FLUFFLESS_ACCENT:=181}
: ${FLUFFLESS_ERROR:=203}
: ${FLUFFLESS_GIT_CACHE_TTL:=5}
: ${FLUFFLESS_SHOW_GIT:=1}
: ${FLUFFLESS_SHOW_AHEAD_BEHIND:=1}
: ${FLUFFLESS_SHOW_SSH:=1}
: ${FLUFFLESS_SHOW_CLOCK:=1}
: ${FLUFFLESS_SHOW_SECONDS:=0}
: ${FLUFFLESS_SHOW_DATE:=0}
: ${FLUFFLESS_SHOW_CMD_TIME:=1}
: ${FLUFFLESS_CMD_TIME_MIN:=2}

# Resolve a boolean segment toggle into _fluffless_prompt_flag_value.
# A zstyle setting wins over the environment variable, which wins over the
# built-in default:
#     zstyle ':fluffless' show-git no
# Values 0/no/false/off disable; anything else enables. Resolved once when
# the theme is first loaded.
_fluffless_prompt_flag() {
    local option=$1 var=$2 val
    if (( $+builtins[zstyle] )) && zstyle -s ':fluffless' $option val 2>/dev/null; then
        case "${val:l}" in
            (0|no|false|off) _fluffless_prompt_flag_value=0 ;;
            (*) _fluffless_prompt_flag_value=1 ;;
        esac
    elif [[ "${(P)var}" == 1 ]]; then
        _fluffless_prompt_flag_value=1
    else
        _fluffless_prompt_flag_value=0
    fi
}

if (( ! ${+_fluffless_prompt_initialized} )); then
    _fluffless_prompt_dim="%F{$FLUFFLESS_DIM}"
    _fluffless_prompt_muted="%F{$FLUFFLESS_MUTED}"
    _fluffless_prompt_accent="%F{$FLUFFLESS_ACCENT}"
    _fluffless_prompt_error="%F{$FLUFFLESS_ERROR}"
    _fluffless_prompt_reset='%f'

    # SSH identity segment: only shown over SSH. %n@%m are prompt escapes,
    # so this costs nothing at draw time and needs no forks.
    _fluffless_prompt_ssh_segment=''
    _fluffless_prompt_flag show-ssh FLUFFLESS_SHOW_SSH
    if (( _fluffless_prompt_flag_value )) && [[ -n "${SSH_TTY:-}" || -n "${SSH_CONNECTION:-}" ]]; then
        _fluffless_prompt_ssh_segment="%F{$FLUFFLESS_FG}%n@%m%f "
    fi

    _fluffless_prompt_git_segment='${_fluffless_prompt_git_cache_out:+ ${_fluffless_prompt_git_cache_out}}'
    _fluffless_prompt_flag show-git FLUFFLESS_SHOW_GIT
    (( _fluffless_prompt_flag_value )) || _fluffless_prompt_git_segment=''
    _fluffless_prompt_git_on=$_fluffless_prompt_flag_value

    _fluffless_prompt_flag show-ahead-behind FLUFFLESS_SHOW_AHEAD_BEHIND
    _fluffless_prompt_git_ab_on=$_fluffless_prompt_flag_value

    _fluffless_prompt_cmdtime_segment='${_fluffless_prompt_cmdtime_out:+ ${_fluffless_prompt_cmdtime_out}}'
    _fluffless_prompt_flag show-cmd-time FLUFFLESS_SHOW_CMD_TIME
    (( _fluffless_prompt_flag_value )) || _fluffless_prompt_cmdtime_segment=''
    _fluffless_prompt_cmdtime_on=$_fluffless_prompt_flag_value

    # Numeric settings, guarded against non-integer values.
    _fluffless_prompt_git_ttl=$FLUFFLESS_GIT_CACHE_TTL
    [[ "$_fluffless_prompt_git_ttl" == <-> ]] || _fluffless_prompt_git_ttl=5
    _fluffless_prompt_cmd_time_min=$FLUFFLESS_CMD_TIME_MIN
    [[ "$_fluffless_prompt_cmd_time_min" == <-> ]] || _fluffless_prompt_cmd_time_min=2

    PROMPT="${_fluffless_prompt_ssh_segment}${_fluffless_prompt_dim}%~${_fluffless_prompt_reset}${_fluffless_prompt_git_segment}${_fluffless_prompt_cmdtime_segment} ${_fluffless_prompt_reset}${_fluffless_prompt_muted}%(?||${_fluffless_prompt_error}%?${_fluffless_prompt_reset} )${_fluffless_prompt_accent}❯${_fluffless_prompt_reset} "

    _fluffless_prompt_flag show-clock FLUFFLESS_SHOW_CLOCK
    if (( _fluffless_prompt_flag_value )); then
        _fluffless_prompt_flag show-seconds FLUFFLESS_SHOW_SECONDS
        if (( _fluffless_prompt_flag_value )); then
            RPROMPT="${_fluffless_prompt_muted}%D{%H:%M:%S}${_fluffless_prompt_reset}"
        else
            RPROMPT="${_fluffless_prompt_muted}%D{%H:%M}${_fluffless_prompt_reset}"
        fi
        _fluffless_prompt_flag show-date FLUFFLESS_SHOW_DATE
        if (( _fluffless_prompt_flag_value )); then
            RPROMPT="${_fluffless_prompt_muted}%D{%Y-%m-%d} ${RPROMPT}"
        fi
    else
        RPROMPT=''
    fi
    typeset -g _fluffless_prompt_initialized=1
fi

_fluffless_prompt_git_cache_epoch=0
_fluffless_prompt_git_cache_dir=""
_fluffless_prompt_git_cache_out=""
_fluffless_prompt_cmdtime_out=""
# -1 means "no command timed"; 0 is a valid start time (SECONDS fallback).
_fluffless_prompt_cmd_start=-1
_fluffless_prompt_now=0
_fluffless_duration_text=""
_fluffless_prompt_git_ab_text=""
_fluffless_prompt_version="1.1.0"

# Whole seconds "now": EPOCHSECONDS when zsh/datetime is available, else the
# shell's own SECONDS counter (monotonic within a session, good enough for a
# cache TTL and command timing).
_fluffless_prompt_now() {
    if (( ${+EPOCHSECONDS} )); then
        _fluffless_prompt_now=$EPOCHSECONDS
    else
        _fluffless_prompt_now=$SECONDS
    fi
}

# Format whole seconds as a compact duration (45 -> "45s", 125 -> "2m5s",
# 3725 -> "1h2m"). Result goes to _fluffless_duration_text; no command
# substitution, so the prompt path stays fork-free.
_fluffless_format_duration() {
    local s=$1 h m
    (( s < 0 )) && s=0
    if (( s < 60 )); then
        _fluffless_duration_text="${s}s"
    elif (( s < 3600 )); then
        m=$(( s / 60 ))
        if (( s % 60 == 0 )); then
            _fluffless_duration_text="${m}m"
        else
            _fluffless_duration_text="${m}m$(( s % 60 ))s"
        fi
    else
        h=$(( s / 3600 ))
        m=$(( (s % 3600) / 60 ))
        if (( m == 0 )); then
            _fluffless_duration_text="${h}h"
        else
            _fluffless_duration_text="${h}h${m}m"
        fi
    fi
}

# 0 = dirty (caller shows the dot), 1 = clean. One git call covers staged,
# unstaged and untracked changes. --untracked-files=normal overrides
# status.showUntrackedFiles=no so untracked-only changes still count.
_fluffless_git_is_dirty() {
    [[ -n "$(git status --porcelain --ignore-submodules=dirty --untracked-files=normal 2>/dev/null)" ]] && return 0
    return 1
}

# Ahead/behind counts against the upstream branch, e.g. "↑2↓1". Sets
# _fluffless_prompt_git_ab_text; stays empty without an upstream.
_fluffless_prompt_git_ahead_behind() {
    local counts behind ahead
    _fluffless_prompt_git_ab_text=''
    (( _fluffless_prompt_git_ab_on )) || return 0
    counts=$(git rev-list --left-right --count '@{upstream}...HEAD' 2>/dev/null) || return 0
    [[ -n "$counts" ]] || return 0
    behind=${counts%%[[:space:]]*}
    ahead=${counts##*[[:space:]]}
    (( ahead > 0 )) && _fluffless_prompt_git_ab_text="↑$ahead"
    (( behind > 0 )) && _fluffless_prompt_git_ab_text="$_fluffless_prompt_git_ab_text↓$behind"
    return 0
}

_fluffless_prompt_git() {
    local now branch dirty_dot=""
    _fluffless_prompt_now
    now=$_fluffless_prompt_now

    if (( ! _fluffless_prompt_git_on )); then
        _fluffless_prompt_git_cache_out=""
        return 0
    fi

    # Cache by directory so deep prompt cycles do not fork git all the time.
    if [[ "$_fluffless_prompt_git_cache_dir" == "$PWD" && $(( now - _fluffless_prompt_git_cache_epoch )) -lt $_fluffless_prompt_git_ttl ]]; then
        return 0
    fi

    if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        _fluffless_prompt_git_cache_out=""
        _fluffless_prompt_git_cache_epoch=$now
        _fluffless_prompt_git_cache_dir="$PWD"
        return 0
    fi

    branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null || git rev-parse --short HEAD 2>/dev/null) || branch=""

    if [[ -n "$branch" ]]; then
        # Branch names may legally contain %; escape it so prompt expansion
        # cannot mangle the segment or inject escapes from a branch name.
        branch=${branch//\%/'%%'}
        _fluffless_git_is_dirty && dirty_dot="•"
        _fluffless_prompt_git_ahead_behind
        _fluffless_prompt_git_cache_out="%F{$FLUFFLESS_DIM}$branch%F{$FLUFFLESS_ACCENT}$dirty_dot%f"
        if [[ -n "$_fluffless_prompt_git_ab_text" ]]; then
            _fluffless_prompt_git_cache_out="$_fluffless_prompt_git_cache_out%F{$FLUFFLESS_MUTED} $_fluffless_prompt_git_ab_text%f"
        fi
    else
        _fluffless_prompt_git_cache_out=""
    fi

    _fluffless_prompt_git_cache_epoch=$now
    _fluffless_prompt_git_cache_dir="$PWD"
    return 0
}

# Remember when the current command starts (one assignment; preexec must
# stay cheap).
_fluffless_prompt_preexec() {
    _fluffless_prompt_now
    _fluffless_prompt_cmd_start=$_fluffless_prompt_now
}

# Update the cached segments before each prompt is drawn. PROMPT itself only
# reads cached variables, so drawing never forks.
_fluffless_prompt_precmd() {
    local now elapsed
    _fluffless_prompt_now
    now=$_fluffless_prompt_now

    _fluffless_prompt_cmdtime_out=""
    if (( _fluffless_prompt_cmdtime_on )) && (( _fluffless_prompt_cmd_start >= 0 )); then
        elapsed=$(( now - _fluffless_prompt_cmd_start ))
        _fluffless_prompt_cmd_start=-1
        if (( elapsed >= _fluffless_prompt_cmd_time_min )); then
            _fluffless_format_duration $elapsed
            _fluffless_prompt_cmdtime_out="%F{$FLUFFLESS_MUTED}${_fluffless_duration_text}%f"
        fi
    fi

    _fluffless_prompt_git
}

autoload -Uz add-zsh-hook
add-zsh-hook precmd _fluffless_prompt_precmd
add-zsh-hook preexec _fluffless_prompt_preexec
