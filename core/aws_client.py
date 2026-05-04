"""
AWS Client — boto3 session manager
Handles connection, credential validation, and service clients
"""

import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import streamlit as st


class AWSClient:
    def __init__(self, access_key: str = None, secret_key: str = None, region: str = "us-east-1"):
        self.region = region
        self.access_key = access_key
        self.secret_key = secret_key
        self._session = None
        self._clients = {}

    def _get_session(self):
        if self._session is None:
            if self.access_key and self.secret_key:
                self._session = boto3.Session(
                    aws_access_key_id=self.access_key,
                    aws_secret_access_key=self.secret_key,
                    region_name=self.region,
                )
            else:
                # Use IAM role / default credential chain
                self._session = boto3.Session(region_name=self.region)
        return self._session

    def get_client(self, service: str):
        if service not in self._clients:
            self._clients[service] = self._get_session().client(service)
        return self._clients[service]

    def test_connection(self) -> dict:
        """Validate credentials using STS"""
        try:
            sts = self.get_client("sts")
            identity = sts.get_caller_identity()
            return {
                "success": True,
                "account": identity["Account"],
                "arn": identity["Arn"],
                "user_id": identity["UserId"],
            }
        except NoCredentialsError:
            return {"success": False, "error": "No credentials found. Please provide Access Key & Secret Key."}
        except ClientError as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            return {"success": False, "error": f"Connection failed: {str(e)}"}

    @property
    def logs(self):
        return self.get_client("logs")

    @property
    def cloudwatch(self):
        return self.get_client("cloudwatch")

    @property
    def sns(self):
        return self.get_client("sns")

    @property
    def lambda_client(self):
        return self.get_client("lambda")

    @property
    def ssm(self):
        return self.get_client("ssm")


def get_aws_client() -> AWSClient:
    """Get the connected AWS client from session state."""
    return st.session_state.get("aws_client")


def is_connected() -> bool:
    return st.session_state.get("aws_connected", False)
