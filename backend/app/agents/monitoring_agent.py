from datetime import datetime
from app.aws.cloudwatch import get_ec2_cpu, get_rds_cpu
from app.database.connection import get_db_connection


def save_metric(
    resource_id,
    metric_name,
    metric_value,
    unit,
    tenant_id=2
):
    if metric_value is None:
        return

    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        INSERT INTO metrics (
            tenant_id,
            resource_id,
            metric_name,
            metric_value,
            unit,
            timestamp
        )
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    cursor.execute(
        query,
        (
            tenant_id,
            resource_id,
            metric_name,
            metric_value,
            unit,
            datetime.now()
        )
    )

    conn.commit()
    cursor.close()
    conn.close()


def monitor_ec2(tenant_id=2, region=None):
    print(f"\n[Tenant {tenant_id}] Monitoring EC2 instances...")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            resource_id,
            region,
            state
        FROM resources
        WHERE tenant_id = %s AND resource_type = 'EC2'
    """, (tenant_id,))

    resources = cursor.fetchall()
    cursor.close()
    conn.close()

    for resource_id, res_region, state in resources:
        active_region = region or res_region
        if state != "running":
            print(f"Skipping EC2 {resource_id} (state: {state})")
            continue

        cpu = get_ec2_cpu(
            instance_id=resource_id,
            region=active_region,
            tenant_id=tenant_id
        )

        if cpu is None:
            print(f"No CPU data available for {resource_id}")
            continue

        print(f"EC2 {resource_id} CPU: {cpu:.2f}%")

        save_metric(
            resource_id=resource_id,
            metric_name="CPUUtilization",
            metric_value=cpu,
            unit="Percent",
            tenant_id=tenant_id
        )


def monitor_rds(tenant_id=2, region=None):
    print(f"\n[Tenant {tenant_id}] Monitoring RDS instances...")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            resource_id,
            region,
            state
        FROM resources
        WHERE tenant_id = %s AND resource_type = 'RDS'
    """, (tenant_id,))

    resources = cursor.fetchall()
    cursor.close()
    conn.close()

    for resource_id, res_region, state in resources:
        active_region = region or res_region
        if state not in ("available", "running"):
            print(f"Skipping RDS {resource_id} (state: {state})")
            continue

        cpu = get_rds_cpu(
            db_identifier=resource_id,
            region=active_region,
            tenant_id=tenant_id
        )

        if cpu is None:
            print(f"No CPU data available for {resource_id}")
            continue

        print(f"RDS {resource_id} CPU: {cpu:.2f}%")

        save_metric(
            resource_id=resource_id,
            metric_name="CPUUtilization",
            metric_value=cpu,
            unit="Percent",
            tenant_id=tenant_id
        )


def monitor_resources(tenant_id=2, region=None):
    print("\n" + "=" * 60)
    print(f"MONITORING AGENT — TENANT {tenant_id}")
    print("=" * 60)

    monitor_ec2(tenant_id=tenant_id, region=region)
    monitor_rds(tenant_id=tenant_id, region=region)

    print("\n" + "=" * 60)
    print("MONITORING COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    monitor_resources(tenant_id=2)
