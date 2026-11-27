from datetime import date, timedelta
from app.aws.pricing import get_ec2_hourly_price
from app.database.connection import get_db_connection


def calculate_ec2_costs(tenant_id=2, region=None):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Query resources for this tenant
    cursor.execute("""
        SELECT resource_id, resource_type, instance_type, region, state, size_gb
        FROM resources
        WHERE tenant_id = %s
    """, (tenant_id,))
    resources = cursor.fetchall()

    results = []
    start_date = date.today() - timedelta(days=30)
    end_date = date.today()

    for row in resources:
        res_id, res_type, inst_type, res_region, state, size_gb = row
        active_region = region or res_region or "ap-south-2"

        if res_type == "EC2":
            hourly_price = get_ec2_hourly_price(inst_type or "t3.small")
            if state == "running":
                daily_cost = hourly_price * 24
                monthly_cost = daily_cost * 30
            else:
                # Stopped EC2 instance only incurs attached EBS volume storage ($0.08/GB)
                ebs_gb = size_gb or 15
                monthly_cost = ebs_gb * 0.08
                daily_cost = monthly_cost / 30
                hourly_price = daily_cost / 24

        elif res_type == "EBS":
            # EBS gp3 is $0.08/GB-month
            ebs_gb = size_gb or 10
            monthly_cost = ebs_gb * 0.08
            daily_cost = monthly_cost / 30
            hourly_price = daily_cost / 24

        elif res_type == "RDS":
            # RDS t4g.micro standard monthly cost ~$12.40 (or storage only if stopped ~$1.60)
            if state in ("available", "running"):
                monthly_cost = 14.60
            else:
                monthly_cost = 2.40  # 20GB gp3 storage
            daily_cost = monthly_cost / 30
            hourly_price = daily_cost / 24
        else:
            monthly_cost = 0.50
            daily_cost = monthly_cost / 30
            hourly_price = daily_cost / 24

        cursor.execute(
            """
            INSERT INTO costs
            (
                tenant_id,
                resource_id,
                service,
                region,
                cost_amount,
                currency,
                start_date,
                end_date
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                tenant_id,
                res_id,
                res_type,
                active_region,
                monthly_cost,
                "USD",
                start_date,
                end_date
            )
        )

        results.append({
            "resource_id": res_id,
            "service": res_type,
            "region": active_region,
            "hourly_cost": hourly_price,
            "daily_cost": daily_cost,
            "monthly_cost": monthly_cost
        })

    conn.commit()
    cursor.close()
    conn.close()

    return results


if __name__ == "__main__":
    print("\nEC2 COST AGENT")
    print("=" * 60)
    costs = calculate_ec2_costs(tenant_id=2)
    print(f"Resources processed: {len(costs)}")
