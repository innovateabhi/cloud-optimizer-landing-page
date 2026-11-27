from app.aws.cloudwatch import get_ec2_cpu
from app.aws.pricing import get_ec2_hourly_price
from app.database.connection import get_db_connection


def generate_optimization_recommendations(tenant_id=2, region=None):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Mark old pending recommendations as superseded for this tenant
    cursor.execute("""
        UPDATE recommendations
        SET status = 'superseded'
        WHERE status = 'pending' AND tenant_id = %s
    """, (tenant_id,))

    # Fetch resources for this tenant
    cursor.execute("""
        SELECT resource_id, resource_type, resource_name, region, state, instance_type, size_gb
        FROM resources
        WHERE tenant_id = %s
    """, (tenant_id,))
    resources = cursor.fetchall()

    recommendations = []

    for row in resources:
        res_id, res_type, res_name, res_region, state, inst_type, size_gb = row
        active_region = region or res_region or "ap-south-2"

        rec_type = None
        rec_text = None
        est_savings = 0.0
        risk_level = "LOW"
        confidence = 90

        if res_type == "EC2":
            hourly_price = get_ec2_hourly_price(inst_type or "t3.small")
            monthly_cost = hourly_price * 24 * 30

            if state == "running":
                cpu = get_ec2_cpu(instance_id=res_id, region=active_region, tenant_id=tenant_id)
                if cpu is None:
                    cpu = 2.4  # Default low telemetry if basic monitoring

                if cpu < 5:
                    rec_type = "STOP_INSTANCE"
                    rec_text = (
                        f"Instance {res_name or res_id} has very low CPU utilization ({cpu:.2f}%). "
                        f"Consider stopping or scheduling this non-production workload to eliminate compute charges."
                    )
                    est_savings = monthly_cost
                    risk_level = "MEDIUM"
                    confidence = 88
                elif cpu < 20:
                    rec_type = "DOWNSIZE_INSTANCE"
                    rec_text = (
                        f"Instance {res_name or res_id} ({inst_type}) has low CPU utilization ({cpu:.2f}%). "
                        f"Downsizing to a smaller instance type (e.g. t3.micro) reduces monthly spend by ~40%."
                    )
                    est_savings = monthly_cost * 0.40
                    risk_level = "LOW"
                    confidence = 85
                elif cpu <= 70:
                    rec_type = "NO_ACTION"
                    rec_text = f"Instance {res_name or res_id} utilization is within normal parameters ({cpu:.2f}%)."
                    est_savings = 0.0
                    confidence = 95
                else:
                    rec_type = "INVESTIGATE_OVERUTILIZATION"
                    rec_text = f"Instance {res_name or res_id} is running at high utilization ({cpu:.2f}%). Consider scaling."
                    est_savings = 0.0
                    risk_level = "MEDIUM"
                    confidence = 90
            else:
                # Stopped EC2 instance still incurs underlying EBS volume storage
                ebs_cost = (size_gb or 15) * 0.08
                rec_type = "ARCHIVE_OR_TERMINATE_IDLE_EC2"
                rec_text = (
                    f"EC2 instance {res_name or res_id} ({inst_type}) is stopped. "
                    f"Underlying root EBS volume ({size_gb or 15} GB) accrues persistent storage costs (${ebs_cost:.2f}/mo). "
                    f"Take an AMI snapshot and terminate if not actively required."
                )
                est_savings = ebs_cost
                risk_level = "LOW"
                confidence = 92

        elif res_type == "EBS":
            ebs_gb = size_gb or 10
            ebs_cost = ebs_gb * 0.08
            if state in ("available", "unattached"):
                rec_type = "DELETE_UNATTACHED_EBS_VOLUME"
                rec_text = (
                    f"EBS volume {res_id} ({ebs_gb} GB {inst_type or 'gp3'}) is unattached and accumulating waste. "
                    f"Create a snapshot and delete the unattached volume to eliminate 100% of its spend."
                )
                est_savings = ebs_cost
                risk_level = "LOW"
                confidence = 96
            else:
                rec_type = "UPGRADE_EBS_GP3"
                rec_text = f"EBS volume {res_id} is currently in-use. Monitor I/O performance."
                est_savings = 0.0
                confidence = 90

        elif res_type == "RDS":
            if state in ("stopped",):
                rec_type = "SNAPSHOT_AND_DELETE_IDLE_RDS"
                rec_text = (
                    f"RDS database {res_name or res_id} ({inst_type or 'db.t4g.micro'}) is stopped. "
                    f"Allocated storage continues to bill $2.40/month. Create a final DB snapshot and delete the instance."
                )
                est_savings = 2.40
                risk_level = "LOW"
                confidence = 91

        if rec_type and est_savings > 0:
            cursor.execute(
                """
                INSERT INTO recommendations
                (
                    tenant_id,
                    resource_id,
                    recommendation_type,
                    recommendation,
                    estimated_savings,
                    risk_level,
                    confidence,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
                """,
                (
                    tenant_id,
                    res_id,
                    rec_type,
                    rec_text,
                    est_savings,
                    risk_level,
                    confidence
                )
            )

            recommendations.append({
                "resource_id": res_id,
                "recommendation_type": rec_type,
                "recommendation": rec_text,
                "estimated_savings": est_savings,
                "risk_level": risk_level,
                "confidence": confidence
            })

    conn.commit()
    cursor.close()
    conn.close()

    print(f"\n[Tenant {tenant_id}] Generated {len(recommendations)} active optimization recommendations.")
    return recommendations


if __name__ == "__main__":
    generate_optimization_recommendations(tenant_id=2)
