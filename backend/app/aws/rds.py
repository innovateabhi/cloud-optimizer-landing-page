from app.aws.client import get_rds_client


def get_rds_instances(region=None, tenant_id=None):
    rds = get_rds_client(region=region, tenant_id=tenant_id)
    try:
        response = rds.describe_db_instances()
    except Exception as e:
        print(f"AWS describe_db_instances error for tenant {tenant_id} region {region}: {e}")
        return []

    databases = []

    for db in response.get("DBInstances", []):
        databases.append({
            "db_identifier": db["DBInstanceIdentifier"],
            "engine": db["Engine"],
            "engine_version": db.get("EngineVersion"),
            "db_instance_class": db["DBInstanceClass"],
            "status": db["DBInstanceStatus"],
            "region": rds.meta.region_name
        })

    return databases
