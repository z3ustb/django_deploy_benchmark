#!/usr/bin/env python3
"""
Simple benchmark script using httpx for quick performance testing.
Does not require Locust installation.

Usage:
    python benchmark/simple_benchmark.py --host http://localhost:8001 --endpoint no_db
    python benchmark/simple_benchmark.py --compare --daphne-port 8001 --gunicorn-port 8002
"""

import argparse
import asyncio
import json
import statistics
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    import httpx
except ImportError:
    print("Please install httpx: pip install httpx")
    exit(1)


@dataclass
class EndpointConfig:
    """Configuration for an endpoint to test."""
    name: str
    path: str
    method: str = "GET"
    body: Optional[dict] = None


# Available endpoints for testing
ENDPOINTS = {
    "no_db": EndpointConfig(
        name="No DB (GET)",
        path="/api/no-db/",
        method="GET",
    ),
    "no_db_post": EndpointConfig(
        name="No DB (POST)",
        path="/api/no-db/",
        method="POST",
        body={"data": "benchmark", "iterations": 50},
    ),
    "mysql_read": EndpointConfig(
        name="MySQL Read",
        path="/api/mysql/read/?limit=10",
        method="GET",
    ),
    "mysql_write": EndpointConfig(
        name="MySQL Write",
        path="/api/mysql/write/",
        method="POST",
        body={"name": "benchmark_record", "value": 100},
    ),
    "mysql_complex": EndpointConfig(
        name="MySQL Complex",
        path="/api/mysql/complex/",
        method="POST",
        body={},
    ),
    "raw_sql": EndpointConfig(
        name="Raw SQL",
        path="/api/mysql/raw/?limit=10",
        method="GET",
    ),
    "large_payload": EndpointConfig(
        name="Large Payload (100KB)",
        path="/api/large-payload/",
        method="POST",
        body={"data": "x" * (100 * 1024)},  # 100KB payload
    ),
}


async def make_request(
    client: httpx.AsyncClient,
    host: str,
    endpoint: EndpointConfig,
) -> tuple[bool, float]:
    """Make a single request and return (success, response_time_ms)."""
    start = time.perf_counter()
    try:
        url = f"{host}{endpoint.path}"
        if endpoint.method == "GET":
            response = await client.get(url)
        else:
            response = await client.post(url, json=endpoint.body)

        elapsed = (time.perf_counter() - start) * 1000
        return response.status_code < 400, elapsed
    except Exception:
        elapsed = (time.perf_counter() - start) * 1000
        return False, elapsed


