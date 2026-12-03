"""Core 3GPP formulas for LTE PA/PB power allocation, PCI Mod 3/4/30 auditing, 5G NSA latency, and RRC/NAS timers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

# 3GPP TS 36.213 Table 5.2-1: ratio rho_B / rho_A indexed by PB in {0, 1, 2, 3}
_TS36213_RHO_B_OVER_RHO_A_1PORT: dict[int, float] = {
    0: 5.0 / 4.0,
    1: 1.0,
    2: 3.0 / 4.0,
    3: 1.0 / 2.0,
}

_TS36213_RHO_B_OVER_RHO_A_MULTI: dict[int, float] = {
    0: 1.0,
    1: 4.0 / 5.0,
    2: 3.0 / 5.0,
    3: 2.0 / 5.0,
}

VALID_LTE_PRBS: frozenset[int] = frozenset({6, 15, 25, 50, 75, 100})


@dataclass(frozen=True)
class PaPbResult:
    """Result of 3GPP TS 36.213 Section 5.2 downlink CRS and PDSCH EPRE computation."""

    total_power_dbm: float
    n_prb: int
    crs_ports: int
    pa_db: float
    pb: int
    rho_a_linear: float
    rho_b_over_rho_a: float
    rho_b_linear: float
    crs_epre_dbm: float
    pdsch_epre_type_a_dbm: float
    pdsch_epre_type_b_dbm: float
    crs_delta_vs_baseline_db: float
    cell_edge_risk: str


def _max_crs_epre_mw(total_power_mw: float, n_prb: int, crs_ports: int, pa_db: float, pb: int) -> tuple[float, float, float, float]:
    rho_a = 10.0 ** (pa_db / 10.0)
    ratio = _TS36213_RHO_B_OVER_RHO_A_1PORT[pb] if crs_ports == 1 else _TS36213_RHO_B_OVER_RHO_A_MULTI[pb]
    rho_b = ratio * rho_a

    # Type-A OFDM symbol (no CRS): 12 PDSCH REs per PRB per port
    denom_type_a = 12.0 * n_prb * rho_a
    # Type-B OFDM symbol (with CRS, TS 36.211 6.10.1.2):
    # 1 port: 2 active CRS REs + 10 PDSCH REs; 2/4 ports: 2 active CRS REs + 2 muted DTX REs + 8 PDSCH REs per port
    if crs_ports == 1:
        denom_type_b = n_prb * (2.0 + 10.0 * rho_b)
    else:
        denom_type_b = n_prb * (2.0 + 8.0 * rho_b)

    crs_epre_mw = total_power_mw / max(denom_type_a, denom_type_b)
    return crs_epre_mw, rho_a, ratio, rho_b


def compute_pa_pb_power_split(
    total_power_dbm: float = 46.0,
    n_prb: int = 100,
    crs_ports: int = 2,
    pa_db: float = -3.0,
    pb: int = 1,
) -> PaPbResult:
    """Compute exact CRS EPRE and Type-A / Type-B PDSCH EPRE per 3GPP TS 36.213 Section 5.2."""
    if n_prb not in VALID_LTE_PRBS:
        raise ValueError(f"n_prb must be one of {sorted(VALID_LTE_PRBS)}, got {n_prb}")
    if crs_ports not in (1, 2, 4):
        raise ValueError(f"crs_ports must be 1, 2, or 4, got {crs_ports}")
    if pb not in (0, 1, 2, 3):
        raise ValueError(f"pb must be in 0..3, got {pb}")
    if not (-12.0 <= pa_db <= 6.0):
        raise ValueError(f"pa_db out of realistic TS 36.331 range [-12, +6] dB: {pa_db}")

    total_mw = 10.0 ** (total_power_dbm / 10.0)
    crs_mw, rho_a, ratio, rho_b = _max_crs_epre_mw(total_mw, n_prb, crs_ports, pa_db, pb)
    base_crs_mw, _, _, _ = _max_crs_epre_mw(total_mw, n_prb, crs_ports, -3.0, 1)

    crs_dbm = 10.0 * math.log10(crs_mw)
    pdsch_a_dbm = 10.0 * math.log10(crs_mw * rho_a)
    pdsch_b_dbm = 10.0 * math.log10(crs_mw * rho_b)
    delta_db = crs_dbm - 10.0 * math.log10(base_crs_mw)

    if delta_db <= -1.5:
        risk = "HIGH_FOOTPRINT_SHRINK: CRS EPRE drops >= 1.5 dB vs (-3 dB, PB=1); verify A2/B2 and VoLTE QCI=1 borders."
    elif pa_db <= -4.5:
        risk = "HIGH_PDSCH_STARVATION: Strong CRS RSRP boost but reduced PDSCH EPRE risks cell-edge throughput stall."
    else:
        risk = "BALANCED: Standard symbol power balance across Type-A and Type-B OFDM symbols."

    return PaPbResult(
        total_power_dbm=round(total_power_dbm, 2),
        n_prb=n_prb,
        crs_ports=crs_ports,
        pa_db=round(pa_db, 2),
        pb=pb,
        rho_a_linear=round(rho_a, 4),
        rho_b_over_rho_a=round(ratio, 4),
        rho_b_linear=round(rho_b, 4),
        crs_epre_dbm=round(crs_dbm, 2),
        pdsch_epre_type_a_dbm=round(pdsch_a_dbm, 2),
        pdsch_epre_type_b_dbm=round(pdsch_b_dbm, 2),
        crs_delta_vs_baseline_db=round(delta_db, 2),
        cell_edge_risk=risk,
    )


@dataclass(frozen=True)
class PciAuditIssue:
    """Single PCI conflict or modulo overlap between serving PCI and a neighbor PCI."""

    neighbor_pci: int
    rule: str
    severity: str
    explanation: str


@dataclass(frozen=True)
class PciAuditResult:
    """Summary of PCI collision, confusion, Mod 3, Mod 4, and Mod 30 checks."""

    serving_pci: int
    rat: str
    serving_mod3: int
    serving_mod4: int
    serving_mod30: int
    issues: tuple[PciAuditIssue, ...]


def audit_pci_neighbors(serving_pci: int, neighbor_pcis: Sequence[int], rat: str = "BOTH") -> PciAuditResult:
    """Audit serving PCI against neighbor PCIs for TS 36.211 / TS 38.211 collisions and modulo overlaps."""
    rat_norm = rat.upper()
    if rat_norm not in ("LTE", "NR", "BOTH"):
        raise ValueError("rat must be 'LTE', 'NR', or 'BOTH'")
    max_pci = 503 if rat_norm == "LTE" else 1007
    if not (0 <= serving_pci <= max_pci):
        raise ValueError(f"serving_pci must be in 0..{max_pci}, got {serving_pci}")

    issues: list[PciAuditIssue] = []
    seen: set[int] = set()
    for n_pci in neighbor_pcis:
        if not (0 <= n_pci <= max_pci):
            raise ValueError(f"neighbor_pci must be in 0..{max_pci}, got {n_pci}")
        if n_pci in seen:
            issues.append(
                PciAuditIssue(
                    neighbor_pci=n_pci,
                    rule="PCI_CONFUSION",
                    severity="CRITICAL",
                    explanation=f"Duplicate neighbor PCI {n_pci} in neighbor list causes two-hop handover confusion.",
                )
            )
        seen.add(n_pci)

        if n_pci == serving_pci:
            issues.append(
                PciAuditIssue(
                    neighbor_pci=n_pci,
                    rule="PCI_COLLISION",
                    severity="CRITICAL",
                    explanation="Exact co-channel PCI collision with serving cell.",
                )
            )
            continue

        if rat_norm in ("LTE", "BOTH") and (n_pci % 3 == serving_pci % 3):
            issues.append(
                PciAuditIssue(
                    neighbor_pci=n_pci,
                    rule="LTE_CRS_MOD3",
                    severity="HIGH",
                    explanation=f"Both PCIs have mod 3 == {serving_pci % 3} (TS 36.211 2/4-port CRS RE subcarrier overlap).",
                )
            )

        if rat_norm in ("NR", "BOTH") and (n_pci % 4 == serving_pci % 4):
            issues.append(
                PciAuditIssue(
                    neighbor_pci=n_pci,
                    rule="NR_PBCH_DMRS_MOD4",
                    severity="HIGH",
                    explanation=f"Both PCIs have mod 4 == {serving_pci % 4} (TS 38.211 SSB PBCH DMRS v-shift overlap).",
                )
            )

        if n_pci % 30 == serving_pci % 30:
            issues.append(
                PciAuditIssue(
                    neighbor_pci=n_pci,
                    rule="UL_DMRS_MOD30",
                    severity="MEDIUM",
                    explanation=f"Both PCIs have mod 30 == {serving_pci % 30} (shared PUSCH/PUCCH DMRS base sequence group).",
                )
            )

    return PciAuditResult(
        serving_pci=serving_pci,
        rat=rat_norm,
        serving_mod3=serving_pci % 3,
        serving_mod4=serving_pci % 4,
        serving_mod30=serving_pci % 30,
        issues=tuple(issues),
    )


@dataclass(frozen=True)
class LatencyBudgetResult:
    """7-segment 5G NSA (EN-DC) RTT decomposition vs 3GPP TR 38.913 target."""

    slot_duration_ms: float
    radio_uplane_rtt_ms: float
    x2u_rtt_ms: float
    backhaul_epc_rtt_ms: float
    gi_server_rtt_ms: float
    estimated_median_rtt_ms: float
    estimated_p95_rtt_ms: float
    dominant_segment: str


def compute_nsa_latency_budget(
    scs_khz: int = 30,
    tdd_ul_wait_ms: float = 1.8,
    initial_bler_pct: float = 5.0,
    x2u_one_way_ms: float = 0.6,
    backhaul_epc_rtt_ms: float = 8.0,
    gi_server_rtt_ms: float = 2.0,
) -> LatencyBudgetResult:
    """Decompose commercial 5G NSA EN-DC ping RTT across TS 38.211, TS 37.340, and core transport."""
    if scs_khz not in (15, 30, 60, 120):
        raise ValueError(f"scs_khz must be 15, 30, 60, or 120, got {scs_khz}")
    if not (0.0 <= initial_bler_pct <= 50.0):
        raise ValueError("initial_bler_pct must be between 0 and 50")
    if min(tdd_ul_wait_ms, x2u_one_way_ms, backhaul_epc_rtt_ms, gi_server_rtt_ms) < 0.0:
        raise ValueError("Delay inputs must be non-negative")

    slot_ms = 1.0 / (scs_khz / 15.0)
    harq_rtt_ms = 8.0 * slot_ms
    harq_adder_ms = 2.0 * (initial_bler_pct / 100.0) * harq_rtt_ms
    ul_radio_ms = 2.5 * slot_ms + tdd_ul_wait_ms + 0.5 * harq_adder_ms
    dl_radio_ms = 2.0 * slot_ms + 0.5 * harq_adder_ms
    radio_total_ms = ul_radio_ms + dl_radio_ms
    x2u_rtt_ms = 2.0 * x2u_one_way_ms

    median_rtt = radio_total_ms + x2u_rtt_ms + backhaul_epc_rtt_ms + gi_server_rtt_ms
    p95_rtt = median_rtt + harq_rtt_ms * (1.0 + initial_bler_pct / 15.0) + 0.8 * tdd_ul_wait_ms

    segments = {
        "NR Air Interface (TDD Wait + Slot + HARQ)": radio_total_ms,
        "EN-DC X2-U Split Hop (TS 37.340)": x2u_rtt_ms,
        "Backhaul, IPsec & EPC P-GW": backhaul_epc_rtt_ms,
        "Gi / Peering / Test Server": gi_server_rtt_ms,
    }
    dominant = max(segments.items(), key=lambda kv: kv[1])[0]

    return LatencyBudgetResult(
        slot_duration_ms=round(slot_ms, 3),
        radio_uplane_rtt_ms=round(radio_total_ms, 2),
        x2u_rtt_ms=round(x2u_rtt_ms, 2),
        backhaul_epc_rtt_ms=round(backhaul_epc_rtt_ms, 2),
        gi_server_rtt_ms=round(gi_server_rtt_ms, 2),
        estimated_median_rtt_ms=round(median_rtt, 2),
        estimated_p95_rtt_ms=round(p95_rtt, 2),
        dominant_segment=dominant,
    )


@dataclass(frozen=True)
class TimerSpec:
    """3GPP RRC / NAS timer specification entry."""

    name: str
    rat: str
    layer: str
    spec: str
    start_trigger: str
    expiry_action: str


_TIMERS: tuple[TimerSpec, ...] = (
    TimerSpec("T300", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "Transmission of RRCSetupRequest / RRCConnectionRequest", "Reset MAC and inform upper layers of RRC setup failure"),
    TimerSpec("T301", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "Transmission of RRCReestablishmentRequest", "Enter RRC_IDLE (session drop)"),
    TimerSpec("T304", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "Reception of reconfigurationWithSync (handover / PSCell addition)", "Trigger RRC re-establishment (MCG) or SCGFailureInformation (EN-DC)"),
    TimerSpec("T310", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "N310 consecutive out-of-sync indications from L1 on SpCell", "Declare Radio Link Failure (RLF) and initiate re-establishment"),
    TimerSpec("T311", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "Initiation of RRC connection re-establishment procedure", "Enter RRC_IDLE if no suitable cell is selected"),
    TimerSpec("T312", "5G NR / LTE", "RRC", "TS 38.331 / TS 36.331", "MeasurementReport triggered with useT312 while T310 is running", "Declare fast RLF without waiting for full T310 expiry"),
    TimerSpec("T313", "5G NR", "RRC", "TS 38.331", "N313 consecutive out-of-sync indications on PSCell", "Send SCGFailureInformation (t313-Expiry) over MCG"),
    TimerSpec("T319", "5G NR", "RRC", "TS 38.331", "Transmission of RRCResumeRequest from RRC_INACTIVE", "Enter RRC_IDLE and report resume failure"),
    TimerSpec("T3510", "5G NR", "NAS 5GMM", "TS 24.501", "Transmission of 5GS REGISTRATION REQUEST", "Abort registration attempt and start T3511 retry timer"),
    TimerSpec("T3517", "5G NR", "NAS 5GMM", "TS 24.501", "Transmission of 5GS SERVICE REQUEST", "Abort service request procedure"),
)


def lookup_3gpp_timers(query: str = "") -> tuple[TimerSpec, ...]:
    """Filter standard 3GPP RRC and NAS timers by ID, layer, or keyword."""
    q = query.strip().lower()
    if not q:
        return _TIMERS
    return tuple(
        t
        for t in _TIMERS
        if q in f"{t.name} {t.rat} {t.layer} {t.spec} {t.start_trigger} {t.expiry_action}".lower()
    )
