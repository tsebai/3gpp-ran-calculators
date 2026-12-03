# 3GPP RAN & RF Calculators (`ran-3gpp-calc`)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24796699.svg)](https://doi.org/10.5281/zenodo.24796699)


Zero-dependency, strictly typed (`PEP 561`) Python library and CLI implementing deterministic 3GPP radio engineering calculations used in live 4G LTE and 5G NR optimization reviews:

1. **LTE Downlink Power Split (`3GPP TS 36.213` Section 5.2)**: Exact `rho_B / rho_A` ratio across 1, 2, and 4 CRS antenna ports, CRS EPRE (`dBm`), Type-A / Type-B PDSCH EPRE, and cell-edge footprint delta before changing `PA` / `PB`.
2. **LTE & 5G NR PCI Modulo Auditor (`TS 36.211` / `TS 38.211`)**: Simultaneous detection of exact PCI collision, two-hop neighbor PCI confusion, LTE CRS `Mod 3`, 5G NR SSB PBCH DMRS `Mod 4`, and Uplink DMRS `Mod 30` sequence-group overlaps.
3. **5G NSA (EN-DC) End-to-End Latency Budget (`TR 38.913` / `TS 38.211` / `TS 37.340`)**: Separates one-way radio SDU transit from TDD UL frame alignment, HARQ BLER retransmission tail, `X2-U` split-bearer delay, and EPC `P-GW` routing RTT.
4. **3GPP RRC & NAS Timers Reference (`TS 38.331` / `TS 36.331` / `TS 24.501`)**: Instant lookup for `T300`, `T301`, `T304`, `T310`, `T311`, `T312`, `T313`, `T319`, `T3510`, and `T3517`.

## Interactive Web Calculators (Zero Upload, EN / FR / ES / AR)

All 8 full interactive browser calculators with shareable scenario links (`#s=...`) are freely available online:

- **8 Free 3GPP Calculators Hub**: https://takwasebai.com/en/calculators/
- **LTE PRB Congestion & PA/PB Simulator**: https://takwasebai.com/en/calculators/lte-prb-congestion-pa-pb-simulator/
- **5G NSA End-to-End Latency Budget Simulator**: https://takwasebai.com/en/calculators/5g-nsa-end-to-end-latency-budget/
- **LTE & 5G NR PCI Mod 3 / Mod 4 / Mod 30 Auditor**: https://takwasebai.com/en/calculators/lte-5g-pci-mod3-mod4-mod30-auditor/
- **5G NR & 4G LTE RRC/NAS Timers Lookup**: https://takwasebai.com/en/calculators/5g-lte-rrc-timers-lookup/

## Installation & Quick Start

```bash
pip install -e .
```

### CLI Usage

```bash
# Compare TS 36.213 CRS EPRE shift when moving from (PA=-3 dB, PB=1) to (PA=0 dB, PB=0)
ran-3gpp-calc pa-pb --power-dbm 46 --prb 100 --ports 2 --pa 0 --pb 0

# Audit serving PCI 27 against candidate neighbors across LTE Mod 3, NR Mod 4, and UL Mod 30
ran-3gpp-calc pci --serving 27 --neighbors 147 31 57 --rat BOTH

# Decompose a 26 ms commercial 5G NSA ping RTT across radio, X2-U, and EPC
ran-3gpp-calc nsa-latency --scs-khz 30 --tdd-wait-ms 1.8 --bler-pct 6 --x2u-ms 2.5 --epc-rtt-ms 14
```

### Python API

```python
from ran_3gpp_calc import compute_pa_pb_power_split, audit_pci_neighbors, compute_nsa_latency_budget

papb = compute_pa_pb_power_split(total_power_dbm=46.0, n_prb=100, crs_ports=2, pa_db=0.0, pb=0)
print(papb.crs_epre_dbm, papb.crs_delta_vs_baseline_db, papb.cell_edge_risk)

pci = audit_pci_neighbors(serving_pci=27, neighbor_pcis=[147, 31, 57], rat="BOTH")
for issue in pci.issues:
    print(issue.neighbor_pci, issue.rule, issue.severity)
```

## Field Workbooks & Printable Desk Packs

For engineering teams needing printable A4 protocol cheat-sheets, worked field root-cause cases, and Excel rollback registers:

- **5G NR & 4G LTE Protocol Cheat-Sheets Pack (12 A4 Field Sheets)**: https://takwasebai.com/en/5g-4g-protocol-cheat-sheets-pack/
- **LTE PRB Congestion & PA/PB Decision Workbook (PDF + Excel Rollback Audit)**: https://takwasebai.com/en/lte-prb-congestion-decision-workbook/
- **LTE & 5G NR PCI Planning & Audit Workbook (8 Worked Cases + Excel Auditor)**: https://takwasebai.com/en/lte-5g-pci-planning-audit-workbook/

## License

MIT License. Authored by **Takwa Sebai** (https://takwasebai.com/en/).
