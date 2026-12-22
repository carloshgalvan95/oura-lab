"""CDK entrypoint. ``cdk synth -c env=dev`` or ``-c env=prod``. Nothing here deploys."""

import aws_cdk as cdk

from oura_lab_backend.config import REGION, load_config
from oura_lab_backend.stack import BackendStack

app = cdk.App()
config = load_config(app)
BackendStack(
    app,
    f"oura-lab-{config.name}",
    config=config,
    env=cdk.Environment(region=REGION),
)
app.synth()
