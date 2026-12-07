"""§3.1 codex backend: argv assembly only.

Verified 2026-05-03 against openai/codex@main:
- `codex-rs/exec/src/cli.rs` — `exec [OPTIONS] [PROMPT|-]` and `exec resume <SID>` subcmd
- `codex-rs/utils/cli/src/shared_options.rs` — flag spellings (--cd/-C, --sandbox/-s,
  --profile/-p, --model/-m, --image/-i)
- `codex-rs/utils/cli/src/sandbox_mode_cli_arg.rs` — sandbox enum kebab-case

Ordering rule: all flags placed BETWEEN `exec` and `resume` (parent scope). Resume
subcommand only takes <SESSION_ID> + trailing PROMPT positional. PROMPT is `-`
always — fed via stdin per §9 V1.
"""

from __future__ import annotations

import sys

from .backend import SpawnConfig
from .events import CODEX_SPEC, EventSpec

# Windows elevated-sandbox offline firewall hangs headlessly when the host shell
# carries a dynamic loopback proxy (e.g. HTTP_PROXY=http://127.0.0.1:20890) that
# does not match `~/.codex/.sandbox/setup_marker.json` (`proxy_ports: []`).
# Keeping parent proxy env lets codex itself reach the LLM API, while excluding
# the 10 proxy vars from sandboxed tool subshells unblocks elevated execution
# without touching `~/.codex/config.toml` or relaxing `inherit`. Single-quoted
# TOML strings avoid `cmd.exe` double-quote mangling through `codex.cmd`.
PROXY_ENV_EXCLUDE_OVERRIDE = (
    "shell_environment_policy.exclude="
    "['HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','WS_PROXY','WSS_PROXY',"
    "'http_proxy','https_proxy','all_proxy','ws_proxy','wss_proxy']"
)


class CodexBackend:
    name: str = "codex"
    command: str = "codex"
    spec: EventSpec = CODEX_SPEC

    def build_args(self, cfg: SpawnConfig) -> list[str]:
        args: list[str] = [self.command, "exec", "--json"]
        if cfg.skip_git_repo_check:
            args.append("--skip-git-repo-check")
        args += ["-C", str(cfg.cwd)]
        if cfg.sandbox:
            args += ["--sandbox", cfg.sandbox]
        if sys.platform == "win32" and not cfg.yolo and cfg.sandbox != "danger-full-access":
            args += ["-c", PROXY_ENV_EXCLUDE_OVERRIDE]
        if cfg.model:
            args += ["--model", cfg.model]
        if cfg.profile:
            args += ["--profile", cfg.profile]
        for img in cfg.images:
            args += ["--image", str(img)]
        if cfg.yolo:
            args.append("--dangerously-bypass-approvals-and-sandbox")
        if cfg.session_id:
            # Unknown SIDs may silently start a fresh codex thread; callers that care
            # compare request/response SESSION_ID (see design-rationale §4.2).
            args += ["resume", cfg.session_id]
        args.append("-")
        return args
