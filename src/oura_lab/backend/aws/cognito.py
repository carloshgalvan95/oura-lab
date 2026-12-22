"""``AccountDirectory`` over the Cognito user pool."""

from __future__ import annotations

from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from oura_lab.backend.aws.errors import error_code
from oura_lab.backend.identity import Sub

if TYPE_CHECKING:
    from types_boto3_cognito_idp import CognitoIdentityProviderClient


class CognitoAccountDirectory:
    """Deletes a user's account from one user pool.

    The ``sub`` is passed as the user name. A pool that signs users in with an
    email address still accepts the ``sub`` for administrative calls. That
    behavior is not verified against a live pool yet.
    """

    def __init__(self, client: CognitoIdentityProviderClient, user_pool_id: str) -> None:
        self._client = client
        self._pool = user_pool_id

    def delete_user(self, sub: Sub) -> None:
        """Delete the account. Does nothing when it is already gone."""
        try:
            self._client.admin_delete_user(UserPoolId=self._pool, Username=sub)
        except ClientError as error:
            if error_code(error) != "UserNotFoundException":
                raise
