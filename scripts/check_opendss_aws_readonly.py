"""Read-only existing AWS stack identity: no deploy, mutation or credential logging."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import httpx


def inspect(profile, region, stack):
    exe = shutil.which("aws") or str(
        Path(os.environ["LOCALAPPDATA"]) / "Programs/Amazon/AWSCLIV2/aws.exe"
    )

    def aws(*args):
        p = subprocess.run(
            [
                exe,
                "--profile",
                profile,
                "--region",
                region,
                "--no-cli-pager",
                *args,
                "--output",
                "json",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=60,
        )
        if p.returncode:
            raise RuntimeError(
                "AWS_READ_FAILED: "
                + args[0]
                + "/"
                + args[1]
                + "; inspect local AWS login/permissions, no secrets logged"
            )
        return json.loads(p.stdout)

    aws("sts", "get-caller-identity")
    state = aws("cloudformation", "describe-stacks", "--stack-name", stack)["Stacks"][0]
    outputs = {o["OutputKey"]: o["OutputValue"] for o in state.get("Outputs", [])}
    origin = "https://" + outputs["CloudFrontDomainName"]
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "mode": "AWS_READ_ONLY",
        "identity": "PASS; account/ARN omitted",
        "stack": stack,
        "stack_status": state["StackStatus"],
        "public_origin": origin,
        "region": region,
        "services": [],
    }
    cluster = outputs["EcsClusterName"]
    for key in ["ApiServiceName", "WorkerServiceName"]:
        name = outputs[key]
        service = aws(
            "ecs", "describe-services", "--cluster", cluster, "--services", name
        )["services"][0]
        taskdef = aws(
            "ecs",
            "describe-task-definition",
            "--task-definition",
            service["taskDefinition"],
        )["taskDefinition"]
        ids = aws("ecs", "list-tasks", "--cluster", cluster, "--service-name", name)[
            "taskArns"
        ]
        tasks = (
            aws("ecs", "describe-tasks", "--cluster", cluster, "--tasks", *ids)["tasks"]
            if ids
            else []
        )
        images = []
        for container in taskdef["containerDefinitions"]:
            image = container["image"]
            repo_tag = image.split("/", 1)[1]
            repo, tag = repo_tag.rsplit(":", 1)
            detail = aws(
                "ecr",
                "describe-images",
                "--repository-name",
                repo,
                "--image-ids",
                "imageTag=" + tag,
            )["imageDetails"][0]
            actual = [
                c.get("imageDigest")
                for t in tasks
                for c in t["containers"]
                if c["name"] == container["name"]
            ]
            images.append(
                {
                    "container": container["name"],
                    "repository_tag": repo_tag,
                    "git_tag_reference": tag,
                    "ecr_digest": detail["imageDigest"],
                    "running_digests": actual,
                    "digest_matches": bool(actual)
                    and all(x == detail["imageDigest"] for x in actual),
                }
            )
        result["services"].append(
            {
                "name": name,
                "desired": service["desiredCount"],
                "running": service["runningCount"],
                "pending": service["pendingCount"],
                "task_definition": taskdef["family"] + ":" + str(taskdef["revision"]),
                "stable": service["runningCount"] == service["desiredCount"]
                and service["pendingCount"] == 0
                and len(service["deployments"]) == 1
                and all(
                    d.get("rolloutState", "COMPLETED") == "COMPLETED"
                    for d in service["deployments"]
                ),
                "images": images,
            }
        )
    with httpx.Client(timeout=20, follow_redirects=False) as client:
        health = client.get(origin + "/health")
        result["health"] = {
            "http": health.status_code,
            "body": health.json() if health.status_code == 200 else None,
        }
        schema = client.get(origin + "/openapi.json")
        result["openapi_http"] = schema.status_code
        required = [
            "capabilities",
            "model/preflight",
            "storage/state",
            "reliability/scenarios",
            "scenario-status/{job_id}",
            "asset-series/{job_id}",
        ]
        paths = schema.json().get("paths", {}) if schema.status_code == 200 else {}
        result["research_routes"] = {
            tail: any(p.endswith("/research/v1/" + tail) for p in paths)
            for tail in required
        }
    manifests = sorted(Path("docs/evidence/deployments").glob("*/deploy_manifest.json"))
    if manifests:
        p = manifests[-1]
        d = json.loads(p.read_text(encoding="utf-8-sig"))
        result["local_deploy_manifest"] = {
            "path": str(p),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "git_sha_reference": d.get("git_sha"),
            "origin_matches": d.get("base_url") == origin,
            "not_sufficient_alone": True,
        }
    result["sha_scope"] = (
        "ECS active task definition + actual running image digests compared with ECR tag; Git tag is deployment reference, not source attestation"
    )
    result["status"] = (
        "PASS"
        if state["StackStatus"] in {"CREATE_COMPLETE", "UPDATE_COMPLETE"}
        and all(
            s["stable"] and all(i["digest_matches"] for i in s["images"])
            for s in result["services"]
        )
        and health.status_code == 200
        and all(result["research_routes"].values())
        else "BLOCKED"
    )
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile", default="opendss-deployer")
    p.add_argument("--region", default="us-east-2")
    p.add_argument("--stack", default="opendss-thesis-main")
    p.add_argument(
        "--output",
        type=Path,
        default=Path("data/runtime/cloud_validation/aws_readonly.json"),
    )
    args = p.parse_args()
    try:
        result = inspect(args.profile, args.region, args.stack)
    except (
        RuntimeError,
        ValueError,
        KeyError,
        OSError,
        subprocess.TimeoutExpired,
        httpx.HTTPError,
    ) as exc:
        result = {
            "status": "BLOCKED",
            "mode": "AWS_READ_ONLY",
            "error": type(exc).__name__,
            "reason": str(exc)
            if isinstance(exc, RuntimeError)
            else "Read failed; no raw AWS/credential error retained",
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(result, indent=2))
    if result["status"] != "PASS":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
