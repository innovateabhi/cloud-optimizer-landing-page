from app.database.connection import get_db_connection


def calculate_risk(tenant_id=2):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get pending recommendations for this tenant
    cursor.execute(
        """
        SELECT
            id,
            resource_id,
            recommendation_type,
            estimated_savings,
            risk_level,
            confidence
        FROM recommendations
        WHERE status = 'pending' AND tenant_id = %s
        ORDER BY id;
        """,
        (tenant_id,)
    )

    recommendations = cursor.fetchall()
    results = []

    for row in recommendations:
        (
            recommendation_id,
            resource_id,
            recommendation_type,
            estimated_savings,
            current_risk,
            current_confidence
        ) = row

        if recommendation_type == "STOP_INSTANCE":
            risk_level = "MEDIUM"
            confidence = 85
        elif recommendation_type == "DOWNSIZE_INSTANCE":
            risk_level = "LOW"
            confidence = 88
        elif recommendation_type == "ARCHIVE_OR_TERMINATE_IDLE_EC2":
            risk_level = "LOW"
            confidence = 92
        elif recommendation_type == "DELETE_UNATTACHED_EBS_VOLUME":
            risk_level = "LOW"
            confidence = 96
        elif recommendation_type == "SNAPSHOT_AND_DELETE_IDLE_RDS":
            risk_level = "LOW"
            confidence = 90
        elif recommendation_type == "INVESTIGATE_OVERUTILIZATION":
            risk_level = "MEDIUM"
            confidence = 85
        else:
            risk_level = "LOW"
            confidence = 95

        cursor.execute(
            """
            UPDATE recommendations
            SET
                risk_level = %s,
                confidence = %s
            WHERE id = %s
            """,
            (
                risk_level,
                confidence,
                recommendation_id
            )
        )

        results.append({
            "recommendation_id": recommendation_id,
            "resource_id": resource_id,
            "recommendation_type": recommendation_type,
            "risk_level": risk_level,
            "confidence": confidence
        })

    conn.commit()
    cursor.close()
    conn.close()

    print(f"\n[Tenant {tenant_id}] Risk analysis evaluated for {len(results)} recommendations.")
    return results


if __name__ == "__main__":
    calculate_risk(tenant_id=2)
