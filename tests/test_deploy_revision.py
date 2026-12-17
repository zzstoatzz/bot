"""A checkout can replace the very script performing the deployment."""

import os
import subprocess
from pathlib import Path


def test_deploy_uses_target_script_and_revision(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "outer.git"))
    # git rebase -x exports repository paths that take precedence over cwd.
    for name in subprocess.check_output(
        ["git", "rev-parse", "--local-env-vars"], text=True
    ).splitlines():
        monkeypatch.delenv(name, raising=False)

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            text=True,
        ).strip()

    git("init", "-q")
    assert (tmp_path / ".git").is_dir()
    git("remote", "add", "origin", ".")
    script = Path("deploy/heavypad/deploy.sh")
    target = tmp_path / script
    target.parent.mkdir(parents=True)
    source = script.read_text()
    target.write_text(source.replace("PHI_REVISION=", "OLD_BUILD="))
    target.chmod(0o755)
    git("add", str(script))
    git("commit", "-qm", "old")
    target.write_text(source)
    git("commit", "-qam", "new")
    revision = git("rev-parse", "HEAD")
    git("checkout", "--detach", "-q", "HEAD~1")

    docker = tmp_path / "docker"
    docker.write_text('#!/bin/sh\necho "$@"\nexit 42\n')
    docker.chmod(0o755)
    run = subprocess.run(
        [str(target), revision],
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )
    assert run.returncode == 42, run.stderr
    assert f"PHI_REVISION={revision}" in run.stdout
