from app.aws.client import get_ec2_client


def get_ec2_instances(region=None, tenant_id=None):
    ec2 = get_ec2_client(region=region, tenant_id=tenant_id)
    try:
        response = ec2.describe_instances()
    except Exception as e:
        print(f"AWS describe_instances error for tenant {tenant_id} region {region}: {e}")
        return []

    instances = []

    for reservation in response.get("Reservations", []):
        for instance in reservation.get("Instances", []):
            state = instance["State"]["Name"]

            if state == "terminated":
                continue

            # Get EC2 Name tag
            instance_name = instance["InstanceId"]
            for tag in instance.get("Tags", []):
                if tag.get("Key") == "Name":
                    instance_name = tag.get("Value")
                    break

            instances.append({
                "instance_id": instance["InstanceId"],
                "instance_name": instance_name,
                "instance_type": instance["InstanceType"],
                "state": state,
                "region": ec2.meta.region_name
            })

    return instances


def get_ebs_volumes(region=None, tenant_id=None):
    ec2 = get_ec2_client(region=region, tenant_id=tenant_id)
    try:
        response = ec2.describe_volumes()
    except Exception as e:
        print(f"AWS describe_volumes error for tenant {tenant_id} region {region}: {e}")
        return []

    volumes = []
    for vol in response.get("Volumes", []):
        vol_id = vol["VolumeId"]
        state = vol.get("State", "in-use")
        size_gb = vol.get("Size", 0)
        vol_type = vol.get("VolumeType", "gp3")
        attachments = vol.get("Attachments", [])
        attached_instance = attachments[0]["InstanceId"] if attachments else None

        # Name tag if available
        vol_name = vol_id
        for tag in vol.get("Tags", []):
            if tag.get("Key") == "Name":
                vol_name = tag.get("Value")
                break

        volumes.append({
            "volume_id": vol_id,
            "volume_name": vol_name,
            "size_gb": size_gb,
            "volume_type": vol_type,
            "state": state,
            "attached_instance": attached_instance,
            "region": ec2.meta.region_name
        })

    return volumes
