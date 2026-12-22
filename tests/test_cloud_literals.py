"""The cloud literal check fails on each planted identifier and passes the repository."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load() -> ModuleType:
    path = ROOT / "scripts" / "check_cloud_literals.py"
    spec = importlib.util.spec_from_file_location("check_cloud_literals_test", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load check_cloud_literals")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


check = _load()

# Built from pieces so this file holds no contiguous identifier.
ACCOUNT = "1234" + "5678" + "9012"
POOL = "us-east-1_" + "Abc123XyZ"
HOST = "api." + "service" + ".com"


def _plant(tmp_path: Path, relative: str, content: str) -> list[str]:
    target = tmp_path / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return [item.kind for item in check.scan(tmp_path)]


@pytest.mark.parametrize(
    ("relative", "content", "kind"),
    [
        ("infra/app.py", f'ACCOUNT = "{ACCOUNT}"\n', "account id"),
        ("infra/app.py", f'ARN = "arn:aws:iam::{ACCOUNT}:role/x"\n', "arn with an account id"),
        ("infra/app.py", f'POOL = "{POOL}"\n', "cognito pool id"),
        ("infra/app.py", f'URL = "https://{HOST}/v1"\n', "domain"),
        ("infra/sync/Dockerfile", f"ENV HOST={HOST}\n", "domain"),
        (
            ".github/workflows/deploy.yml",
            f"role: arn:aws:iam::{ACCOUNT}:role/x\n",
            "arn with an account id",
        ),
        (".github/workflows/deploy.yml", f"url: https://{HOST}\n", "domain"),
        ("infra/cdk.json", f'{{"account": "{ACCOUNT}"}}\n', "account id"),
        ("src/oura_lab/backend/aws/x.py", f'HOST = "{HOST}"\n', "domain"),
    ],
)
def test_planted_identifier_is_found(
    tmp_path: Path, relative: str, content: str, kind: str
) -> None:
    """Each kind of literal is reported in each scanned area."""
    assert _plant(tmp_path, relative, content) == [kind]


@pytest.mark.parametrize(
    ("relative", "content"),
    [
        ("infra/app.py", "import aws_cdk.aws_s3 as s3\nvalue = s3.Bucket.attribute\n"),
        ("infra/app.py", 'PRINCIPAL = "lambda.amazonaws.com"\n'),
        ("infra/app.py", "# see https://" + HOST + " in a comment\nX = 1\n"),
        ("infra/app.py", 'HANDLER = "oura_lab.backend.aws.lambda_sync.lambda_handler"\n'),
        (
            "infra/sync/Dockerfile",
            "FROM public.ecr.aws/lambda/python:3.13\nFROM ghcr.io/astral-sh/uv:0.14.0\n",
        ),
        (
            ".github/workflows/ci.yml",
            "uses: actions/checkout@v7.0.1\nrun: npx aws-cdk@2.1151.0 synth\n",
        ),
        (".github/workflows/ci.yml", "sha: " + "a" * 12 + ACCOUNT + "b" * 16 + "\n"),
        ("infra/app.py", 'TOKEN = "${AWS::AccountId}"\nSHORT = "12345678901"\n'),
        ("docs/backend.md", f"{HOST} {ACCOUNT}\n"),
    ],
)
def test_ordinary_code_and_tokens_pass(tmp_path: Path, relative: str, content: str) -> None:
    """Attribute access, service principals, registries, tokens, and unscanned areas are clean."""
    assert _plant(tmp_path, relative, content) == []


def test_the_report_does_not_print_the_value(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The finding names the file, the line, and the kind only."""
    _plant(tmp_path, "infra/app.py", f'ACCOUNT = "{ACCOUNT}"\n')
    assert check.main(["--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert err.strip() == "infra/app.py:1: account id"
    assert ACCOUNT not in err


def test_a_multiline_string_reports_the_right_line(tmp_path: Path) -> None:
    """The line number points inside the literal."""
    target = tmp_path / "infra" / "app.py"
    target.parent.mkdir(parents=True)
    target.write_text(f'TEXT = """first\nsecond {ACCOUNT}\n"""\n', encoding="utf-8")
    assert [(v.line, v.kind) for v in check.scan(tmp_path)] == [(2, "account id")]


def test_the_repository_is_clean() -> None:
    """The scanned areas of this repository hold no identifier."""
    assert check.scan(ROOT) == []
    assert check.main([]) == 0
