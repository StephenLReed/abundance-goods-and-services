"""Reproducible approximations for Ringball equipment and instrumentation."""

from itertools import product
from math import cos, pi, radians


FORECAST = (
    ("constrained", .156, .04524, .02714, .00516, .42806),
    ("central", .3306, .15869, .11426, .03542, .60231),
    ("fast", .6083, .39540, .34795, .17049, .56729),
)


def approved_forecast():
    for name, venue, full, sensor, robot, scaled in FORECAST:
        yield dict(case=name, suitable_approved_venue=venue, repeated_full=full,
                   repeated_with_sensors=sensor, repeated_with_physical_robot=robot,
                   scaled_when_full_sensor_misses=scaled)


def release():
    ball_mass = .43
    for speed, player_mass in product((5, 8, 12), (55, 75, 95)):
        impulse = ball_mass * speed
        yield dict(ball_kg=ball_mass, speed_m_s=speed, player_kg=player_mass,
                   ball_energy_J=round(.5 * ball_mass * speed**2, 4), ball_impulse_Ns=round(impulse, 4),
                   unbraced_recoil_m_s=round(impulse / player_mass, 5),
                   recoil_shared_with_75kg_partner_m_s=round(impulse / (player_mass + 75), 5),
                   angular_speed_rad_s_for_0_30m_lever_8kgm2=round(impulse * .3 / 8, 5))


def clearance_and_curve():
    ball_mass, r_ball, r_ring, rho = .43, .69 / (2*pi), .42 / 2, 1.12
    for distance, angle, coefficient in product((3, 6), (0, 30, 45), (.17, .24, .27, .34)):
        deflection = .25 * rho * pi * r_ball**2 / ball_mass * coefficient * distance**2
        yield dict(distance_m=distance, approach_angle_deg=angle, side_force_coefficient=coefficient,
                   projected_minimum_center_margin_cm=round((r_ring*cos(radians(angle))-r_ball)*100, 3),
                   first_order_side_deflection_cm=round(deflection*100, 3))


def imaging():
    for speed, fps, milliseconds in product((5, 8, 12), (60, 120, 240), (1, 2)):
        yield dict(ball_speed_m_s=speed, frames_per_s=fps, exposure_ms=milliseconds,
                   movement_between_frames_m=round(speed/fps, 4), smear_m=round(speed*milliseconds/1000, 4),
                   nominal_radius_m=round(.69/(2*pi), 4), raw_length_left_m=2.5)
