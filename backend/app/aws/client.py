import os
import boto3
from app.config import AWS_REGION
from app.database.connection import get_db_connection


def get_session_for_tenant(tenant_id=None, region=None):
    """
    Returns a boto3.Session for a tenant based on cloud_credentials,
    falling back to the host default AWS credentials if tenant has no custom keys
    or if STS AssumeRole is not configured.
    """
    target_region = region or AWS_REGION

    if not tenant_id:
        return boto3.Session(region_name=target_region)

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT auth_type, role_arn, external_id, access_key_id, secret_access_key, region
            FROM cloud_credentials
            WHERE tenant_id = %s
            ORDER BY id DESC
            LIMIT 1
        """, (tenant_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if not row:
            return boto3.Session(region_name=target_region)

        auth_type, role_arn, ext_id, ak_id, sk_key, cred_region = row
        active_region = region or cred_region or target_region

        # Direct access keys
        if auth_type == "access_keys" and ak_id and sk_key and not ak_id.endswith("EXAMPLE"):
            return boto3.Session(
                aws_access_key_id=ak_id,
                aws_secret_access_key=sk_key,
                region_name=active_region
            )

        # Assume Role
        if auth_type == "assume_role" and role_arn:
            try:
                sts = boto3.client("sts", region_name=active_region)
                params = {
                    "RoleArn": role_arn,
                    "RoleSessionName": f"CloudOptimizer-Scan-Tenant{tenant_id}"
                }
                if ext_id:
                    params["ExternalId"] = ext_id
                assumed = sts.assume_role(**params)
                creds = assumed["Credentials"]
                return boto3.Session(
                    aws_access_key_id=creds["AccessKeyId"],
                    aws_secret_access_key=creds["SecretAccessKey"],
                    aws_session_token=creds["SessionToken"],
                    region_name=active_region
                )
            except Exception as e:
                # Fallback to host default credentials (e.g. terra-admin IAM)
                pass

        return boto3.Session(region_name=active_region)

    except Exception as e:
        return boto3.Session(region_name=target_region)


def get_ec2_client(region=None, tenant_id=None):
    session = get_session_for_tenant(tenant_id, region)
    return session.client("ec2", region_name=region or session.region_name or AWS_REGION)


def get_rds_client(region=None, tenant_id=None):
    session = get_session_for_tenant(tenant_id, region)
    return session.client("rds", region_name=region or session.region_name or AWS_REGION)


def get_s3_client(region=None, tenant_id=None):
    session = get_session_for_tenant(tenant_id, region)
    return session.client("s3", region_name=region or session.region_name or AWS_REGION)


def get_cloudwatch_client(region=None, tenant_id=None):
    session = get_session_for_tenant(tenant_id, region)
    return session.client("cloudwatch", region_name=region or session.region_name or AWS_REGION)


def get_cost_explorer_client(tenant_id=None):
    session = get_session_for_tenant(tenant_id, "us-east-1")
    return session.client("ce", region_name="us-east-1")


def get_pricing_client(tenant_id=None):
    session = get_session_for_tenant(tenant_id, "us-east-1")
    return session.client("pricing", region_name="us-east-1")
