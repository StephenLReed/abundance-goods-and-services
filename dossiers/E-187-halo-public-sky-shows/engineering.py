"""Observer geometry and ground program funding in constant 2026 dollars."""

from math import atan, degrees, pi, sqrt


def observer_geometry():
    for height in (550, 800, 1200):
        for baseline in (1, 5, 20, 40):
            for node_count in (10000, 11000):
                spacing = 2 * pi * (6371 + height) * 8 / node_count
                yield dict(height_km=height, baseline_km=baseline, nodes_in_eight_uniform_planes=node_count,
                           transverse_spacing_km=round(spacing, 3),
                           along_trace_span_twelve_deg=round(2 * degrees(atan(5.5 * spacing / height)), 3),
                           relative_site_angle_deg=round(2 * degrees(atan(.5 * baseline / height)), 3),
                           transverse_motion_in_eight_seconds_deg=round(degrees(atan(7.45 * 8 / height)), 3),
                           v4_5_to_v7_41_flux_ratio=round(10 ** (.4 * (7.41 - 4.5)), 3))


def recognition():
    for correct in (32, 37, 38, 42, 47):
        n, z = 50, 1.96
        p = correct / n
        width = z * sqrt(p * (1-p) / n + z**2 / (4*n*n))
        yield dict(original=n, correct=correct, score=p, official_pass=p>=.75,
                   wilson_lower95=round((p+z*z/(2*n)-width)/(1+z*z/n), 4))


def weather():
    for normal, backup, common_lost in ((.55,.40,.20),(.70,.50,.10),(.85,.60,.04)):
        one_by_deadline=normal+(1-normal)*backup
        yield dict(primary_good=normal, backup_good_given_primary_bad=backup,
                   season_level_infrastructure_loss=common_lost, one_good=round(one_by_deadline,4),
                   two_good=round((1-common_lost)*one_by_deadline**2,4))


def proof_program():
    costs=(.24,.32,.41,.49,.72,1.10,1.45,2.20,3.60,1.80)
    for case, participation, qualification_year, release_budget in (
            ("base",.65,None,1),("central",.72,None,1),("depicted_high",.88,2035,1),
            ("late_external",.72,2037,1),("funding_gap",.45,2035,1),("high_overrun",.88,2035,1.35)):
        present_gap=0
        for year, released_program in enumerate(costs,2028):
            external_ready=qualification_year is not None and year>=qualification_year
            cost=released_program*release_budget
            if year>=2035 and not external_ready:
                cost*=.32
            cash_grants=cost*participation
            gap=cost-cash_grants
            present_gap+=gap/1.12**(year-2027)
            yield dict(case=case,year=year,external_contract_and_review_gate=external_ready,
                       scope="ground_fit_and_controls" if year<2035 or not external_ready else "ground_event_protocol",
                       eligible_ground_spend=round(cost*1e6), assumed_grant_support=round(cash_grants*1e6),
                       unfunded_gap=round(gap*1e6), cumulative_present_gap=round(present_gap*1e6))
