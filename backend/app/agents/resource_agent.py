from datetime import datetime
from app.aws.ec2 import get_ec2_instances, get_ebs_volumes
from app.aws.rds import get_rds_instances
from app.aws.s3 import get_s3_buckets
from app.database.connection import get_db_connection, is_mysql


def save_resource(
    resource_id,
    resource_type,
    resource_name=None,
    region=None,
    state=None,
    instance_type=None,
    engine=None,
    size_gb=None,
    tenant_id=2
):
    conn = get_db_connection()
    cursor = conn.cursor()

    if is_mysql():
        query = """
            INSERT INTO resources (
                tenant_id,
                resource_id,
                resource_type,
                resource_name,
                region,
                state,
                instance_type,
                engine,
                size_gb,
                discovered_at,
                last_seen_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                resource_type = VALUES(resource_type),
                resource_name = VALUES(resource_name),
                region = VALUES(region),
                state = VALUES(state),
                instance_type = VALUES(instance_type),
                engine = VALUES(engine),
                size_gb = VALUES(size_gb),
                last_seen_at = VALUES(last_seen_at)
        """
    else:
        query = """
            INSERT INTO resources (
                tenant_id,
                resource_id,
                resource_type,
                resource_name,
                region,
                state,
                instance_type,
                engine,
                size_gb,
                discovered_at,
                last_seen_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (tenant_id, resource_id)
            DO UPDATE SET
                resource_type = EXCLUDED.resource_type,
                resource_name = EXCLUDED.resource_name,
                region = EXCLUDED.region,
                state = EXCLUDED.state,
                instance_type = EXCLUDED.instance_type,
                engine = EXCLUDED.engine,
                size_gb = EXCLUDED.size_gb,
                last_seen_at = EXCLUDED.last_seen_at
        """

    now = datetime.now()

    cursor.execute(
        query,
        (
            tenant_id,
            resource_id,
            resource_type,
            resource_name,
            region,
            state,
            instance_type,
            engine,
            size_gb,
            now,
            now
        )
    )

    conn.commit()
    cursor.close()
    conn.close()


def discover_ec2(tenant_id=2, region=None):
    print(f"\n[Tenant {tenant_id}] Discovering EC2 instances in {region or 'default region'}...")
    instances = get_ec2_instances(region=region, tenant_id=tenant_id)

    for instance in instances:
        save_resource(
            resource_id=instance["instance_id"],
            resource_type="EC2",
            resource_name=instance["instance_name"],
            region=instance["region"],
            state=instance["state"],
            instance_type=instance["instance_type"],
            tenant_id=tenant_id
        )

    print(f"EC2 resources discovered: {len(instances)}")
    return instances


def discover_rds(tenant_id=2, region=None):
    print(f"\n[Tenant {tenant_id}] Discovering RDS instances...")
    databases = get_rds_instances(region=region, tenant_id=tenant_id)

    for db in databases:
        save_resource(
            resource_id=db["db_identifier"],
            resource_type="RDS",
            resource_name=db["db_identifier"],
            region=db["region"],
            state=db["status"],
            engine=db["engine"],
            tenant_id=tenant_id
        )

    print(f"RDS resources discovered: {len(databases)}")
    return databases


def discover_ebs(tenant_id=2, region=None):
    print(f"\n[Tenant {tenant_id}] Discovering EBS volumes...")
    volumes = get_ebs_volumes(region=region, tenant_id=tenant_id)

    for vol in volumes:
        save_resource(
            resource_id=vol["volume_id"],
            resource_type="EBS",
            resource_name=vol["volume_name"],
            region=vol["region"],
            state=vol["state"],
            instance_type=vol["volume_type"],
            size_gb=vol["size_gb"],
            tenant_id=tenant_id
        )

    print(f"EBS resources discovered: {len(volumes)}")
    return volumes


def discover_s3(tenant_id=2):
    print(f"\n[Tenant {tenant_id}] Discovering S3 buckets...")
    buckets = get_s3_buckets(tenant_id=tenant_id)

    for bucket in buckets:
        save_resource(
            resource_id=bucket["bucket_name"],
            resource_type="S3",
            resource_name=bucket["bucket_name"],
            region="global",
            state="active",
            tenant_id=tenant_id
        )

    print(f"S3 resources discovered: {len(buckets)}")
    return buckets


def discover_resources(tenant_id=2, region=None):
    print("\n" + "=" * 60)
    print(f"RESOURCE DISCOVERY AGENT — TENANT {tenant_id}")
    print("=" * 60)

    ec2_resources = discover_ec2(tenant_id=tenant_id, region=region)
    rds_resources = discover_rds(tenant_id=tenant_id, region=region)
    ebs_resources = discover_ebs(tenant_id=tenant_id, region=region)
    s3_resources = discover_s3(tenant_id=tenant_id)

    all_discovered = (
        [i["instance_id"] for i in ec2_resources] +
        [d["db_identifier"] for d in rds_resources] +
        [v["volume_id"] for v in ebs_resources] +
        [b["bucket_name"] for b in s3_resources]
    )

    # Clean up stale/phantom resources for this tenant that are no longer in AWS
    conn = get_db_connection()
    cursor = conn.cursor()
    if all_discovered:
        format_strings = ','.join(['%s'] * len(all_discovered))
        cursor.execute(
            f"DELETE FROM resources WHERE tenant_id = %s AND resource_id NOT IN ({format_strings})",
            [tenant_id] + all_discovered
        )
    conn.commit()

    # Update cloud_credentials discovered_resources count
    total_count = len(all_discovered)
    cursor.execute("""
        UPDATE cloud_credentials
        SET discovered_resources = %s, last_validated_at = NOW()
        WHERE tenant_id = %s
    """, (total_count, tenant_id))
    conn.commit()

    cursor.close()
    conn.close()

    print(f"\nRESOURCE DISCOVERY COMPLETED — Total live resources: {total_count}")
    print("=" * 60)

    return {
        "ec2": ec2_resources,
        "rds": rds_resources,
        "ebs": ebs_resources,
        "s3": s3_resources,
        "total": total_count
    }


if __name__ == "__main__":
    discover_resources(tenant_id=2)
