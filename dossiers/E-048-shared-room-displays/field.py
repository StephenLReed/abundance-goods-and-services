"""Replay synthetic occupied-room measurements under the original installed-room contract."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

START = date(2036, 10, 3)
END = date(2036, 12, 31)
SCALES = ("chip", "panel", "room")
CLOCKS_MS = {"chip":1500, "panel":2000, "room":3500}
KINDS = ("matched", "projection", "literal_chip", "two_aerial_planes", "strict_volume")
PROJECTED = {"surface_projection","shared_virtual_optic","aerial_real_plane","real_empty_air_volume"}


@dataclass(frozen=True)
class Room:
    id: str
    operator: str
    system: str
    family: str
    normal_paid_use_all_window: bool = True
    identity_precommitted: bool = True
    unrelated_site: str = ""


@dataclass(frozen=True)
class Viewer:
    position: str
    person: str
    azimuth_deg: float
    bright_luminance: float
    black_luminance: float
    recognized_correctly: bool = True
    no_headset_or_private_screen: bool = True
    measured_under_unchanged_ambient: bool = True
    view_has_no_critical_occlusion_or_ghost: bool = True
    physically_pose_correct: bool = True


@dataclass(frozen=True)
class Frame:
    scale: str
    system: str
    canonical_task: str
    width_cm: float
    ambient_lux: float
    graphic_type: str
    elapsed_ms: int
    viewers: tuple[Viewer,...]
    focus_confirmed_independently: bool = True
    geometry_localized_independently: bool = True
    separate_display_at_required_size: bool = True
    safe_certified_installed_operation: bool = True
    original_first_output: bool = True
    clear_air_nearest_surface_cm: float = 15
    localized_depth_cm: float = 0
    extra_carrier_at_image: bool = False
    simultaneous_view_verified: bool = True


@dataclass(frozen=True)
class Event:
    room: str
    id: str
    day: date
    kind: str
    frozen_task: str
    viewers_at_declared_places: tuple[tuple[str,str],...]
    frames: tuple[Frame,...]
    actual_linked_task: bool = True
    first_elapsed_ms: int = 5200


def correct_width(frame):
    if frame.scale == "chip":
        return 4 <= frame.width_cm <= 12
    if frame.scale == "panel":
        return 16 <= frame.width_cm <= 40
    return frame.width_cm >= 150


def qualifies_frame(room,event,f,kind):
    actual={(v.person,v.position) for v in f.viewers}
    expected=set(event.viewers_at_declared_places)
    tasks_locked = f.canonical_task==event.frozen_task and f.system==room.system
    timing = f.original_first_output and 0<=f.elapsed_ms<=CLOCKS_MS[f.scale]
    display = (correct_width(f) and f.separate_display_at_required_size and f.ambient_lux>=250
               and f.safe_certified_installed_operation and f.geometry_localized_independently)
    seating = (f.simultaneous_view_verified and actual==expected and len(f.viewers)==len(expected) and len({v.person for v in f.viewers})>=3
               and len({v.position for v in f.viewers})>=3)
    usable = all(v.recognized_correctly and v.no_headset_or_private_screen and v.measured_under_unchanged_ambient
                 and v.view_has_no_critical_occlusion_or_ghost and v.black_luminance>0
                 and v.bright_luminance>=3*v.black_luminance for v in f.viewers)
    if not all((tasks_locked,timing,display,seating,usable)):
        return False
    if kind=="matched":
        return True
    if f.graphic_type not in PROJECTED:
        return False
    aerial_required = (f.scale=="chip" and kind in {"literal_chip","two_aerial_planes","strict_volume"}
                       or f.scale=="panel" and kind in {"two_aerial_planes","strict_volume"})
    if aerial_required:
        return (f.graphic_type=="aerial_real_plane" and f.focus_confirmed_independently
                and f.clear_air_nearest_surface_cm>=10 and not f.extra_carrier_at_image)
    if f.scale=="room" and kind=="strict_volume":
        angles=[v.azimuth_deg for v in f.viewers]
        return (f.graphic_type=="real_empty_air_volume" and f.focus_confirmed_independently
                and f.localized_depth_cm>=50 and max(angles)-min(angles)>=40 and not f.extra_carrier_at_image
                and all(v.physically_pose_correct for v in f.viewers))
    return True


def adjudicate(rooms,events,operators):
    observations=defaultdict(list)
    seen=set()
    for e in events:
        if not START<=e.day<=END:
            continue
        if (e.room,e.id) in seen:
            raise ValueError("Freeze one first-response record for each original event.")
        seen.add((e.room,e.id))
        observations[e.room].append(e)
    original=Counter(r.operator for r in rooms)
    sites={op:{r.unrelated_site for r in rooms if r.operator==op} for op in original}
    installed=(len(original)>=2 and set(original)==set(operators)
               and len(set(operators.values()))==len(operators)
               and len({r.id for r in rooms})==len(rooms)
               and len({r.unrelated_site for r in rooms})==len(rooms)
               and all(len(site)>=5 for site in sites.values())
               and len({r.family for r in rooms})==1
               and all(r.normal_paid_use_all_window and r.identity_precommitted for r in rooms))
    summary,by_room=[],[]
    for variant in KINDS:
        total=Counter()
        good=Counter()
        verified_operator_blocks=set()
        complete=True
        for r in rooms:
            own=Counter()
            wins=Counter()
            for event in observations[r.id]:
                own[event.kind]+=1
                needed=set(SCALES) if event.kind=="linked" else {event.kind}
                actual={f.scale for f in event.frames}
                result=(needed==actual and len(event.frames)==len(needed)
                        and all(qualifies_frame(r,event,f,variant) for f in event.frames))
                if event.kind=="linked":
                    result=result and event.actual_linked_task and 0<=event.first_elapsed_ms<=6000
                    if result:
                        verified_operator_blocks.add((r.operator,(event.day-START).days//30))
                wins[event.kind]+=bool(result)
            minima=(all(own[s]>=3 and wins[s]>=1 for s in SCALES) and own["linked"]>=1 and wins["linked"]>=1)
            complete &= minima
            by_room.append({"room":r.id,"operator":r.operator,"variant":variant,"original_counts":"/".join(str(own[s]) for s in (*SCALES,"linked")),
                            "verified_counts":"/".join(str(wins[s]) for s in (*SCALES,"linked")),"all_room_formats_observed":minima})
            total.update(own)
            good.update(wins)
        recurrence=all((operator,block) in verified_operator_blocks for operator in original for block in range(3))
        all_outcomes=all(total[k]>0 and 10*good[k]>=9*total[k] for k in (*SCALES,"linked"))
        summary.append({"variant":variant,"identity_booked_operating_independent_rooms":installed,"original_room_count":len(rooms),
                        "room_minimum_and_same_installation_outcomes":complete,"all_three_blocks_each_operator":recurrence,
                        **{f"{s}_assigned":total[s] for s in (*SCALES,"linked")},
                        **{f"{s}_qualified":good[s] for s in (*SCALES,"linked")},
                        "qualifies":installed and complete and recurrence and all_outcomes})
    return summary,by_room


def build(room, regime):
    seats=tuple(Viewer(p, f"{room.id}-{p}", az, luminance, 21.)
                for p,az,luminance in (("left",-22,82),("center",0,103),("right",24,84)))
    locked=tuple((v.person,v.position) for v in seats)
    output = {
        "panel_substitute":("flat_emissive",)*3,
        "surface_kit":("surface_projection",)*3,
        "virtual_object":("shared_virtual_optic","surface_projection","surface_projection"),
        "two_aerial":("aerial_real_plane","aerial_real_plane","surface_projection"),
        "exact_volume":("aerial_real_plane","aerial_real_plane","real_empty_air_volume"),
        "fog_in_open_coordinates":("aerial_real_plane","aerial_real_plane","real_empty_air_volume"),
        "single_virtual_room_plane":("aerial_real_plane","aerial_real_plane","shared_virtual_optic"),
        "tiny_inset_on_huge_display":("flat_emissive",)*3,
        "narrow_angular_volume":("aerial_real_plane","aerial_real_plane","real_empty_air_volume"),
        "no_verified_physical_volume_depth":("aerial_real_plane","aerial_real_plane","real_empty_air_volume"),
    }.get(regime,("aerial_real_plane","surface_projection","surface_projection"))

    def frame(scale,task,block,event_kind):
        i=SCALES.index(scale)
        f=Frame(scale,room.system,task,(8,25,174)[i],285,output[i],(890,1210,2270)[i],seats,localized_depth_cm=56 if i==2 else 0)
        if regime=="small_dark_demo":
            f=replace(f,ambient_lux=90)
        if regime=="false_floating_position" and i==0:
            f=replace(f,clear_air_nearest_surface_cm=9)
        if regime=="focus_not_independently_confirmed" and i==0:
            f=replace(f,focus_confirmed_independently=False)
        if regime=="dark_edge_at_one_included_position" and i==1:
            f=replace(f,viewers=(*seats[:2],replace(seats[2],bright_luminance=60.0)))
        if (i==1 and event_kind=="linked" and block==0 and
                (regime=="one_original_linked_failure" and room.id=="A0"
                 or regime=="four_original_linked_failures" and room.id in {"A0","A1","B0","B1"})):
            f=replace(f,viewers=(*seats[:2],replace(seats[2],recognized_correctly=False)))
        if regime=="wrong_viewer_at_linked_large_scale" and i==2 and event_kind=="linked":
            f=replace(f,viewers=(*seats[:2],replace(seats[2],person="another-participant")))
        if regime=="no_verified_physical_volume_depth" and i==2:
            f=replace(f,localized_depth_cm=45)
        if regime=="fog_in_open_coordinates" and i==2:
            f=replace(f,extra_carrier_at_image=True)
        if regime=="narrow_angular_volume" and i==2:
            f=replace(f,viewers=(replace(seats[0],azimuth_deg=-17),seats[1],replace(seats[2],azimuth_deg=19)))
        if regime=="different_installed_projector_for_panel" and i==1:
            f=replace(f,system="other-kit")
        if regime=="first_output_needs_retry" and i==2:
            f=replace(f,original_first_output=False)
        if regime=="tiny_inset_on_huge_display" and i==0:
            f=replace(f,separate_display_at_required_size=False)
        if regime=="headsets_do_the_work":
            f=replace(f,viewers=tuple(replace(v,no_headset_or_private_screen=False) for v in f.viewers))
        if regime=="seats_only_view_one_at_a_time":
            f=replace(f,simultaneous_view_verified=False)
        if regime=="unrelated_task_when_room_output_arrives" and i==2 and event_kind=="linked":
            f=replace(f,canonical_task="different-approved-task")
        return f

    for block in range(3):
        day=START+timedelta(days=30*block+5)
        for scale in SCALES:
            for j in range(2):
                task=f"case-{block}-{scale}-{j}"
                if regime=="too_few_assigned_small_cases" and scale=="chip" and block>0:
                    continue
                yield Event(room.id,f"{block}-{scale}-{j}",day,scale,task,locked,(frame(scale,task,block,scale),))
        if not (regime=="missing_middle_operator_block" and block==1 and room.operator=="B"):
            task=f"related-set-{block}"
            yield Event(room.id,f"{block}-linked",day,"linked",task,locked,tuple(frame(s,task,block,"linked") for s in SCALES))


def fixtures():
    specs=[
        ("literal_hybrid",2),("panel_substitute",0),("surface_kit",1),("virtual_object",1),
        ("two_aerial",3),("exact_volume",4),("fog_in_open_coordinates",3),("single_virtual_room_plane",3),
        ("narrow_angular_volume",3),("no_verified_physical_volume_depth",3),("false_floating_position",1),
        ("focus_not_independently_confirmed",1),("small_dark_demo",-1),("dark_edge_at_one_included_position",-1),
        ("wrong_viewer_at_linked_large_scale",-1),("unrelated_task_when_room_output_arrives",-1),
        ("different_installed_projector_for_panel",-1),("first_output_needs_retry",-1),("tiny_inset_on_huge_display",-1),
        ("headsets_do_the_work",-1),("seats_only_view_one_at_a_time",-1),("one_original_linked_failure",2),
        ("four_original_linked_failures",-1),("missing_middle_operator_block",-1),("paid_demo_only",-1),
        ("same_affiliate_twice",-1),("not_enough_unrelated_rooms",-1),("too_few_assigned_small_cases",-1),
    ]
    results,rooms_results,readings=[],[],[]
    for scenario,limit in specs:
        rooms=[Room(f"{o}{i}",o,f"kit-{o}-{i}","approved-v3",scenario!="paid_demo_only",True,f"site-{o}-{i}")
               for o in ("A","B") for i in range(4 if scenario=="not_enough_unrelated_rooms" and o=="B" else 6)]
        operators={"A":"Owner1","B":"Owner1" if scenario=="same_affiliate_twice" else "Owner2"}
        events=[a for r in rooms for a in build(r,scenario)]
        methods,rms=adjudicate(rooms,events,operators)
        for i,row in enumerate(methods):
            assert row["qualifies"]==(i<=limit),(scenario,row)
        results.extend({"fixture":scenario,**r} for r in methods)
        rooms_results.extend({"fixture":scenario,**r} for r in rms)
        if scenario in {"literal_hybrid","dark_edge_at_one_included_position","exact_volume","wrong_viewer_at_linked_large_scale"}:
            for e in events:
                if e.room not in {"A0","B0"}:
                    continue
                for f in e.frames:
                    for v in f.viewers:
                        readings.append({"fixture":scenario,"room":e.room,"original":e.id,"event_kind":e.kind,"date":e.day,
                                         **{k:x for k,x in vars(f).items() if k!="viewers"},
                                         **vars(v),"measured_contrast_ratio":round(v.bright_luminance/v.black_luminance,6)})
    return {"field_variant_verdicts":results,"original_rooms_by_variant":rooms_results,"original_viewer_measurements":readings}
