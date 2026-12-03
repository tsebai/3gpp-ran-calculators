"""Command-line interface for deterministic 3GPP RAN engineering checks."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from typing import Sequence

from .calculators import (
    audit_pci_neighbors,
    compute_nsa_latency_budget,
    compute_pa_pb_power_split,
    lookup_3gpp_timers,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ran-3gpp-calc",
        description="Deterministic 3GPP 4G/5G RAN calculators (companion to https://takwasebai.com/en/calculators/).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_papb = sub.add_parser("pa-pb", help="Compute LTE TS 36.213 CRS & PDSCH EPRE power split")
    p_papb.add_argument("--power-dbm", type=float, default=46.0)
    p_papb.add_argument("--prb", type=int, default=100)
    p_papb.add_argument("--ports", type=int, default=2, choices=[1, 2, 4])
    p_papb.add_argument("--pa", type=float, default=-3.0)
    p_papb.add_argument("--pb", type=int, default=1, choices=[0, 1, 2, 3])

    p_pci = sub.add_parser("pci", help="Audit serving PCI vs neighbor PCIs (Mod 3 / Mod 4 / Mod 30)")
    p_pci.add_argument("--serving", type=int, required=True)
    p_pci.add_argument("--neighbors", type=int, nargs="+", required=True)
    p_pci.add_argument("--rat", choices=["LTE", "NR", "BOTH"], default="BOTH")

    p_lat = sub.add_parser("nsa-latency", help="Decompose 5G NSA EN-DC end-to-end RTT")
    p_lat.add_argument("--scs-khz", type=int, default=30, choices=[15, 30, 60, 120])
    p_lat.add_argument("--tdd-wait-ms", type=float, default=1.8)
    p_lat.add_argument("--bler-pct", type=float, default=5.0)
    p_lat.add_argument("--x2u-ms", type=float, default=0.6)
    p_lat.add_argument("--epc-rtt-ms", type=float, default=8.0)
    p_lat.add_argument("--server-rtt-ms", type=float, default=2.0)

    p_tmr = sub.add_parser("timers", help="Search 3GPP RRC / NAS timers")
    p_tmr.add_argument("query", nargs="?", default="")

    args = parser.parse_args(argv)
    if args.cmd == "pa-pb":
        res = asdict(compute_pa_pb_power_split(args.power_dbm, args.prb, args.ports, args.pa, args.pb))
    elif args.cmd == "pci":
        res = asdict(audit_pci_neighbors(args.serving, args.neighbors, args.rat))
    elif args.cmd == "nsa-latency":
        res = asdict(
            compute_nsa_latency_budget(
                args.scs_khz,
                args.tdd_wait_ms,
                args.bler_pct,
                args.x2u_ms,
                args.epc_rtt_ms,
                args.server_rtt_ms,
            )
        )
    else:
        res = {"timers": [asdict(t) for t in lookup_3gpp_timers(args.query)]}

    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
