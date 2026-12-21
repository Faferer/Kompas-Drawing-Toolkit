#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI/user feedback helper for Kompas Drawing Toolkit.

Creates a GitHub issue (or a pull request) with a short description, logs and
sanitized diagnostics, so an AI agent or a user can report a blocked task
without inventing silent workarounds.

Examples:
    python feedback.py issue --title "Hatch fails on arc contour" \
        --description "..." --log _build/run.log --dry-run
    python feedback.py issue --title "..." --description "..." --open
    python feedback.py pr --title "fix: ..." --description "..." --branch ai/fix-123
    python feedback.py diagnose
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

REPO = "Faferer/Kompas-Drawing-Toolkit"
ROOT = Path(__file__).resolve().parent
DEFAULT_LABELS = ["ai-reported"]
LOG_TAIL_LIMIT = 6000


def _read_version() -> str:
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip() or "dev"
    except OSError:
        return "dev"


VERSION = _read_version()


def run(
    cmd: Sequence[str],
    cwd: Path | str | None = None,
    timeout: int = 180,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def sanitize(text: object) -> str:
    """Mask home paths, GitHub tokens and obvious secrets before publishing."""
    value = str(text)
    home = str(Path.home())
    variants = {
        home,
        home.replace("\\", "/"),
        home.replace("/", "\\"),
    }
    for variant in sorted(variants, key=len, reverse=True):
        if variant:
            value = value.replace(variant, "~")
    value = re.sub(r"gh[pousr]_[A-Za-z0-9_]{8,}", "[GITHUB_TOKEN]", value)
    value = re.sub(r"github_pat_[A-Za-z0-9_]{8,}", "[GITHUB_TOKEN]", value)
    value = re.sub(
        r"(?i)(authorization\s*:\s*(?:bearer|token)\s+)\S+",
        r"\1[REDACTED]",
        value,
    )
    value = re.sub(
        r"(?i)((?:token|password|secret|api[_-]?key)\s*[=:]\s*)\S+",
        r"\1[REDACTED]",
        value,
    )
    return value


def _git(args: Sequence[str]) -> str:
    try:
        result = run(["git", *args], cwd=ROOT, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def _tool_version(name: str) -> str:
    try:
        result = run([name, "--version"], cwd=ROOT, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    first = (result.stdout or result.stderr).strip().splitlines()
    return first[0] if first else ""


def _tail_logs(logs: Iterable[str]) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for item in logs:
        text = str(item)
        path = Path(text)
        title = text
        if path.exists() and path.is_file():
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        else:
            title = "inline"
        clean = sanitize(text).replace("```", "'''")
        if len(clean) > LOG_TAIL_LIMIT:
            clean = "… (обрезано)\n" + clean[-LOG_TAIL_LIMIT:]
        result.append((title, clean))
    return result


def collect_diagnostics(logs: Iterable[str] = ()) -> str:
    lines = [
        f"- Toolkit: `{VERSION}`",
        f"- Python: `{platform.python_version()}`",
        f"- OS: `{platform.platform()}`",
        f"- Machine: `{platform.machine()}`",
    ]
    commit = _git(["rev-parse", "--short", "HEAD"])
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"])
    if commit:
        lines.append(f"- Git: `{sanitize(branch + '@' + commit)}`")
    dotnet = _tool_version("dotnet")
    if dotnet:
        lines.append(f"- .NET: `{sanitize(dotnet)}`")
    gh_version = _tool_version("gh")
    if gh_version:
        lines.append(f"- gh: `{sanitize(gh_version)}`")
    def _driver_built(project: str, name: str) -> bool:
        bin_dir = ROOT / project / "bin"
        for plat in ("", "x64"):
            base = bin_dir / plat if plat else bin_dir
            for cfg in ("Debug", "Release"):
                for ext in (".exe", ".dll"):
                    if (base / cfg / "net10.0" / f"{name}{ext}").exists():
                        return True
        return False

    src_ok = {
        "drv": _driver_built("drv", "drv"),
        "apidrv": _driver_built("apidrv", "apidrv"),
    }
    lines.append(
        "- Drivers: "
        + ", ".join(f"{name}={'built' if ok else 'not built'}" for name, ok in src_ok.items())
    )
    parts = ["### Диагностика\n" + "\n".join(lines)]
    for title, text in _tail_logs(logs):
        label = sanitize(title).replace("`", "'")
        parts.append(f"### Лог: `{label}`\n\n```text\n{text}\n```")
    return "\n\n".join(parts)


def _read_body(description: str, body_file: str | None) -> str:
    if body_file:
        return Path(body_file).read_text(encoding="utf-8", errors="replace")
    return description or ""


def build_issue_body(
    description: str,
    steps: str = "",
    expected: str = "",
    logs: Sequence[str] = (),
    body_file: str | None = None,
) -> str:
    description = _read_body(description, body_file)
    chunks: list[str] = []
    chunks.append("## Что произошло / What happened\n\n" + (description.strip() or "_(не указано)_"))
    if steps.strip():
        chunks.append("## Шаги для воспроизведения / Steps\n\n" + steps.strip())
    if expected.strip():
        chunks.append("## Ожидалось / Expected\n\n" + expected.strip())
    chunks.append(collect_diagnostics(logs))
    chunks.append(
        "## Чек-лист\n\n"
        "- [ ] Проверено на актуальной версии тулкита\n"
        "- [ ] Из логов удалены секреты и персональные пути\n"
        "- [ ] Приложен минимальный пример/координаты, если это ошибка геометрии"
    )
    return "\n\n".join(chunks)


def issue_url(title: str, body: str, labels: Sequence[str] = DEFAULT_LABELS) -> str:
    params = {"title": title, "body": body}
    if labels:
        params["labels"] = ",".join(labels)
    return f"https://github.com/{REPO}/issues/new?" + urllib.parse.urlencode(params)


def _gh_authenticated() -> bool:
    if not _tool_version("gh"):
        return False
    if run(["gh", "auth", "status"], timeout=30).returncode == 0:
        return True
    return bool(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))


def create_issue(
    title: str,
    description: str = "",
    steps: str = "",
    expected: str = "",
    logs: Sequence[str] = (),
    body_file: str | None = None,
    labels: Sequence[str] | None = None,
    dry_run: bool = False,
    print_url: bool = False,
    open_browser: bool = False,
    use_gh: bool = True,
) -> str | None:
    labels = list(DEFAULT_LABELS if labels is None else labels)
    body = build_issue_body(description, steps, expected, logs, body_file)
    url = issue_url(title, body, labels)
    if dry_run:
        print(f"Title: {title}")
        print(f"Labels: {', '.join(labels) if labels else '(none)'}")
        print("-" * 72)
        print(body)
        print("-" * 72)
        print(f"URL: {url}")
        return url
    if print_url or open_browser or not use_gh or not _gh_authenticated():
        print(url)
        if open_browser:
            webbrowser.open(url)
        return url
    cmd = ["gh", "issue", "create", "--repo", REPO, "--title", title, "--body", body]
    for label in labels:
        cmd.extend(["--label", label])
    result = run(cmd, cwd=ROOT)
    if result.returncode != 0 and labels and "label" in (result.stderr or "").lower():
        cmd = ["gh", "issue", "create", "--repo", REPO, "--title", title, "--body", body]
        result = run(cmd, cwd=ROOT)
    if result.returncode == 0:
        created = (result.stdout or "").strip().splitlines()[-1]
        print(created)
        return created
    print(result.stderr.strip() or result.stdout.strip(), file=sys.stderr)
    print(url)
    return url


def _parse_github_remote(url: str) -> tuple[str, str] | None:
    url = url.strip()
    match = re.search(r"github\.com[:/]([^/]+)/([^/\s]+?)(?:\.git)?$", url)
    if not match:
        return None
    return match.group(1), match.group(2)


def build_pr_body(
    description: str,
    body_file: str | None = None,
    tests: str = "",
) -> str:
    description = _read_body(description, body_file)
    chunks = [
        "## Что сделано / Summary\n\n" + (description.strip() or "_(не указано)_"),
    ]
    if tests.strip():
        chunks.append("## Проверка / Tests\n\n" + tests.strip())
    chunks.append(
        "## Чек-лист\n\n"
        "- [ ] `python -m unittest discover -s tests -v` проходит\n"
        "- [ ] Для изменений чертежей приложен/обновлён скриншот (без ПДн)\n"
        "- [ ] В коммитах и PR нет AI/бота-трейлеров и упоминаний генерации"
    )
    return "\n\n".join(chunks)


def create_pull_request(
    title: str,
    description: str = "",
    body_file: str | None = None,
    tests: str = "",
    branch: str = "",
    base: str = "main",
    commit_message: str = "",
    files: Sequence[str] | None = None,
    repo: str = REPO,
    draft: bool = False,
    dry_run: bool = False,
) -> str | None:
    if not _git(["rev-parse", "--is-inside-work-tree"]):
        raise RuntimeError("Текущая папка не является git-репозиторием")
    branch = branch.strip() or ("ai/fix-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    body = build_pr_body(description, body_file, tests)
    origin_url = _git(["remote", "get-url", "origin"])
    if not origin_url:
        raise RuntimeError("Не найден git remote 'origin'")
    parsed = _parse_github_remote(origin_url)
    if not parsed:
        raise RuntimeError(f"Не удалось разобрать GitHub remote: {origin_url}")
    owner, origin_repo = parsed
    origin_full = f"{owner}/{origin_repo}"

    plan = [
        f"git checkout -b {branch} (если ветки ещё нет)",
        "git add " + (" ".join(files) if files else "-A"),
        f"git commit -m {(commit_message or title)!r}",
        f"git push -u origin {branch}",
        f"gh pr create --repo {repo} --base {base} --title {title!r}",
    ]
    if dry_run:
        print("План PR:")
        for item in plan:
            print(" -", item)
        print("-" * 72)
        print(body)
        return None

    exists = run(["git", "rev-parse", "--verify", branch], cwd=ROOT).returncode == 0
    checkout = run(
        ["git", "checkout", branch] if exists else ["git", "checkout", "-b", branch],
        cwd=ROOT,
    )
    if checkout.returncode != 0:
        raise RuntimeError(checkout.stderr.strip() or checkout.stdout.strip())
    add = run(["git", "add", *(list(files) if files else ["-A"])], cwd=ROOT)
    if add.returncode != 0:
        raise RuntimeError(add.stderr.strip() or add.stdout.strip())
    status = _git(["status", "--porcelain"])
    if status:
        commit = run(
            ["git", "commit", "-m", commit_message or title],
            cwd=ROOT,
        )
        if commit.returncode != 0:
            raise RuntimeError(commit.stderr.strip() or commit.stdout.strip())
    else:
        print("Нет новых изменений для коммита — использую существующую ветку.")
    push = run(["git", "push", "-u", "origin", branch], cwd=ROOT, timeout=300)
    if push.returncode != 0:
        detail = (push.stderr or push.stdout or "").strip()
        raise RuntimeError(
            "Не удалось отправить ветку в origin. "
            "Сделай форк/проверь права и повтори, либо сформируй issue через "
            f"`python feedback.py issue ...`.\n{detail}"
        )
    if not _gh_authenticated():
        print(
            f"Ветка отправлена. Открой PR вручную: "
            f"https://github.com/{repo}/compare/{base}...{owner}:{branch}?expand=1"
        )
        return None
    head = branch if origin_full == repo else f"{owner}:{branch}"
    cmd = [
        "gh", "pr", "create",
        "--repo", repo,
        "--base", base,
        "--head", head,
        "--title", title,
        "--body", body,
    ]
    if draft:
        cmd.append("--draft")
    result = run(cmd, cwd=ROOT, timeout=300)
    if result.returncode == 0:
        created = (result.stdout or "").strip().splitlines()[-1]
        print(created)
        return created
    print(result.stderr.strip() or result.stdout.strip(), file=sys.stderr)
    print(f"https://github.com/{repo}/compare/{base}...{owner}:{branch}?expand=1")
    return None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Создать GitHub issue или PR для Kompas Drawing Toolkit с диагностикой."
    )
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)

    issue = sub.add_parser("issue", help="создать issue с логами и диагностикой")
    issue.add_argument("--title", required=True)
    issue.add_argument("--description", default="", help="краткое описание проблемы")
    issue.add_argument("--body-file", help="markdown-файл с описанием")
    issue.add_argument("--steps", default="", help="шаги воспроизведения")
    issue.add_argument("--expected", default="", help="ожидаемое поведение")
    issue.add_argument("--log", action="append", default=[], help="файл лога (можно несколько)")
    issue.add_argument("--label", action="append", default=[], help="метка GitHub (по умолчанию ai-reported)")
    issue.add_argument("--dry-run", action="store_true", help="показать тело issue, ничего не создавать")
    issue.add_argument("--print-url", action="store_true", help="вывести prefilled URL")
    issue.add_argument("--open", action="store_true", help="открыть prefilled issue в браузере")
    issue.add_argument("--no-gh", action="store_true", help="не использовать gh, только URL")

    pr = sub.add_parser("pr", help="подготовить ветку и создать pull request")
    pr.add_argument("--title", required=True)
    pr.add_argument("--description", default="")
    pr.add_argument("--body-file")
    pr.add_argument("--tests", default="", help="что было проверено")
    pr.add_argument("--branch", default="")
    pr.add_argument("--base", default="main")
    pr.add_argument("--commit-message", default="")
    pr.add_argument("--files", nargs="*", default=None)
    pr.add_argument("--repo", default=REPO)
    pr.add_argument("--draft", action="store_true")
    pr.add_argument("--dry-run", action="store_true")

    sub.add_parser("diagnose", help="показать диагностику окружения")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "issue":
            labels = args.label or None
            create_issue(
                title=args.title,
                description=args.description,
                steps=args.steps,
                expected=args.expected,
                logs=args.log,
                body_file=args.body_file,
                labels=labels,
                dry_run=args.dry_run,
                print_url=args.print_url,
                open_browser=args.open,
                use_gh=not args.no_gh,
            )
        elif args.command == "pr":
            create_pull_request(
                title=args.title,
                description=args.description,
                body_file=args.body_file,
                tests=args.tests,
                branch=args.branch,
                base=args.base,
                commit_message=args.commit_message,
                files=args.files,
                repo=args.repo,
                draft=args.draft,
                dry_run=args.dry_run,
            )
        elif args.command == "diagnose":
            print(collect_diagnostics())
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI should print a readable message
        print(f"feedback: {sanitize(exc)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
