"""Builds the figures of the post "Security groups for Pods at scale" and puts them into the report.

    python3 tools/diagrams/build_sgpp_scale.py

Copies the kit block and the two figures into assets/reports/sgpp-scale-pod-start.html between the
<!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/sgpp-scale-pod-start/ (not published; tools/ is excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, test setup and the API path of one Pod (wide + phone layout)
    fig2.en.html / .ko     Figure 2, why a rollout restart waits: 54 branch ENIs per node and the 60 s cooldown
"""
import re
from pathlib import Path

import kit
from kit import group, icon, legend_icon, legend_line, mark, num, path, rect, svg, t

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/sgpp-scale-pod-start.html"
FRAGS = Path(__file__).resolve().parent / "out" / "sgpp-scale-pod-start"  # build fragments, not published

POD, DEP, CRD, API = "k8s-pod.svg", "k8s-deploy.svg", "k8s-crd.svg", "k8s-api.svg"
NODE = "k8s-node.svg"
EKS, EC2 = "Arch_Amazon-Elastic-Kubernetes-Service_48.svg", "Arch_Amazon-EC2_48.svg"
ENI = "Res_Amazon-VPC_Elastic-Network-Interface_48.svg"
VPC, SUB, EC2G = "Virtual-private-cloud-VPC_32.svg", "Private-subnet_32.svg", "EC2-instance-contents_32.svg"

CREDIT = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0", "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0)")


def credit_narrow(y):
    return (t(180, y, "Icons: AWS Architecture Icons;", "아이콘: AWS Architecture Icons,", 12, 400, "muted", "middle")
            + t(180, y + 16, "Kubernetes icons, CC BY 4.0", "Kubernetes 아이콘(CC BY 4.0)", 12, 400, "muted", "middle"))


def swatch(x, y, cls, en, ko):
    """Legend sample for a box style."""
    return rect(x, y - 11, 26, 14, cls, 3) + t(x + 34, y, en, ko, 12, 400, "muted")


# ============================================================================ Figure 1
# step: (n, badge kind, wide EN, wide KO, narrow EN lines, narrow KO lines)
STEPS = [
    (1, "acc", "A Pod that matches the SecurityGroupPolicy is created.",
     "SecurityGroupPolicy에 맞는 Pod 생성",
     ["Pod created (matches the policy)"], ["Pod 생성(정책에 맞는 Pod)"]),
    (2, "acc", "The controller calls CreateNetworkInterface and CreateNetworkInterfacePermission (account limits).",
     "컨트롤러의 CreateNetworkInterface, CreateNetworkInterfacePermission 호출(계정 제한 적용)",
     ["Two EC2 API calls per branch ENI,", "under the account's limits"], ["branch ENI마다 EC2 API 호출 두 번", "(계정 제한 적용)"]),
    (3, "acc", "The branch ENI is attached to the node's trunk ENI.",
     "branch ENI를 노드의 trunk ENI에 연결",
     ["Branch ENI attached to the trunk ENI"], ["branch ENI를 trunk ENI에 연결"]),
    (4, "acc", "The controller writes the vpc.amazonaws.com/pod-eni annotation. Measured: Pod creation → this annotation.",
     "vpc.amazonaws.com/pod-eni 어노테이션 기록. 측정 구간: Pod 생성 → 이 어노테이션",
     ["Annotation vpc.amazonaws.com/pod-eni", "written (measured from Pod creation)"],
     ["vpc.amazonaws.com/pod-eni 어노테이션 기록", "(Pod 생성부터 여기까지 측정)"]),
    (5, "line", "When a Pod is deleted, its branch ENI is kept 60 s, then removed with DeleteNetworkInterface.",
     "Pod 삭제 후 branch ENI 60초 보관, 이후 DeleteNetworkInterface로 삭제",
     ["Deleted Pod: branch ENI kept 60 s,", "then DeleteNetworkInterface"], ["삭제된 Pod의 branch ENI 60초 보관,", "이후 DeleteNetworkInterface"]),
]
APIS = [  # (name, before -> after)
    ("CreateNetworkInterface", ("100 / 5 → 110 / 15", "100 / 5 → 110 / 15")),
    ("CreateNetworkInterfacePermission", ("50 / 5 → 60 / 15", "50 / 5 → 60 / 15")),
    ("DeleteNetworkInterface", ("100 / 5, not raised", "100 / 5, 변경 없음")),
]
LIMITS_HEAD = ("bucket / refill per s: before → after", "버킷 / 초당 리필: 변경 전 → 후")
FIG1_LABEL = ("Figure 1. Test setup and the API path of one Pod with a Pod security group: the Pod is created, the VPC "
              "Resource Controller in the EKS control plane calls CreateNetworkInterface and "
              "CreateNetworkInterfacePermission under the account's EC2 API limits, the branch ENI is attached to the "
              "node's trunk ENI, and the controller writes the pod-eni annotation. A deleted Pod's branch ENI is kept "
              "60 seconds and then deleted",
              "그림 1. 테스트 구성과 Pod 보안 그룹이 붙은 Pod 하나의 API 경로: Pod가 생성되면 EKS 컨트롤 플레인의 VPC "
              "Resource Controller가 계정의 EC2 API 제한 안에서 CreateNetworkInterface와 "
              "CreateNetworkInterfacePermission을 호출하고, branch ENI를 노드의 trunk ENI에 연결한 뒤 pod-eni "
              "어노테이션을 기록합니다. 삭제된 Pod의 branch ENI는 60초 보관된 뒤 삭제됩니다")


