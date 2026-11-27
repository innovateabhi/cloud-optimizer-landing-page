from app.aws.client import get_s3_client


def get_s3_buckets(region=None, tenant_id=None):
    s3 = get_s3_client(region=region, tenant_id=tenant_id)
    try:
        response = s3.list_buckets()
    except Exception as e:
        print(f"AWS list_buckets error for tenant {tenant_id}: {e}")
        return []

    buckets = []

    for bucket in response.get("Buckets", []):
        buckets.append({
            "bucket_name": bucket["Name"],
            "creation_date": bucket["CreationDate"]
        })

    return buckets
