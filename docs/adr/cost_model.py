"""Reproduce the phase 7 monthly cost scenarios in ADR 0014.

Prices are us-east-1 list prices in USD, read on 2026-12-01. Running this file
prints each scenario. It does not call AWS and it does not write a file.
"""

from __future__ import annotations

import json

PRICES: dict[str, float] = {
    "lam_arm": 0.0000133334,
    "lam_x86": 0.0000166667,
    "lam_req": 0.0000002,
    "apigw_http": 0.0000010,
    "xfer": 0.09 / 1,  # USD per GB, from the API Gateway pricing page examples
    "s3_gb": 0.023,
    "s3_put": 0.005 / 1000,
    "s3_get": 0.004 / 10000,
    "ddb_w": 0.625 / 1e6,
    "ddb_r": 0.125 / 1e6,
    "ddb_gb": 0.25,
    "cog_ess": 0.015,
    "cog_free": 10000,
    "sm_secret": 0.40,
    "sm_req": 0.05 / 10000,
    "kms_key": 1.0,
    "kms_req": 0.03 / 10000,
    "kms_free": 20000,
    "cw_ing": 0.50,
    "cw_store": 0.03,
    "cw_alarm": 0.10,
    "cw_free_gb": 5,
    "cw_free_alarms": 10,
    "ecr_gb": 0.10,
}


def scenario(
    name: str,
    users: int,
    runs_day: int,
    secs: float,
    mem_gb: float,
    arm: bool,
    reads_user_day: int,
    resp_mb: float,
    s3_gb: float,
    s3_put: int,
    s3_get: int,
    ddb_w: int,
    ddb_r: int,
    ddb_gb: float,
    secrets: int,
    sm_req: int,
    cmk_cost: float,
    kms_req: int,
    logs_gb: float,
    alarms: int,
    ecr_gb: float,
    free: bool,
    pwa: bool = False,
) -> tuple[str, dict[str, float]]:
    """Return one named monthly bill from the unit prices above.

    Args:
        name: Scenario label.
        users: Cognito users in the scenario.
        runs_day: Sync runs per user per day.
        secs: Seconds per sync run.
        mem_gb: Memory of the sync function, in GB.
        arm: True for arm64 Lambda rates, false for x86.
        reads_user_day: App API calls per user per day.
        resp_mb: Response size per call, in MB.
        s3_gb: User data stored, including versions.
        s3_put: User-data PUT, COPY, POST, and LIST calls per month.
        s3_get: User-data GET calls per month.
        ddb_w: DynamoDB writes per month.
        ddb_r: DynamoDB reads per month.
        ddb_gb: DynamoDB storage in GB, used only when free is false.
        secrets: App secret plus one secret per user.
        sm_req: Secrets Manager API calls per month.
        cmk_cost: Customer managed key charge for the month.
        kms_req: KMS requests per month.
        logs_gb: Logs ingested per month.
        alarms: CloudWatch alarms.
        ecr_gb: Container image storage in GB.
        free: Apply the permanent allowances used in columns A.
        pwa: Include the 10 MB asset bucket and 10,000 GETs.

    Returns:
        The scenario name and a map of line items to USD.
    """
    lines: dict[str, float] = {}
    rate = PRICES["lam_arm"] if arm else PRICES["lam_x86"]
    sync_runs = users * runs_day * 30
    gbs = sync_runs * secs * mem_gb + users * reads_user_day * 30 * 0.25 * 0.2
    reqs = sync_runs + users * reads_user_day * 30 + 200
    if free:
        gbs = max(0, gbs - 400000)
        reqs = max(0, reqs - 1_000_000)
    lines["Lambda (compute + requests)"] = gbs * rate + reqs * PRICES["lam_req"]
    calls = users * reads_user_day * 30 + 300
    # The 12 month HTTP API allowance is not assumed, even when free is true.
    lines["API Gateway HTTP API requests"] = calls * PRICES["apigw_http"]
    lines["API Gateway data transfer out"] = (
        users * reads_user_day * 30 * resp_mb / 1024 * PRICES["xfer"]
    )
    lines["S3 (storage + requests)"] = (
        s3_gb * PRICES["s3_gb"] + s3_put * PRICES["s3_put"] + s3_get * PRICES["s3_get"]
    )
    if pwa:
        lines["S3: PWA assets (10 MB, 10,000 GET)"] = (
            0.01 * PRICES["s3_gb"] + 10000 * PRICES["s3_get"]
        )
    else:
        lines["S3: PWA assets (10 MB, 10,000 GET)"] = 0.0
    if free:
        lines["DynamoDB (provisioned 5 RCU/5 WCU inside 25/25 free tier)"] = 0.0
    else:
        lines["DynamoDB (on-demand + storage)"] = (
            ddb_w * PRICES["ddb_w"] + ddb_r * PRICES["ddb_r"] + ddb_gb * PRICES["ddb_gb"]
        )
    lines["Cognito (Essentials, MAU)"] = 0.0 if free else users * PRICES["cog_ess"]
    lines["Secrets Manager (secrets + API calls)"] = (
        secrets * PRICES["sm_secret"] + sm_req * PRICES["sm_req"]
    )
    kreq = kms_req if not free else max(0, kms_req - PRICES["kms_free"])
    lines["KMS (1 customer managed key, requests)"] = cmk_cost + kreq * PRICES["kms_req"]
    ing = logs_gb if not free else max(0, logs_gb - PRICES["cw_free_gb"])
    alarm_count = alarms if not free else max(0, alarms - PRICES["cw_free_alarms"])
    store_factor = 0 if free and logs_gb <= PRICES["cw_free_gb"] else 1
    lines["CloudWatch (logs ingest + 14 day storage + alarms)"] = (
        ing * PRICES["cw_ing"]
        + logs_gb * PRICES["cw_store"] * (14 / 30) * store_factor
        + alarm_count * PRICES["cw_alarm"]
    )
    lines["ECR (container image storage)"] = ecr_gb * PRICES["ecr_gb"]
    lines["CloudFront (Free flat-rate plan)"] = 0.0
    lines["AWS Budgets (monitoring)"] = 0.0
    return name, lines


