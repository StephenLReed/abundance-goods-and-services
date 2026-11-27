"""Illustrative cue angular scale, energy and control-window clustering."""

from itertools import product
from math import atan, degrees


def visibility():
    for width,distance,base,pulse,duty,battery in product((5,12,30),(1.5,3),(0.08,.14),(.4,.8),(.05,.12,.30),(.6,1.2,2.4)):
        size=60*degrees(2*atan((width/1000)/(2*distance)))
        watts=base+pulse*duty
        yield dict(width_mm=width,distance_m=distance,apparent_angle_arcminutes=round(size,6),
                   idle_w=base,increment_w=pulse,duty=duty,usable_wh=battery,duration_h=round(battery/watts,6))


def capture():
    for p,n,shared in product((.002,.005,.01,.02),(10,40,100),(0,.02,.08)):
        any_issue=1-(1-p)**n
        yield dict(independent_active_false_per_window=p,windows_in_session=n,common_outage_probability=shared,
                   any_independent_issue=round(any_issue,6),
                   any_with_shared_issue=round(shared+(1-shared)*any_issue,6))
