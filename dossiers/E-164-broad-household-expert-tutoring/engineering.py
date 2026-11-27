"""Independent toy sample sizing and assigned instruction cost equations."""

from itertools import product
from math import ceil
from statistics import NormalDist


def power():
    n=NormalDist()
    for margin,true_effect,power_target,domains,attrition,cluster,icc in product(
            (.08,.1,.14),(-.02,0,.025),(.8,.9),(1,4),(.08,.2,.31),(1,20),(0,.05)):
        per_domain=power_target**(1/domains)
        complete=ceil(2*((n.inv_cdf(.975)+n.inv_cdf(per_domain))/(margin+true_effect))**2)
        factor=1+(cluster-1)*icc
        assigned=ceil(complete*factor/(1-attrition)/cluster)*cluster
        yield dict(noninferiority_margin=margin,assumed_true_ai_minus_human_sd=true_effect,desired_joint_power=power_target,
                   independent_domain_count=domains,per_domain_power=round(per_domain,7),
                   iid_complete_per_arm_domain=complete,attrition=attrition,original_cluster_size=cluster,intracluster_correlation=icc,
                   indicated_assigned_per_arm_domain=assigned,usual_practice_arm_requires_its_own_power=True)


def tuition():
    for hours,coach,groups,tool,extra in product((5,8,12),(24,35,55),(1,4,8),(8,12,22),(.15,.25,.55)):
        yield dict(teacher_contact_hours=hours,loaded_tutor_hour=coach,group_size=groups,tool_cost_per_learner=tool,
                   independent_sampled_extra_attention_hours=extra,direct_human_one_to_one=round(hours*coach,2),
                   hybrid_shared_teacher_and_tool=round(hours*coach/groups+tool,2),
                   mostly_automated_direct=round(extra*coach+tool,2))
