from app.database.connection import get_db_connection
from app.llm.ollama_client import generate


def generate_recommendations(tenant_id=2):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            id,
            resource_id,
            recommendation_type,
            recommendation,
            estimated_savings,
            risk_level,
            confidence
        FROM recommendations
        WHERE status = 'pending' AND tenant_id = %s
        ORDER BY id;
        """,
        (tenant_id,)
    )

    rows = cursor.fetchall()
    results = []

    for row in rows:
        (
            recommendation_id,
            resource_id,
            recommendation_type,
            existing_recommendation,
            estimated_savings,
            risk_level,
            confidence
        ) = row

        estimated_savings = float(estimated_savings or 0)
        confidence = float(confidence or 0)

        results.append({
            "recommendation_id": recommendation_id,
            "resource_id": resource_id,
            "recommendation_type": recommendation_type,
            "recommendation": existing_recommendation,
            "estimated_savings": estimated_savings,
            "risk_level": risk_level,
            "confidence": confidence
        })

    cursor.close()
    conn.close()

    print(f"\n[Tenant {tenant_id}] Returning {len(results)} finalized recommendations.")
    return results


if __name__ == "__main__":
    generate_recommendations(tenant_id=2)
