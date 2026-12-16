"""Persist pipeline objects locally or in an S3-compatible bucket."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from gridpulse.config import Settings, require_env


class LocalStore:
    def __init__(self, directory: Path):
        self.directory = directory

    def put(self, key: str, body: bytes) -> None:
        path = self.directory / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            stream.write(body)
        try:
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)

    def get(self, key: str) -> bytes:
        return (self.directory / key).read_bytes()


class S3Store:
    def __init__(self) -> None:
        import boto3
        from botocore.config import Config

        self.bucket = os.getenv("MINIO_BUCKET", "gridpulse")
        self.client = boto3.client(
            "s3",
            endpoint_url=require_env("MINIO_ENDPOINT"),
            aws_access_key_id=require_env("MINIO_ACCESS_KEY"),
            aws_secret_access_key=require_env("MINIO_SECRET_KEY"),
            region_name="us-east-1",
            config=Config(s3={"addressing_style": "path"}),
        )

    def put(self, key: str, body: bytes) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=body)

    def get(self, key: str) -> bytes:
        with self.client.get_object(Bucket=self.bucket, Key=key)["Body"] as stream:
            return stream.read()


def make_store(settings: Settings) -> LocalStore | S3Store:
    if settings.backend == "local":
        return LocalStore(settings.data)
    if settings.backend == "s3":
        return S3Store()
    raise ValueError("STORAGE_BACKEND must be local or s3")
