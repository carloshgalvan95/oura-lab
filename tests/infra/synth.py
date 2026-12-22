"""Synthesize the backend stack in memory. No credential, no context lookup."""

from __future__ import annotations

import copy
import functools
import json
from pathlib import Path
from typing import Any

import aws_cdk as cdk
from aws_cdk.assertions import Template

from oura_lab_backend.config import REGION, EnvironmentConfig, load_config
from oura_lab_backend.stack import BackendStack

Doc = dict[str, Any]


@functools.cache
def _synth(frozen: tuple[tuple[str, str], ...]) -> str:
    app = cdk.App(context=dict(frozen))
    config = load_config(app, environ={})
    stack = BackendStack(
        app, f"oura-lab-{config.name}", config=config, env=cdk.Environment(region=REGION)
    )
    return json.dumps(Template.from_stack(stack).to_json())


def template(**context: str) -> Doc:
    """Return a fresh copy of the synthesized template for a context."""
    loaded: Doc = json.loads(_synth(tuple(sorted(context.items()))))
    return copy.deepcopy(loaded)


def synth_to(outdir: Path, **context: str) -> Path:
    """Synthesize into ``outdir`` and return the cloud assembly directory."""
    app = cdk.App(outdir=str(outdir), context=dict(context))
    config = load_config(app, environ={})
    BackendStack(app, f"oura-lab-{config.name}", config=config, env=cdk.Environment(region=REGION))
    return Path(app.synth().directory)


def build_stack(**context: str) -> BackendStack:
    """Build the stack without synthesizing, so a test can change it first."""
    app = cdk.App(context=dict(context))
    config = load_config(app, environ={})
    return BackendStack(
        app, f"oura-lab-{config.name}", config=config, env=cdk.Environment(region=REGION)
    )


def template_for_config(config: EnvironmentConfig) -> Doc:
    """Return the synthesized template of a stack built from an explicit config."""
    app = cdk.App()
    stack = BackendStack(
        app, f"oura-lab-{config.name}", config=config, env=cdk.Environment(region=REGION)
    )
    return dict(Template.from_stack(stack).to_json())


def synthesize(stack: BackendStack) -> Doc:
    """Return the template of a stack built with ``build_stack``."""
    return dict(Template.from_stack(stack).to_json())