async def run_benchmark(
    hosts: list[str],
    endpoint: EndpointConfig,
    concurrency: int,
    total_requests: int,
) -> dict:
    """Run benchmark for a single endpoint."""
    host_display = hosts[0] if len(hosts) == 1 else f"{len(hosts)} hosts"
    print(f"\nBenchmarking: {endpoint.name}")
    print(f"  URL: {host_display}{endpoint.path}")
    print(f"  Concurrency: {concurrency}, Total Requests: {total_requests}")

    response_times = []
    success_count = 0
    fail_count = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Warm-up
        print("  Warming up...")
        for i in range(min(10, total_requests // 10)):
            host = hosts[i % len(hosts)]
            await make_request(client, host, endpoint)

        # Benchmark
        print("  Running benchmark...")
        start_time = time.perf_counter()

        semaphore = asyncio.Semaphore(concurrency)

        async def bounded_request(req_id):
            async with semaphore:
                host = hosts[req_id % len(hosts)]
                return await make_request(client, host, endpoint)

        tasks = [bounded_request(i) for i in range(total_requests)]
        results = await asyncio.gather(*tasks)

        end_time = time.perf_counter()
        total_time = end_time - start_time

        for success, response_time in results:
            if success:
                success_count += 1
                response_times.append(response_time)
            else:
                fail_count += 1

    if response_times:
        response_times.sort()
        return {
            "endpoint": endpoint.name,
            "total_requests": total_requests,
            "success_count": success_count,
            "fail_count": fail_count,
            "total_time_seconds": total_time,
            "requests_per_second": success_count / total_time,
            "avg_response_time_ms": statistics.mean(response_times),
            "median_response_time_ms": statistics.median(response_times),
            "min_response_time_ms": min(response_times),
            "max_response_time_ms": max(response_times),
            "p95_response_time_ms": response_times[int(len(response_times) * 0.95)],
            "p99_response_time_ms": response_times[int(len(response_times) * 0.99)],
            "std_dev_ms": statistics.stdev(response_times) if len(response_times) > 1 else 0,
        }
    return {
        "endpoint": endpoint.name,
        "error": "All requests failed",
        "fail_count": fail_count,
    }


def print_results(results: dict, config_name: str = ""):
    """Print benchmark results in a formatted table."""
    if "error" in results:
        print(f"  ERROR: {results['error']}")
        return

    print(f"\n  Results for {config_name} - {results['endpoint']}:")
    print(f"  {'='*50}")
    print(f"  Total Requests:    {results['total_requests']}")
    print(f"  Successful:        {results['success_count']}")
    print(f"  Failed:            {results['fail_count']}")
    print(f"  Total Time:        {results['total_time_seconds']:.2f}s")
    print(f"  {'='*50}")
    print(f"  Requests/Second:   {results['requests_per_second']:.2f}")
    print(f"  Avg Response:      {results['avg_response_time_ms']:.2f}ms")
    print(f"  Median Response:   {results['median_response_time_ms']:.2f}ms")
    print(f"  Min Response:      {results['min_response_time_ms']:.2f}ms")
    print(f"  Max Response:      {results['max_response_time_ms']:.2f}ms")
    print(f"  P95 Response:      {results['p95_response_time_ms']:.2f}ms")
    print(f"  P99 Response:      {results['p99_response_time_ms']:.2f}ms")
    print(f"  Std Dev:           {results['std_dev_ms']:.2f}ms")


def print_comparison(all_results: dict):
    """Print comparison table."""
    print("\n" + "=" * 80)
    print("COMPARISON SUMMARY")
    print("=" * 80)

    # Group by endpoint
    endpoints = set()
    for config_results in all_results.values():
        for result in config_results:
            if "endpoint" in result:
                endpoints.add(result["endpoint"])

    for endpoint_name in sorted(endpoints):
        print(f"\n{endpoint_name}:")
        print("-" * 70)
        print(f"{'Config':<25} {'RPS':>10} {'Avg(ms)':>10} {'P95(ms)':>10} {'P99(ms)':>10}")
        print("-" * 70)

        for config_name, results in all_results.items():
            for result in results:
                if result.get("endpoint") == endpoint_name and "error" not in result:
                    print(
                        f"{config_name:<25} "
                        f"{result['requests_per_second']:>10.2f} "
                        f"{result['avg_response_time_ms']:>10.2f} "
                        f"{result['p95_response_time_ms']:>10.2f} "
                        f"{result['p99_response_time_ms']:>10.2f}"
                    )


async def main():
    parser = argparse.ArgumentParser(description="Simple HTTP benchmark tool")
    parser.add_argument("--host", help="Host URL (e.g., http://localhost:8001)")
    parser.add_argument("--endpoint", choices=list(ENDPOINTS.keys()), help="Endpoint to test")
    parser.add_argument("--all-endpoints", action="store_true", help="Test all endpoints")
    parser.add_argument("--concurrency", type=int, default=50, help="Number of concurrent requests")
    parser.add_argument("--requests", type=int, default=1000, help="Total number of requests")
    parser.add_argument("--compare", action="store_true", help="Compare Daphne vs Gunicorn")
    parser.add_argument("--daphne-port", type=int, default=8001, help="Daphne port")
    parser.add_argument("--daphne-instances", type=int, default=4, help="Number of Daphne instances")
    parser.add_argument("--gunicorn-port", type=int, default=8002, help="Gunicorn port")
    parser.add_argument("--output", help="Output JSON file for results")

    args = parser.parse_args()

    all_results = {}

    if args.compare:
        # Compare mode
        configs = [
            ("Daphne", [f"http://localhost:{args.daphne_port + i}" for i in range(args.daphne_instances)]),
            ("Gunicorn+Uvicorn", [f"http://localhost:{args.gunicorn_port}"]),
        ]

        endpoints_to_test = list(ENDPOINTS.values())

        for config_name, hosts in configs:
            print(f"\n{'#'*60}")
            print(f"# Testing: {config_name} ({len(hosts)} instance{'s' if len(hosts) > 1 else ''})")
            print(f"{'#'*60}")

            config_results = []
            for endpoint in endpoints_to_test:
                try:
                    result = await run_benchmark(
                        hosts, endpoint, args.concurrency, args.requests
                    )
                    print_results(result, config_name)
                    config_results.append(result)
                except Exception as e:
                    print(f"  Error testing {endpoint.name}: {e}")
                    config_results.append({"endpoint": endpoint.name, "error": str(e)})

            all_results[config_name] = config_results

        print_comparison(all_results)

    else:
        # Single host mode
        if not args.host:
            parser.error("--host is required when not using --compare")

        if args.all_endpoints:
            endpoints_to_test = list(ENDPOINTS.values())
        elif args.endpoint:
            endpoints_to_test = [ENDPOINTS[args.endpoint]]
        else:
            parser.error("--endpoint or --all-endpoints is required")

        results = []
        for endpoint in endpoints_to_test:
            try:
                result = await run_benchmark(
                    [args.host], endpoint, args.concurrency, args.requests
                )
                print_results(result)
                results.append(result)
            except Exception as e:
                print(f"Error testing {endpoint.name}: {e}")

        all_results["single"] = results

    # Save results if output specified
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "results": all_results,
            }, f, indent=2)
        print(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
