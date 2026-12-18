import logging
import uuid
from functools import cache
from typing import IO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


class _S3Service:
    """
    Service for interacting with an S3 bucket.

    Do not create multiple instances of this class: it is thread-safe and should be shared across the app.
    one instance is created at app startup and cached by `get_s3_service()`.
    """

    def __init__(self, bucket_name: str) -> None:
        """
        Return S3 Service connected to the bucket.

        Main operations are adding, removing, or getting URLs to objects.
        """
        # A client (not a resource), because one instance is shared across threads:
        # boto3 clients are thread-safe, resources are not.
        if settings.s3_is_local:
            self.s3_client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                config=Config(
                    s3={"addressing_style": "path"}
                ),  # needed for local servers
            )
        else:
            self.s3_client = boto3.client(
                service_name="s3",
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                region_name=settings.S3_REGION,
            )
        self.bucket_name = bucket_name

    def ensure_bucket_exists(self) -> None:
        """Check the bucket exists. Locally (RustFS) create it if missing; on AWS raise."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            error_code = ((e.response or {}).get("Error") or {}).get("Code")
            if error_code == "404":
                self.s3_client.create_bucket(Bucket=self.bucket_name)
                return
            logger.exception("Error checking S3 bucket existence")
            raise

    def upload_file(
        self, file: IO[bytes], content_type: str, file_key: str | None = None
    ) -> str:
        """Upload a file to the bucket and return its key (store it in the DB)."""
        if not file_key:
            file_key = str(uuid.uuid4())

        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=file_key,
            Body=file,
            ContentType=content_type,
        )
        return file_key

    def delete_file(self, file_key: str) -> None:
        """Delete a file from the bucket."""
        self.s3_client.delete_object(Bucket=self.bucket_name, Key=file_key)

    def generate_presigned_url(
        self, file_key: str, expires_in: int = 3600
    ) -> str:
        """Return a temporary URL for viewing/downloading `file_key`.

        Signing happens locally: this does not check that the file exists.
        """
        return self.s3_client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket_name, "Key": file_key},
            ExpiresIn=expires_in,
        )


# Public name for type annotations only. Calling it raises TypeError,
# so the instance has to come from get_s3_service().
type S3Service = _S3Service


@cache
def get_s3_service() -> _S3Service:
    """Return the app's single shared S3Service (created on first call)."""
    return _S3Service(settings.S3_BUCKET)
