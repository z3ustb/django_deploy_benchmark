#!/usr/bin/env python3
"""
Benchmark runner script for comparing Django deployment configurations.

This script automates the process of running load tests against different
deployment configurations and generates comparison reports.

Usage:
    python benchmark/run_benchmark.py --config benchmark/config.yaml
    python benchmark/run_benchmark.py --daphne-port 8001 --gunicorn-port 8002
"""

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class BenchmarkConfig:
    """Configuration for a benchmark run."""
    name: str
    host: str
    port: int
    users: int = 100
    spawn_rate: int = 10
    duration: str = "60s"
    endpoint_types: list[str] = field(default_factory=lambda: ["no_db", "mysql_read", "mysql_write"])


@dataclass
class BenchmarkResult:
    """Results from a benchmark run."""
    config_name: str
    endpoint_type: str
    total_requests: int
    failed_requests: int
    avg_response_time: float
    median_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    timestamp: str


def run_locust_benchmark(config: BenchmarkConfig, output_dir: Path) -> dict:
    """
    Run a Locust benchmark and return results.
    """
    output_file = output_dir / f"{config.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    cmd = [
        sys.executable, "-m", "locust",
        "-f", "benchmark/locustfile.py",
        f"--host=http://{config.host}:{config.port}",
        "--headless",
        f"-u", str(config.users),
        f"-r", str(config.spawn_rate),
        f"-t", config.duration,
        f"--csv={output_file}",
        "--csv-full-history",
    ]

    env = os.environ.copy()
    env["ENDPOINT_TYPES"] = ",".join(config.endpoint_types)

    print(f"\n{'='*60}")
    print(f"Running benchmark: {config.name}")
    print(f"Host: http://{config.host}:{config.port}")
    print(f"Users: {config.users}, Spawn Rate: {config.spawn_rate}/s")
    print(f"Duration: {config.duration}")
    print(f"Endpoint Types: {config.endpoint_types}")
    print(f"{'='*60}\n")

    try:
        result = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent,
        )
        print(result.stdout)
        if result.stderr:
            print(f"Stderr: {result.stderr}")
    except Exception as e:
        print(f"Error running benchmark: {e}")
        return {}

    # Parse results from CSV
    stats_file = Path(f"{output_file}_stats.csv")
    if stats_file.exists():
        return parse_locust_stats(stats_file)
    return {}


