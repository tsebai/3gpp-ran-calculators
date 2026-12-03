"""Unit tests for ran_3gpp_calc."""

from __future__ import annotations

import json
import io
import unittest
from contextlib import redirect_stdout

from ran_3gpp_calc import (
    audit_pci_neighbors,
    compute_nsa_latency_budget,
    compute_pa_pb_power_split,
    lookup_3gpp_timers,
)
from ran_3gpp_calc.cli import main


class TestRan3gppCalculators(unittest.TestCase):
    def test_ts36213_pa_pb_baseline_vs_uniform(self) -> None:
        base = compute_pa_pb_power_split(total_power_dbm=43.0, n_prb=100, crs_ports=2, pa_db=-3.0, pb=1)
        flat = compute_pa_pb_power_split(total_power_dbm=43.0, n_prb=100, crs_ports=2, pa_db=0.0, pb=0)
        self.assertAlmostEqual(base.crs_delta_vs_baseline_db, 0.0, places=2)
        self.assertAlmostEqual(flat.crs_delta_vs_baseline_db, -3.00, delta=0.02)
        self.assertIn("HIGH_FOOTPRINT_SHRINK", flat.cell_edge_risk)

    def test_pci_collision_confusion_and_modulos(self) -> None:
        # Serving 27: mod3=0, mod4=3, mod30=27
        res = audit_pci_neighbors(27, [27, 147, 31, 57, 147], rat="BOTH")
        rules = [i.rule for i in res.issues]
        self.assertIn("PCI_COLLISION", rules)
        self.assertIn("PCI_CONFUSION", rules)
        self.assertIn("LTE_CRS_MOD3", rules)
        self.assertIn("NR_PBCH_DMRS_MOD4", rules)
        self.assertIn("UL_DMRS_MOD30", rules)

    def test_nsa_latency_dominant_owner_switch(self) -> None:
        clean = compute_nsa_latency_budget(scs_khz=30, tdd_ul_wait_ms=1.8, initial_bler_pct=5.0, x2u_one_way_ms=0.5, backhaul_epc_rtt_ms=8.0, gi_server_rtt_ms=2.0)
        self.assertLess(clean.radio_uplane_rtt_ms, 6.0)
        self.assertEqual(clean.dominant_segment, "Backhaul, IPsec & EPC P-GW")

        x2_bad = compute_nsa_latency_budget(scs_khz=30, tdd_ul_wait_ms=1.5, initial_bler_pct=4.0, x2u_one_way_ms=8.0, backhaul_epc_rtt_ms=6.0, gi_server_rtt_ms=2.0)
        self.assertEqual(x2_bad.dominant_segment, "EN-DC X2-U Split Hop (TS 37.340)")

    def test_timers_lookup_and_cli_json(self) -> None:
        t310 = lookup_3gpp_timers("T310")
        self.assertGreaterEqual(len(t310), 1)
        self.assertEqual(t310[0].name, "T310")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["pci", "--serving", "12", "--neighbors", "15", "16"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["serving_pci"], 12)


if __name__ == "__main__":
    unittest.main()