def fig1_wide():
    s = ""
    # Kubernetes API
    s += rect(12, 12, 220, 204, "card", 8) + icon(API, 22, 20, 30) + t(60, 41, "Kubernetes API", None, 14, 700)
    s += icon(DEP, 22, 64, 30) + t(60, 78, "Deployment sgpp", None, 13, 700)
    s += t(60, 95, "pause Pods, sgpp=true", "sgpp=true 레이블 Pod", 12, 400, "muted")
    s += t(60, 112, "0 → 50–500 at once,", "한 번에 0 → 50~500개", 12, 400, "muted")
    s += t(60, 128, "or rollout restart", "또는 rollout restart", 12, 400, "muted")
    s += icon(CRD, 22, 146, 30) + t(60, 160, "SecurityGroupPolicy", None, 13, 700)
    s += t(60, 177, "sgpp=true → Pod SG", None, 12, 400, "muted")
    # EKS control plane
    s += rect(276, 12, 220, 204, "card", 8) + icon(EKS, 286, 20, 30)
    s += t(324, 41, "EKS control plane", "EKS 컨트롤 플레인", 14, 700)
    s += t(288, 80, "VPC Resource Controller", None, 13, 700) + t(288, 98, "cluster IAM role", "클러스터 IAM 역할", 12, 400, "muted")
    s += t(288, 124, "one branch ENI per Pod", "Pod마다 branch ENI 하나", 12, 400, "ink")
    s += t(288, 152, "Deleted Pod:", "삭제된 Pod:", 12, 700, "acc")
    s += t(288, 168, "branch ENI kept 60 s,", "branch ENI 60초 보관,", 12, 400, "acc")
    s += t(288, 184, "then deleted", "이후 삭제", 12, 400, "acc")
    # EC2 API
    s += rect(540, 12, 268, 204, "card", 8) + icon(EC2, 550, 20, 30)
    s += t(588, 39, "Amazon EC2 API", None, 14, 700) + t(588, 56, "per account, per Region", "계정·리전별 요청 제한", 12, 400, "muted")
    s += t(552, 82, *LIMITS_HEAD, 12, 400, "muted")
    for i, (name, val) in enumerate(APIS):
        y = 104 + i * 40
        s += t(552, y, name, None, 12, 700) + t(552, y + 16, *val, 12, 400, "muted")
    # arrows between the three cards
    s += path("M232,88 L274,88", "route") + num(254, 72, 1, "acc", 9)
    s += path("M276,170 L234,170", "route") + num(254, 154, 4, "acc", 9)
    s += path("M496,100 L538,100", "route") + num(518, 84, 2, "acc", 9)
    s += path("M496,180 L538,180", "plain") + num(518, 164, 5, "line", 9)

    # VPC, subnet, runner, test nodes
    s += group("vpc", 12, 244, 796, 210, ("VPC", "VPC"), ("10.71.0.0/16", "10.71.0.0/16"), ssize=12)
    s += group("subnet", 24, 290, 772, 152, ("Private subnet", "프라이빗 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += rect(36, 334, 250, 96, "card", 8) + icon(EC2, 44, 344, 30)
    s += t(82, 364, "Runner (t3.small)", "러너(t3.small)", 13, 700)
    s += t(48, 394, "watches Pods (API server clock)", "Pod 감시(API 서버 시각 기준)", 12, 400, "muted")
    s += t(48, 412, "reads CloudTrail after each run", "실행마다 CloudTrail 조회", 12, 400, "muted")
    s += group("ec2", 302, 326, 482, 106, ("Test nodes", "테스트 노드"),
               ("10 × m6i.4xlarge or 63 × c6i.4xlarge", "m6i.4xlarge 10대 또는 c6i.4xlarge 63대"), ssize=12)
    s += icon(POD, 316, 374, 30) + icon(POD, 348, 374, 30) + icon(POD, 380, 374, 30)
    s += t(316, 424, "Pods (pause)", "Pod(pause)", 12, 400, "muted")
    s += rect(430, 372, 340, 50, "branch", 6) + icon(ENI, 438, 382, 30)
    s += t(476, 393, "Branch ENI per Pod, on the trunk ENI", "Pod마다 branch ENI(trunk ENI에 연결)", 12, 700)
    s += t(476, 411, "up to 54 per node (all 4xlarge types here)", "노드당 최대 54개(이번에 쓴 4xlarge 모두)", 12, 400, "muted")
    s += path("M640,216 L640,370", "route") + num(640, 230, 3, "acc", 9)
    s += path("M200,334 L200,218", "plain") + t(208, 236, "watch", "감시", 12, 400, "muted")

    # steps
    for i, (n, k, en, ko, *_ ) in enumerate(STEPS):
        y = 482 + i * 22
        s += num(24, y - 4, n, k, 9) + t(40, y, en, ko, 12, 400, "ink")
    s += kit.line(12, 590, 808, 590)
    s += legend_line(12, 612, "route", "Path a Pod start waits on (steps 1–4)", "Pod 시작이 기다리는 경로(1~4단계)")
    s += legend_line(330, 612, "plain", "Runner watch, branch ENI delete", "러너의 감시, branch ENI 삭제")
    row1 = [(API, "Kubernetes API", "Kubernetes API", 12), (DEP, "Deployment", "Deployment", 146),
            (CRD, "SecurityGroupPolicy (CRD)", "SecurityGroupPolicy(CRD)", 252), (EKS, "Amazon EKS", "Amazon EKS", 466),
            (EC2, "Amazon EC2", "Amazon EC2", 572), (ENI, "ENI", "ENI", 680), (POD, "Pod", "Pod", 740)]
    for ic, en, ko, x in row1:
        s += legend_icon(x, 640, ic, en, ko, size=18)
    row2 = [(VPC, "VPC", "VPC", 12), (SUB, "Private subnet", "프라이빗 서브넷", 90), (EC2G, "EC2 instance", "EC2 인스턴스", 230)]
    for ic, en, ko, x in row2:
        s += legend_icon(x, 666, ic, en, ko, size=18)
    s += t(12, 692, *CREDIT, 12, 400, "muted")
    return svg(820, 702, s, *FIG1_LABEL, cls="bdk-wide")


def fig1_narrow():
    s = ""
    s += rect(12, 8, 336, 108, "card", 8) + icon(API, 22, 16, 28) + t(58, 36, "Kubernetes API", None, 14, 700)
    s += icon(DEP, 22, 50, 26) + t(56, 64, "Deployment sgpp: 0 → 50–500 at once", "Deployment sgpp: 한 번에 0 → 50~500개", 12, 700)
    s += t(56, 80, "or rollout restart · pause Pods", "또는 rollout restart · pause Pod", 12, 400, "muted")
    s += icon(CRD, 22, 86, 26) + t(56, 104, "SecurityGroupPolicy: sgpp=true → Pod SG", None, 12, 400, "ink")
    s += path("M130,118 L130,158", "route") + num(114, 138, 1, "acc", 9)
    s += path("M230,158 L230,118", "route") + num(246, 138, 4, "acc", 9)

    s += rect(12, 160, 336, 100, "card", 8) + icon(EKS, 22, 168, 28)
    s += t(58, 188, "EKS control plane", "EKS 컨트롤 플레인", 14, 700)
    s += t(24, 214, "VPC Resource Controller · cluster IAM role", "VPC Resource Controller · 클러스터 IAM 역할", 12, 700)
    s += t(24, 232, "One branch ENI per Pod", "Pod마다 branch ENI 하나", 12, 400, "muted")
    s += t(24, 250, "Deleted Pod: branch ENI kept 60 s", "삭제된 Pod: branch ENI 60초 보관", 12, 700, "acc")
    s += path("M130,262 L130,298", "route") + num(114, 280, 2, "acc", 9)
    s += path("M230,262 L230,298", "plain") + num(246, 280, 5, "line", 9)

    s += rect(12, 300, 336, 196, "card", 8) + icon(EC2, 22, 308, 28)
    s += t(58, 326, "Amazon EC2 API", None, 14, 700) + t(58, 343, "per account, per Region", "계정·리전별 요청 제한", 12, 400, "muted")
    s += t(24, 368, *LIMITS_HEAD, 12, 400, "muted")
    for i, (name, val) in enumerate(APIS):
        y = 390 + i * 38
        s += t(24, y, name, None, 12, 700) + t(24, y + 16, *val, 12, 400, "muted")
    s += path("M130,498 L130,532", "route") + num(114, 514, 3, "acc", 9)

    s += group("subnet", 12, 534, 336, 130, ("Private subnet", "프라이빗 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += icon(POD, 300, 574, 30)
    s += t(24, 592, "Test nodes: 10 × m6i.4xlarge", "테스트 노드: m6i.4xlarge 10대", 12, 700)
    s += t(24, 608, "or 63 × c6i.4xlarge", "또는 c6i.4xlarge 63대", 12, 700)
    s += t(24, 632, "Branch ENI per Pod on the trunk ENI,", "Pod마다 branch ENI(trunk ENI에 연결),", 12, 400, "muted")
    s += t(24, 648, "up to 54 per node", "노드당 최대 54개", 12, 400, "muted")
    s += rect(12, 676, 336, 60, "card", 8) + icon(EC2, 22, 690, 26)
    s += t(56, 702, "Runner (t3.small)", "러너(t3.small)", 13, 700)
    s += t(56, 720, "watches Pods, reads CloudTrail", "Pod 감시, CloudTrail 조회", 12, 400, "muted")

    y = 764
    for n, k, _en, _ko, en_lines, ko_lines in STEPS:
        s += num(22, y - 4, n, k, 9)
        for j, (en, ko) in enumerate(zip(en_lines, ko_lines)):
            s += t(38, y + j * 16, en, ko, 12, 400, "ink")
        y += 16 * len(en_lines) + 8
    y += 6
    s += legend_line(12, y, "route", "Path a Pod start waits on", "Pod 시작이 기다리는 경로")
    s += legend_line(12, y + 22, "plain", "Runner watch, branch ENI delete", "러너의 감시, branch ENI 삭제")
    y += 50
    items = [(API, "Kubernetes API", "Kubernetes API"), (DEP, "Deployment", "Deployment"),
             (CRD, "SecurityGroupPolicy (CRD)", "SecurityGroupPolicy(CRD)"), (EKS, "Amazon EKS", "Amazon EKS"),
             (EC2, "Amazon EC2", "Amazon EC2"), (ENI, "ENI", "ENI"), (POD, "Pod", "Pod"),
             (SUB, "Private subnet", "프라이빗 서브넷")]
    for i, (ic, en, ko) in enumerate(items):
        s += legend_icon(12 + (i % 2) * 176, y + (i // 2) * 24, ic, en, ko, size=18)
    y += 4 * 24 + 4
    s += credit_narrow(y)
    return svg(360, y + 26, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2
SLOTS = 54
PANELS = [
    dict(ok=False, title=("Rollout restart of 500 Pods on 10 nodes", "노드 10대에서 Pod 500개 rollout restart"),
         sub=("50 Pods per node · maxSurge 25%", "노드당 Pod 50개 · maxSurge 25%"),
         short=(("Rollout restart of 500 Pods", "Pod 500개 rollout restart"),
                ("on 10 nodes · 50 Pods per node", "노드 10대 · 노드당 Pod 50개")),
         held=50, surge=13, inbar=("50 running Pods", "실행 중인 Pod 50개"),
         over=("surge ~13 → ~63 > 54", "surge 약 13개 → 약 63개 > 54"),
         head=("New Pods wait for a free branch ENI", "새 Pod는 빈 branch ENI를 기다림"),
         why=(("A replaced Pod's branch ENI is kept 60 s", "교체된 Pod의 branch ENI 60초 보관"),
              ("→ branch ENIs attached in waves ~60 s apart", "→ 약 60초 간격으로 나뉘어 branch ENI 연결")),
         waves=[0, 60, 120, 180, 240, 300], wave_w=20,
         box=(("Rollout total 334.3 s (default limits)", "rollout 전체 334.3초(기본 제한)"),
              ("332.1 s with the raised limits:", "제한을 올린 뒤에도 332.1초:"),
              ("raising the API limits did not change it", "API 제한을 올려도 달라지지 않음"))),
    dict(ok=True, title=("Rollout restart of 500 Pods on 63 nodes", "노드 63대에서 Pod 500개 rollout restart"),
         sub=("7 to 8 Pods per node · maxSurge 25%", "노드당 Pod 7~8개 · maxSurge 25%"),
         short=(("Rollout restart of 500 Pods", "Pod 500개 rollout restart"),
                ("on 63 nodes · 7 to 8 Pods per node", "노드 63대 · 노드당 Pod 7~8개")),
         held=8, surge=2, inbar=("7–8 Pods + surge, far below 54", "Pod 7~8개 + surge, 54보다 한참 적음"),
         over=None,
         head=("New Pods got branch ENIs within 18 s", "새 Pod 모두 18초 안에 branch ENI 연결"),
         why=(("No wait for the per-node limit", "노드당 한도 때문에 기다리지 않음"),
              ("→ rollout total 61.8 s", "→ rollout 전체 61.8초")),
         waves=[0], wave_w=20,
         box=(("~500 deletions came due together after 60 s:", "60초 뒤 삭제 약 500건이 한꺼번에:"),
              ("DeleteNetworkInterface 491 of 993 throttled", "DeleteNetworkInterface 993건 중 491건 throttling"),
              ("Pod start was not delayed", "Pod 시작은 늦어지지 않음"))),
]
FIG2_LABEL = ("Figure 2. Why a rollout restart of 500 Pods on 10 nodes waited and the same rollout on 63 nodes did not. "
              "With 50 Pods per node and a 25% surge a node needs about 63 branch ENIs but holds at most 54, and a "
              "replaced Pod's branch ENI is kept 60 seconds, so new Pods got branch ENIs in waves about 60 seconds apart "
              "and the rollout took 334.3 s, or 332.1 s with raised limits. With 7 to 8 Pods per node on 63 nodes the "
              "rollout took 61.8 s, and DeleteNetworkInterface was throttled 491 of 993 times",
              "그림 2. 노드 10대에서 Pod 500개 rollout restart는 기다렸고, 노드 63대에서는 기다리지 않은 이유. 노드당 "
              "Pod 50개에 surge 25%면 노드 하나에 branch ENI가 약 63개 필요한데 최대 54개까지만 둘 수 있고, 교체된 Pod의 "
              "branch ENI는 60초 보관되므로 새 Pod는 약 60초 간격으로 나뉘어 branch ENI를 받았고 rollout은 334.3초, "
              "제한을 올린 뒤에도 332.1초가 걸렸습니다. 노드 63대에 노드당 Pod 7~8개일 때는 rollout이 61.8초에 끝났고, "
              "DeleteNetworkInterface는 993건 중 491건이 throttling됐습니다")


def box_cls(ok, j):
    """Text colour of the result box lines: the 10-node box leads in red; the 63-node box marks the Delete line red."""
    if ok:
        return "deny" if j == 1 else "ink"
    return "deny" if j == 0 else "ink"


def bar(x0, y, slot, p):
    """One node's branch ENI slots: held by running Pods, surge that fits, surge over the limit."""
    lim = x0 + SLOTS * slot
    held = p["held"] * slot
    fit = min(p["held"] + p["surge"], SLOTS) * slot - held
    s = rect(x0, y, SLOTS * slot, 26, "card", 3) + rect(x0, y, held, 26, "branch", 3)
    s += rect(round(x0 + held, 1), y, round(fit, 1), 26, "okbox", 2)
    if p["held"] + p["surge"] > SLOTS:
        s += rect(round(lim, 1), y, round((p["held"] + p["surge"] - SLOTS) * slot, 1), 26, "denybox", 2)
    s += rect(round(lim - 1, 1), y - 8, 2, 42, "fill-line")
    s += t(round(lim, 1), y - 12, "limit 54", "한도 54", 12, 700, "ink", "middle")
    return s


def timeline(x0, y, scale, p, labels):
    s = kit.line(x0, y + 16, x0 + 340 * scale, y + 16)
    for w in p["waves"]:
        s += rect(round(x0 + w * scale, 1), y, round(p["wave_w"] * scale, 1), 14, "fill-acc", 2)
    for sec in labels:
        x = round(x0 + sec * scale, 1)
        s += t(x, y + 32, f"{sec}" if sec else "0 s", f"{sec}" if sec else "0초", 12, 400, "muted", "middle")
    return s


def fig2_wide():
    s = ""
    for i, p in enumerate(PANELS):
        x = 12 + i * 404
        k = "ok" if p["ok"] else "deny"
        s += rect(x, 12, 392, 362, "card", 10) + icon(NODE, x + 12, 20, 30)
        s += t(x + 50, 36, *p["title"], 13, 700) + t(x + 50, 54, *p["sub"], 12, 400, "muted")
        s += t(x + 16, 84, "Branch ENIs on one node", "노드 하나의 branch ENI", 12, 700)
        s += bar(x + 16, 96, 5.5, p)
        s += t(x + 24, 114, *p["inbar"], 12, 700) if not p["ok"] else t(x + 16 + 11 * 5.5, 114, *p["inbar"], 12, 700)
        if p["over"]:
            s += t(x + 376, 142, *p["over"], 12, 700, "deny", "end")
        s += mark(x + 26, 166, p["ok"], 9) + t(x + 42, 171, *p["head"], 12.5, 700, k)
        s += t(x + 16, 194, *p["why"][0], 12, 400, "ink") + t(x + 16, 211, *p["why"][1], 12, 400, "ink")
        s += t(x + 16, 236, "seconds after the restart", "restart 후 경과 시간(초)", 12, 400, "muted")
        s += timeline(x + 16, 244, 1.035, p, [0, 60, 120, 180, 240, 300])
        s += rect(x + 16, 296, 360, 66, "denybox" if not p["ok"] else "card2", 6)
        for j, (en, ko) in enumerate(p["box"]):
            s += t(x + 28, 316 + j * 18, en, ko, 12, 700 if j == 0 else 400, box_cls(p["ok"], j))
    s += kit.line(12, 388, 808, 388)
    s += swatch(12, 412, "branch", "Branch ENIs of running Pods", "실행 중인 Pod의 branch ENI")
    s += swatch(250, 412, "okbox", "Surge Pods that fit", "한도 안에 들어가는 surge Pod")
    s += swatch(500, 412, "denybox", "Surge Pods over the limit (wait)", "한도를 넘는 surge Pod(대기)")
    s += rect(12, 426, 2, 16, "fill-line") + t(24, 438, "Per-node branch ENI limit", "노드당 branch ENI 한도", 12, 400, "muted")
    s += swatch(250, 438, "fill-acc", "Branch ENIs attached (one wave)", "branch ENI 연결(한 묶음)")
    s += legend_icon(500, 440, NODE, "Kubernetes node", "Kubernetes 노드", size=18)
    s += t(12, 464, *CREDIT, 12, 400, "muted")
    return svg(820, 474, s, *FIG2_LABEL, cls="bdk-wide")


def fig2_narrow():
    s = ""
    for i, p in enumerate(PANELS):
        y0 = 8 + i * 330
        k = "ok" if p["ok"] else "deny"
        s += rect(8, y0, 344, 318, "card", 10) + icon(NODE, 18, y0 + 10, 26)
        s += t(50, y0 + 24, *p["short"][0], 13, 700) + t(50, y0 + 41, *p["short"][1], 12, 400, "muted")
        s += t(20, y0 + 68, "Branch ENIs on one node", "노드 하나의 branch ENI", 12, 700)
        s += bar(20, y0 + 80, 4.6, p)
        if not p["ok"]:
            s += t(28, y0 + 98, *p["inbar"], 12, 700)
            s += t(340, y0 + 124, *p["over"], 12, 700, "deny", "end")
        else:
            s += t(20, y0 + 124, *p["inbar"], 12, 700)
        s += mark(30, y0 + 146, p["ok"], 9) + t(46, y0 + 151, *p["head"], 12.5, 700, k)
        s += t(20, y0 + 172, *p["why"][0], 12, 400, "ink") + t(20, y0 + 189, *p["why"][1], 12, 400, "ink")
        s += timeline(24, y0 + 200, 0.9, p, [0, 60, 120, 180, 240, 300])
        s += rect(16, y0 + 244, 328, 66, "denybox" if not p["ok"] else "card2", 6)
        for j, (en, ko) in enumerate(p["box"]):
            s += t(26, y0 + 264 + j * 18, en, ko, 12, 700 if j == 0 else 400, box_cls(p["ok"], j))
    y = 684
    s += swatch(12, y, "branch", "Branch ENIs of running Pods", "실행 중인 Pod의 branch ENI")
    s += swatch(12, y + 22, "okbox", "Surge Pods that fit", "한도 안에 들어가는 surge Pod")
    s += swatch(12, y + 44, "denybox", "Surge Pods over the limit (wait)", "한도를 넘는 surge Pod(대기)")
    s += rect(24, y + 54, 2, 16, "fill-line") + t(46, y + 66, "Per-node branch ENI limit", "노드당 branch ENI 한도", 12, 400, "muted")
    s += swatch(12, y + 88, "fill-acc", "Branch ENIs attached (one wave)", "branch ENI 연결(한 묶음)")
    s += legend_icon(16, y + 112, NODE, "Kubernetes node", "Kubernetes 노드", size=18)
    s += credit_narrow(y + 140)
    return svg(360, y + 166, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ report
def resp(*svgs):
    return '<div class="bdk-resp">' + "".join(svgs) + "</div>"


def inject(text, name, content):
    pat = re.compile(rf"(<!-- bdk:{re.escape(name)} -->)(.*?)(<!-- /bdk:{re.escape(name)} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"marker <!-- bdk:{name} --> not found in {REPORT.name}")
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(3), text, count=1)


def main():
    FRAGS.mkdir(parents=True, exist_ok=True)
    written = {}
    kit.reset()
    for lang in ("en", "ko"):
        kit.set_lang(lang)
        written[f"fig1.{lang}.html"] = resp(fig1_wide(), fig1_narrow())
        written[f"fig2.{lang}.html"] = resp(fig2_wide(), fig2_narrow())
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for n in ("fig1.en", "fig1.ko", "fig2.en", "fig2.ko"):
        rep = inject(rep, n, written[f"{n}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