def scenarios() -> list[tuple[str, dict[str, float]]]:
    """Return the five scenarios in ADR 0014, in table order.

    Returns:
        Named line-item maps for P1-A, P1-B, P2-A, P2-B, and C.
    """
    return [
        scenario(
            "P1-A. Android only, 1 user, permanent free tiers applied",
            1,
            2,
            90,
            2,
            True,
            60,
            0.1,
            0.5,
            1000,
            10000,
            5000,
            15000,
            0.005,
            2,
            1000,
            0.0,
            0,
            0.025,
            3,
            1,
            True,
        ),
        scenario(
            "P1-B. Android only, 1 user, no free tier at all",
            1,
            2,
            90,
            2,
            True,
            60,
            0.1,
            0.5,
            1000,
            10000,
            5000,
            15000,
            0.005,
            2,
            1000,
            0.0,
            0,
            0.025,
            3,
            1,
            False,
        ),
        scenario(
            "P2-A. Android + PWA, 2 users, permanent free tiers applied",
            2,
            2,
            90,
            2,
            True,
            60,
            0.1,
            1,
            2000,
            20000,
            10000,
            30000,
            0.01,
            3,
            2000,
            1.0,
            20000,
            0.05,
            3,
            1,
            True,
            True,
        ),
        scenario(
            "P2-B. Android + PWA, 2 users, no free tier at all",
            2,
            2,
            90,
            2,
            True,
            60,
            0.1,
            1,
            2000,
            20000,
            10000,
            30000,
            0.01,
            3,
            2000,
            1.0,
            20000,
            0.05,
            3,
            1,
            False,
            True,
        ),
        scenario(
            "C. Worst realistic, 10 users, PWA included, no free tier",
            10,
            6,
            300,
            4,
            False,
            200,
            0.3,
            10,
            20000,
            500000,
            200000,
            600000,
            0.1,
            11,
            100000,
            3.0,
            500000,
            5,
            10,
            3,
            False,
            True,
        ),
    ]


def rounded_bills() -> dict[str, dict[str, float]]:
    """Round line items to 4 decimals and each total to 2, as the draft script did.

    Returns:
        Scenario name to rounded line items, including TOTAL.
    """
    bills: dict[str, dict[str, float]] = {}
    for name, lines in scenarios():
        rounded = {key: round(value, 4) for key, value in lines.items()}
        rounded["TOTAL"] = round(sum(lines.values()), 2)
        bills[name] = rounded
    return bills


def main() -> None:
    """Print the scenarios, the runaway ceiling, and the two comparison figures."""
    bills = rounded_bills()
    print(json.dumps(bills, indent=1))
    for name, lines in bills.items():
        print(name)
        for key, value in lines.items():
            print("  ", key, value)
    p1a = "P1-A. Android only, 1 user, permanent free tiers applied"
    p1b = "P1-B. Android only, 1 user, no free tier at all"
    p2a = "P2-A. Android + PWA, 2 users, permanent free tiers applied"
    p2b = "P2-B. Android + PWA, 2 users, no free tier at all"
    pwa_key = "S3: PWA assets (10 MB, 10,000 GET)"
    print("phase 1 A", bills[p1a]["TOTAL"])
    print("phase 1 B", bills[p1b]["TOTAL"])
    print("pwa line A", bills[p2a][pwa_key])
    print("pwa line B", bills[p2b][pwa_key])
    print(
        "increment 2 A",
        round(bills[p2a]["TOTAL"] - bills[p1a]["TOTAL"] - bills[p2a][pwa_key], 4),
    )
    print(
        "increment 2 B",
        round(bills[p2b]["TOTAL"] - bills[p1b]["TOTAL"] - bills[p2b][pwa_key], 4),
    )
    print("end state A", bills[p2a]["TOTAL"])
    print("end state B", bills[p2b]["TOTAL"])
    seconds = 30 * 24 * 3600
    print(
        "runaway ceiling arm 2GB",
        seconds * 2 * PRICES["lam_arm"],
        " x86 10GB",
        seconds * 10 * PRICES["lam_x86"],
    )
    print("fargate 120x5min 1vcpu2gb", 120 * (5 / 60) * (0.04048 + 2 * 0.004445))
    for users in (2, 10):
        print("secrets", users, (users + 1) * 0.4)


if __name__ == "__main__":
    main()