def parse_locust_stats(stats_file: Path) -> dict:
    """Parse Locust stats CSV file."""
    import csv

    results = {}
    with open(stats_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get('Name', '')
            if name and name != 'Aggregated':
                results[name] = {
                    'total_requests': int(row.get('Request Count', 0)),
                    'failed_requests': int(row.get('Failure Count', 0)),
                    'avg_response_time': float(row.get('Average Response Time', 0)),
                    'median_response_time': float(row.get('Median Response Time', 0)),
                    'p95_response_time': float(row.get('95%', 0) or 0),
                    'p99_response_time': float(row.get('99%', 0) or 0),
                    'requests_per_second': float(row.get('Requests/s', 0)),
                }
            elif name == 'Aggregated':
                results['_aggregated'] = {
                    'total_requests': int(row.get('Request Count', 0)),
                    'failed_requests': int(row.get('Failure Count', 0)),
                    'avg_response_time': float(row.get('Average Response Time', 0)),
                    'median_response_time': float(row.get('Median Response Time', 0)),
                    'p95_response_time': float(row.get('95%', 0) or 0),
                    'p99_response_time': float(row.get('99%', 0) or 0),
                    'requests_per_second': float(row.get('Requests/s', 0)),
                }
    return results


def generate_comparison_report(results: dict, output_file: Path):
    """Generate a comparison report from benchmark results."""
    report = []
    report.append("=" * 80)
    report.append("DJANGO DEPLOYMENT BENCHMARK COMPARISON REPORT")
    report.append(f"Generated: {datetime.now().isoformat()}")
    report.append("=" * 80)
    report.append("")

    # Summary table
    report.append("SUMMARY (Aggregated Results)")
    report.append("-" * 80)
    report.append(f"{'Config':<25} {'RPS':>10} {'Avg(ms)':>10} {'P95(ms)':>10} {'P99(ms)':>10} {'Fail%':>8}")
    report.append("-" * 80)

    for config_name, config_results in results.items():
        if '_aggregated' in config_results:
            agg = config_results['_aggregated']
            fail_rate = (agg['failed_requests'] / max(agg['total_requests'], 1)) * 100
            report.append(
                f"{config_name:<25} "
                f"{agg['requests_per_second']:>10.2f} "
                f"{agg['avg_response_time']:>10.2f} "
                f"{agg['p95_response_time']:>10.2f} "
                f"{agg['p99_response_time']:>10.2f} "
                f"{fail_rate:>7.2f}%"
            )

    report.append("")
    report.append("=" * 80)
    report.append("DETAILED RESULTS BY ENDPOINT")
    report.append("=" * 80)

    # Endpoint comparison
    all_endpoints = set()
    for config_results in results.values():
        all_endpoints.update(k for k in config_results.keys() if not k.startswith('_'))

    for endpoint in sorted(all_endpoints):
        report.append("")
        report.append(f"Endpoint: {endpoint}")
        report.append("-" * 60)
        report.append(f"{'Config':<25} {'RPS':>10} {'Avg(ms)':>10} {'P95(ms)':>10}")
        report.append("-" * 60)

        for config_name, config_results in results.items():
            if endpoint in config_results:
                ep_data = config_results[endpoint]
                report.append(
                    f"{config_name:<25} "
                    f"{ep_data['requests_per_second']:>10.2f} "
                    f"{ep_data['avg_response_time']:>10.2f} "
                    f"{ep_data['p95_response_time']:>10.2f}"
                )

    report.append("")
    report.append("=" * 80)
    report.append("END OF REPORT")
    report.append("=" * 80)

    report_text = "\n".join(report)
    print(report_text)

    with open(output_file, 'w') as f:
        f.write(report_text)

    # Also save JSON results
    json_file = output_file.with_suffix('.json')
    with open(json_file, 'w') as f:
        json.dump(results, f, indent=2)

    print(f"\nReport saved to: {output_file}")
    print(f"JSON data saved to: {json_file}")


def main():
    parser = argparse.ArgumentParser(description="Run Django deployment benchmarks")
    parser.add_argument("--daphne-host", default="localhost", help="Daphne host")
    parser.add_argument("--daphne-port", type=int, default=8001, help="Daphne port")
    parser.add_argument("--gunicorn-host", default="localhost", help="Gunicorn host")
    parser.add_argument("--gunicorn-port", type=int, default=8002, help="Gunicorn port")
    parser.add_argument("--users", type=int, default=100, help="Number of concurrent users")
    parser.add_argument("--spawn-rate", type=int, default=10, help="User spawn rate per second")
    parser.add_argument("--duration", default="60s", help="Test duration")
    parser.add_argument("--output-dir", default="benchmark/results", help="Output directory")
    parser.add_argument(
        "--endpoint-types",
        default="no_db,mysql_read,mysql_write",
        help="Comma-separated endpoint types to test"
    )
    parser.add_argument("--skip-daphne", action="store_true", help="Skip Daphne benchmark")
    parser.add_argument("--skip-gunicorn", action="store_true", help="Skip Gunicorn benchmark")

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    endpoint_types = args.endpoint_types.split(',')
    all_results = {}

    configs = []
    if not args.skip_daphne:
        configs.append(BenchmarkConfig(
            name="daphne",
            host=args.daphne_host,
            port=args.daphne_port,
            users=args.users,
            spawn_rate=args.spawn_rate,
            duration=args.duration,
            endpoint_types=endpoint_types,
        ))

    if not args.skip_gunicorn:
        configs.append(BenchmarkConfig(
            name="gunicorn_uvicorn",
            host=args.gunicorn_host,
            port=args.gunicorn_port,
            users=args.users,
            spawn_rate=args.spawn_rate,
            duration=args.duration,
            endpoint_types=endpoint_types,
        ))

    for config in configs:
        results = run_locust_benchmark(config, output_dir)
        if results:
            all_results[config.name] = results
        # Wait between tests
        if config != configs[-1]:
            print("\nWaiting 10 seconds before next test...")
            time.sleep(10)

    if all_results:
        report_file = output_dir / f"comparison_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        generate_comparison_report(all_results, report_file)


if __name__ == "__main__":
    main()
