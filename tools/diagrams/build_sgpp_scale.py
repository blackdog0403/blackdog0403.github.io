"""Builds the figures of the post "Security groups for Pods at scale" and puts them into the report.

    python3 tools/diagrams/build_sgpp_scale.py

Copies the kit block and the five figures into assets/reports/sgpp-scale-pod-start.html between the
<!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/sgpp-scale-pod-start/ (not published; tools/ is excluded from the site):
    kit.html               kit <style> and sprite (icons, arrowheads), once per page
    fig1.en.html / .ko     Figure 1, what happens when a Pod is created and deleted, and which steps the docs cover
    fig2.en.html / .ko     Figure 2, test setup (wide + phone layout)
    fig3.en.html / .ko     Figure 3, chart: share of Pods with a branch ENI by wait, default vs raised limits
    fig4.en.html / .ko     Figure 4, why a rollout restart waits: 54 branch ENIs per node and the 60 s cooldown
    fig5.en.html / .ko     Figure 5, chart: branch ENIs in the VPC during the rollout, 10 vs 63 nodes
"""
import math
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


# ============================================================================ Figure 1, what happens per Pod
NAT = "Res_Amazon-VPC_NAT-Gateway_48.svg"
PUB = "Public-subnet_32.svg"
# lane: (x, icon, name line 1, name line 2, short name for the phone layout)
LANES = [
    (60, API, ("Kubernetes", None), ("API", None), ("Kubernetes API", None)),
    (160, EKS, ("VPC Resource", None), ("Controller", None), ("Controller", "컨트롤러")),
    (260, EC2, ("Amazon", None), ("EC2 API", None), ("EC2 API", None)),
    (360, NODE, ("Node", "노드"), ("VPC CNI", None), ("Node", "노드")),
]
DOC, NODOC = ("Docs", "문서"), ("Not in docs", "문서에 없음")
DELETED = ("When the Pod is deleted", "Pod가 삭제되면")
# (n, line kind, from lane, to lane, in the docs, action, notes)
FLOW = [
    (1, "route", 0, 1, True, ("A matching Pod is created", "레이블이 맞는 Pod 생성"),
     [("SecurityGroupPolicy picks Pods by label", "SecurityGroupPolicy가 레이블로 Pod 선택")]),
    (2, "route", 1, 2, True, ("CreateNetworkInterface", None),
     [("branch ENI with the Pod security groups", "Pod 보안 그룹을 단 branch ENI 생성"),
      ("account request limit applies (Table 1)", "계정 요청 제한 적용(표 1)")]),
    (3, "route", 1, 2, False, ("CreateNetworkInterfacePermission", None),
     [("once per branch ENI (CloudTrail, this test)", "branch ENI마다 한 번(CloudTrail, 이번 테스트)"),
      ("lower default limit: 50 / 5", "기본 제한이 더 낮음: 50 / 5")]),
    (4, "route", 1, 3, True, ("Attach it to the node's trunk ENI", "노드의 trunk ENI에 연결"),
     [("up to 54 branch ENIs per 4xlarge node", "4xlarge 노드당 branch ENI 최대 54개")]),
    (5, "route", 1, 0, True, ("Write the pod-eni annotation", "pod-eni 어노테이션 기록"),
     [("this post measures Pod creation → here", "이 글의 측정 구간: Pod 생성 → 여기")]),
    (6, "route", 3, 3, True, ("VPC CNI wires the Pod to the branch ENI", "VPC CNI가 Pod를 branch ENI에 연결"), []),
    (7, "plain", 1, 1, False, ("Keep the branch ENI 60 s (cooldown)", "branch ENI 60초 보관(cooldown)"),
     [("default 60 s, minimum 30 s (cooldown.go)", "기본 60초, 최소 30초(cooldown.go)"),
      ("still counts toward the 54 (trunk.go)", "보관 중에도 54개에 포함(trunk.go)")]),
    (8, "plain", 1, 2, False, ("DeleteNetworkInterface", None),
     [("after the cooldown (source code)", "cooldown 뒤 삭제(소스 코드)"),
      ("throttled on 63 nodes (this test)", "노드 63대 rollout에서 throttling(이번 테스트)")]),
]
SRC_LEGEND = [(True, ("EKS user guide, launch blog, EC2 docs", "EKS 사용 설명서, 발표 블로그, EC2 문서")),
              (False, ("controller source code or this test", "컨트롤러 소스 코드나 이번 테스트"))]
FIG1_LABEL = ("Figure 1. What happens when a Pod with a Pod security group is created and deleted: the VPC Resource "
              "Controller calls CreateNetworkInterface and CreateNetworkInterfacePermission, attaches the branch ENI to the "
              "node's trunk ENI and writes the pod-eni annotation, and the VPC CNI wires the Pod to the branch ENI. After "
              "the Pod is deleted, the branch ENI is kept 60 seconds and then deleted with DeleteNetworkInterface. "
              "CreateNetworkInterfacePermission per branch ENI, the cooldown and the deletion are not in the docs",
              "그림 1. Pod 보안 그룹이 붙은 Pod가 생성되고 삭제될 때 일어나는 일: VPC Resource Controller가 "
              "CreateNetworkInterface와 CreateNetworkInterfacePermission을 호출하고, branch ENI를 노드의 trunk ENI에 "
              "연결한 뒤 pod-eni 어노테이션을 기록합니다. 그다음 VPC CNI가 Pod를 branch ENI에 연결합니다. Pod가 삭제되면 "
              "branch ENI는 60초 보관된 뒤 DeleteNetworkInterface로 삭제됩니다. branch ENI마다 한 번씩 부르는 "
              "CreateNetworkInterfacePermission, cooldown, 삭제는 문서에 없습니다")


def src_tag(cx, y, documented):
    """Source badge: outlined 'Docs' or filled 'Not in docs'; baseline y."""
    return (rect(cx - 43, y - 14, 86, 20, "card2" if documented else "fill-acc", 10)
            + t(cx, y, *(DOC if documented else NODOC), 12, 700, "ink" if documented else "onb", "middle"))


def flow_arrow(n, kind, a, b, y):
    xa, xb = LANES[a][0], LANES[b][0]
    badge = "acc" if kind == "route" else "line"
    if a == b:  # on one lane: a short loop back to the lifeline
        return path(f"M{xa},{y - 7} L{xa + 26},{y - 7} L{xa + 26},{y + 7} L{xa + 3},{y + 7}", kind) + num(xa + 40, y, n, badge, 9)
    end = xb - 2 if xb > xa else xb + 2
    return path(f"M{xa},{y} L{end},{y}", kind) + num((xa + xb) // 2, y, n, badge, 9)


def flow_wide():
    s = ""
    for x, ic, l1, l2, _ in LANES:
        s += rect(x - 48, 12, 96, 78, "card", 8) + icon(ic, x - 14, 20, 28)
        s += t(x, 66, *l1, 12, 700, "ink", "middle") + t(x, 82, *l2, 12, 400 if ic == NODE else 700,
                                                         "muted" if ic == NODE else "ink", "middle")
    s += t(465, 56, "Source", "근거", 12, 700, "muted", "middle")
    s += t(520, 56, "What happens", "일어나는 일", 12, 700, "muted")
    y = 124
    rows = ""
    for n, kind, a, b, doc, action, notes in FLOW:
        if n == 7:
            rows += kit.line(12, y - 16, 808, y - 16) + t(520, y + 2, *DELETED, 12, 700, "muted")
            y += 28
        rows += flow_arrow(n, kind, a, b, y - 4) + src_tag(465, y, doc) + t(520, y, *action, 12, 700)
        for i, note in enumerate(notes):
            rows += t(520, y + 17 * (i + 1), *note, 12, 400, "muted")
        y += 17 * len(notes) + 30
    for x, *_ in LANES:
        s += kit.line(x, 90, x, y - 20)
    s += rows
    y += 2
    s += kit.line(12, y, 808, y)
    y += 24
    s += legend_line(12, y, "route", "Pod start (steps 1–6)", "Pod 시작(1~6단계)")
    s += legend_line(250, y, "plain", "After the Pod is deleted (steps 7–8)", "Pod 삭제 후(7~8단계)")
    y += 28
    for i, (doc, (en, ko)) in enumerate(SRC_LEGEND):
        x = 12 + i * 404
        s += src_tag(x + 43, y, doc) + t(x + 94, y, en, ko, 12, 400, "muted")
    y += 28
    for ic, en, ko, x in [(API, "Kubernetes API", "Kubernetes API", 12), (EKS, "Amazon EKS", "Amazon EKS", 160),
                          (EC2, "Amazon EC2", "Amazon EC2", 290), (NODE, "Kubernetes node", "Kubernetes 노드", 420)]:
        s += legend_icon(x, y, ic, en, ko, size=18)
    s += t(12, y + 26, *CREDIT, 12, 400, "muted")
    return svg(820, y + 36, s, *FIG1_LABEL, cls="bdk-wide")


def flow_narrow():
    s = ""
    y = 26
    for n, kind, a, b, doc, action, notes in FLOW:
        if n == 7:
            s += kit.line(12, y - 12, 348, y - 12) + t(12, y + 6, *DELETED, 12, 700, "muted")
            y += 30
        who_a, who_b = LANES[a][4], LANES[b][4]
        who = who_a if a == b else (f"{who_a[0]} → {who_b[0]}", f"{who_a[1] or who_a[0]} → {who_b[1] or who_b[0]}")
        s += num(22, y - 4, n, "acc" if kind == "route" else "line", 9) + t(38, y, *who, 12, 400, "muted")
        s += src_tag(305, y, doc)
        y += 19
        s += t(38, y, *action, 12, 700)
        for note in notes:
            y += 17
            s += t(38, y, *note, 12, 400, "muted")
        y += 30
    s += kit.line(12, y - 12, 348, y - 12)
    y += 10
    s += legend_line(12, y, "route", "Pod start (steps 1–6)", "Pod 시작(1~6단계)")
    s += legend_line(12, y + 22, "plain", "After the Pod is deleted (steps 7–8)", "Pod 삭제 후(7~8단계)")
    y += 50
    for doc, (en, ko) in SRC_LEGEND:
        s += src_tag(55, y, doc) + t(106, y, en, ko, 12, 400, "muted")
        y += 26
    for i, (ic, en, ko) in enumerate([(API, "Kubernetes API", "Kubernetes API"), (EKS, "Amazon EKS", "Amazon EKS"),
                                      (EC2, "Amazon EC2", "Amazon EC2"), (NODE, "Kubernetes node", "Kubernetes 노드")]):
        s += legend_icon(12 + (i % 2) * 176, y + (i // 2) * 24, ic, en, ko, size=18)
    y += 2 * 24 + 4
    s += credit_narrow(y)
    return svg(360, y + 26, s, *FIG1_LABEL, cls="bdk-narrow")


# ============================================================================ Figure 2, test setup
FIG2_LABEL = ("Figure 2. Test setup in the Seoul Region: the system node, the runner and the test nodes run in one private "
              "subnet in ap-northeast-2a, with a NAT gateway in the public subnet. The EKS cluster has a private API "
              "endpoint only. Karpenter on the system node launches the test nodes, and the runner watches the Pods and "
              "reads CloudTrail",
              "그림 2. 서울 리전의 테스트 구성: 시스템 노드, 러너, 테스트 노드는 모두 ap-northeast-2a의 프라이빗 서브넷 "
              "하나에 있고, NAT 게이트웨이는 퍼블릭 서브넷에 있습니다. EKS 클러스터의 API 엔드포인트는 private뿐입니다. "
              "시스템 노드의 Karpenter가 테스트 노드를 띄우고, 러너가 Pod를 감시하고 CloudTrail을 조회합니다")
TEST_NODES = ("10 × m6i.4xlarge or 63 × c6i.4xlarge", "m6i.4xlarge 10대 또는 c6i.4xlarge 63대")


def setup_wide():
    s = ""
    s += rect(12, 12, 388, 92, "card", 8) + icon(EKS, 22, 20, 28)
    s += t(58, 40, "EKS control plane", "EKS 컨트롤 플레인", 14, 700)
    s += t(58, 57, "private API endpoint only", "API 엔드포인트 private", 12, 400, "muted")
    s += t(24, 86, "VPC Resource Controller (cluster IAM role)", "VPC Resource Controller(클러스터 IAM 역할)", 12, 400)
    s += rect(420, 12, 388, 92, "card", 8) + icon(EC2, 430, 20, 28)
    s += t(466, 40, "Amazon EC2 API", None, 14, 700)
    s += t(466, 57, "request limits per account and Region (Table 1)", "계정·리전별 요청 제한(표 1)", 12, 400, "muted")
    s += t(432, 86, "AWS CloudTrail records the controller's calls", "AWS CloudTrail에 컨트롤러의 호출 기록", 12, 400)

    s += group("vpc", 12, 150, 796, 292, ("VPC", "VPC"), ("10.71.0.0/16", "10.71.0.0/16"), ssize=12)
    s += group("public", 24, 196, 206, 104, ("Public subnet", "퍼블릭 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += icon(NAT, 36, 246, 30) + t(74, 266, "NAT gateway", "NAT 게이트웨이", 12, 700)
    s += group("subnet", 24, 314, 206, 116, ("Private subnet", "프라이빗 서브넷"), ("ap-northeast-2c", "ap-northeast-2c"), ssize=12)
    s += t(36, 384, "no nodes in this test", "이번 테스트에서 노드 없음", 12, 400, "muted")
    s += group("subnet", 244, 196, 552, 234, ("Private subnet", "프라이빗 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += rect(256, 240, 256, 70, "card", 8) + icon(EC2, 264, 250, 28)
    s += t(300, 266, "Runner (t3.small)", "러너(t3.small)", 13, 700)
    s += t(300, 284, "watches Pods, reads CloudTrail", "Pod 감시, CloudTrail 조회", 12, 400, "muted")
    s += rect(524, 240, 260, 70, "card", 8) + icon(EC2, 532, 250, 28)
    s += t(568, 266, "System node (t3.large)", "시스템 노드(t3.large)", 13, 700)
    s += t(568, 284, "Karpenter", None, 12, 400, "muted")
    s += group("ec2", 256, 322, 528, 98, ("Test nodes, launched by Karpenter", "테스트 노드(Karpenter가 생성)"), TEST_NODES, ssize=12)
    s += icon(POD, 268, 370, 28) + icon(POD, 298, 370, 28) + icon(POD, 328, 370, 28)
    s += t(268, 412, "Pods (pause)", "Pod(pause)", 12, 400, "muted")
    s += rect(400, 364, 372, 48, "branch", 6) + icon(ENI, 408, 374, 28)
    s += t(444, 384, "Branch ENI per Pod, on the trunk ENI", "Pod마다 branch ENI(trunk ENI에 연결)", 12, 700)
    s += t(444, 401, "up to 54 per node (all 4xlarge types here)", "노드당 최대 54개(이번에 쓴 4xlarge 모두)", 12, 400, "muted")
    s += path("M440,240 L440,128 L360,128 L360,106", "plain") + t(448, 142, "watches Pods", "Pod 감시", 12, 400, "muted")
    s += path("M600,240 L600,106", "plain") + t(608, 142, "launches nodes", "노드 생성", 12, 400, "muted")

    s += kit.line(12, 458, 808, 458)
    s += legend_line(12, 482, "plain", "API call", "API 호출")
    for ic, en, ko, x in [(EKS, "Amazon EKS", "Amazon EKS", 160), (EC2, "Amazon EC2", "Amazon EC2", 290),
                          (NAT, "NAT gateway", "NAT 게이트웨이", 420), (ENI, "ENI", "ENI", 580), (POD, "Pod", "Pod", 660)]:
        s += legend_icon(x, 484, ic, en, ko, size=18)
    for ic, en, ko, x in [(VPC, "VPC", "VPC", 12), (PUB, "Public subnet", "퍼블릭 서브넷", 90),
                          (SUB, "Private subnet", "프라이빗 서브넷", 240), (EC2G, "EC2 instance", "EC2 인스턴스", 390)]:
        s += legend_icon(x, 510, ic, en, ko, size=18)
    s += t(12, 536, *CREDIT, 12, 400, "muted")
    return svg(820, 546, s, *FIG2_LABEL, cls="bdk-wide")


def setup_narrow():
    s = ""
    s += rect(12, 8, 336, 84, "card", 8) + icon(EKS, 22, 16, 28)
    s += t(58, 36, "EKS control plane", "EKS 컨트롤 플레인", 14, 700)
    s += t(58, 53, "private API endpoint only", "API 엔드포인트 private", 12, 400, "muted")
    s += t(24, 78, "VPC Resource Controller", None, 12, 400)
    s += rect(12, 102, 336, 84, "card", 8) + icon(EC2, 22, 110, 28)
    s += t(58, 130, "Amazon EC2 API", None, 14, 700)
    s += t(58, 147, "request limits (Table 1)", "계정·리전별 요청 제한(표 1)", 12, 400, "muted")
    s += t(24, 172, "CloudTrail records the controller's calls", "CloudTrail에 컨트롤러의 호출 기록", 12, 400)

    s += group("vpc", 12, 198, 336, 470, ("VPC", "VPC"), ("10.71.0.0/16", "10.71.0.0/16"), ssize=12)
    s += group("public", 24, 244, 312, 66, ("Public subnet", "퍼블릭 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += icon(NAT, 192, 262, 28) + t(226, 281, "NAT gateway", "NAT 게이트웨이", 12, 700)
    s += group("subnet", 24, 322, 312, 268, ("Private subnet", "프라이빗 서브넷"), ("ap-northeast-2a", "ap-northeast-2a"), ssize=12)
    s += rect(36, 366, 288, 52, "card", 8) + icon(EC2, 44, 378, 26)
    s += t(78, 388, "Runner (t3.small)", "러너(t3.small)", 13, 700)
    s += t(78, 405, "watches Pods, reads CloudTrail", "Pod 감시, CloudTrail 조회", 12, 400, "muted")
    s += rect(36, 426, 288, 52, "card", 8) + icon(EC2, 44, 438, 26)
    s += t(78, 448, "System node (t3.large)", "시스템 노드(t3.large)", 13, 700)
    s += t(78, 465, "Karpenter launches the test nodes", "Karpenter가 테스트 노드 생성", 12, 400, "muted")
    s += group("ec2", 36, 486, 288, 94, ("Test nodes", "테스트 노드"), TEST_NODES, ssize=12)
    s += t(48, 548, "Branch ENI per Pod, on the trunk ENI,", "Pod마다 branch ENI(trunk ENI에 연결),", 12, 400)
    s += t(48, 565, "up to 54 per node", "노드당 최대 54개", 12, 400)
    s += group("subnet", 24, 602, 312, 54, ("Private subnet", "프라이빗 서브넷"),
               ("ap-northeast-2c · no nodes", "ap-northeast-2c · 노드 없음"), ssize=12)

    y = 694
    items = [(EKS, "Amazon EKS", "Amazon EKS"), (EC2, "Amazon EC2", "Amazon EC2"), (NAT, "NAT gateway", "NAT 게이트웨이"),
             (ENI, "ENI", "ENI"), (VPC, "VPC", "VPC"), (PUB, "Public subnet", "퍼블릭 서브넷"),
             (SUB, "Private subnet", "프라이빗 서브넷"), (EC2G, "EC2 instance", "EC2 인스턴스")]
    for i, (ic, en, ko) in enumerate(items):
        s += legend_icon(12 + (i % 2) * 176, y + (i // 2) * 24, ic, en, ko, size=18)
    y += 4 * 24 + 4
    s += credit_narrow(y)
    return svg(360, y + 26, s, *FIG2_LABEL, cls="bdk-narrow")


# ============================================================================ Figures 3 and 5, charts
# Data copied from the masked results so the figures build without them (create_to_eni_api_s in pods.csv,
# total in branch-enis.csv; times relative to the run start in summary.txt).
# Figure 3: Pods per wait in whole seconds, 500 Pods at once on 10 nodes, first run.
WAIT_DEFAULT = {  # results-masked/scale-500-r1
    1: 32, 2: 28, 3: 19, 4: 13, 5: 7, 6: 5, 7: 6, 8: 10, 9: 7, 10: 7, 11: 7, 12: 8, 13: 10, 14: 10, 15: 4, 16: 5,
    17: 5, 18: 7, 19: 11, 20: 4, 21: 6, 22: 3, 23: 9, 24: 4, 25: 6, 26: 11, 27: 11, 28: 16, 29: 19, 30: 10, 31: 3,
    32: 3, 33: 3, 35: 1, 37: 1, 38: 1, 39: 1, 40: 2, 41: 12, 42: 21, 43: 6, 44: 4, 45: 4, 46: 3, 49: 1, 50: 6, 51: 4,
    52: 7, 53: 7, 54: 7, 55: 3, 56: 5, 57: 1, 58: 7, 59: 5, 60: 6, 61: 5, 62: 6, 63: 5, 64: 6, 65: 5, 66: 6, 67: 2,
    68: 3, 69: 2, 70: 1, 71: 2, 72: 4, 74: 1, 75: 1, 77: 1, 80: 1, 1625: 2, 1626: 4, 1627: 3, 1628: 1, 1629: 5,
    1632: 2, 1633: 2, 1636: 1, 1639: 2, 1641: 1, 1645: 2}
WAIT_RAISED = {  # results-raised-limits-masked/scale-500-r1
    1: 28, 2: 36, 3: 29, 4: 30, 5: 32, 6: 30, 7: 29, 8: 31, 9: 31, 10: 30, 11: 28, 12: 31, 13: 30, 14: 31, 15: 27,
    16: 15, 17: 15, 18: 8, 19: 4, 20: 2, 21: 1, 22: 1, 23: 1}
# Figure 5: branch ENIs in the VPC every 10 s during the rollout restart of 500 Pods, raised limits, as
# (seconds after the restart, new Pods that had their branch ENI, all branch ENIs). All ENIs from branch-enis.csv;
# new Pods = rows of pods.csv whose eni_seen (the runner saw the annotation) is at or before the sample.
ENIS_10 = [  # results-raised-limits-rollout-masked/rollout-500, 10 nodes
    (-3.0, 0, 500), (7.0, 7, 529), (17.0, 62, 562), (27.0, 62, 562), (37.0, 62, 562), (47.0, 62, 562),
    (57.0, 62, 562), (67.0, 62, 540), (77.0, 117, 555), (87.0, 179, 554), (97.0, 182, 535), (107.0, 182, 508),
    (117.0, 182, 495), (127.0, 182, 495), (137.0, 225, 541), (147.0, 256, 530), (157.0, 265, 513), (167.0, 265, 484),
    (177.0, 265, 459), (187.0, 265, 458), (197.0, 317, 519), (207.0, 389, 561), (217.0, 405, 535), (227.0, 405, 528),
    (237.0, 405, 518), (247.0, 405, 515), (257.0, 415, 526), (267.0, 447, 537), (277.0, 464, 485), (287.0, 464, 469),
    (297.0, 464, 464), (307.0, 464, 464), (317.0, 464, 466), (327.0, 497, 499), (335.5, 500, 500)]
ENIS_63 = [  # results-63-nodes-masked/rollout-500, 63 nodes
    (-3.0, 0, 500), (7.0, 7, 528), (17.0, 141, 666), (27.0, 246, 753), (37.0, 340, 871), (47.0, 433, 951),
    (57.0, 498, 1001), (67.0, 500, 986), (77.0, 500, 965), (87.0, 500, 902), (97.0, 500, 788), (107.0, 500, 736),
    (117.0, 500, 691), (127.0, 500, 636), (137.0, 500, 583), (147.0, 500, 538), (157.0, 500, 503), (167.0, 500, 500),
    (170.8, 500, 500)]
ENI_PANELS = [
    dict(title=("10 nodes, 50 Pods per node", "노드 10대, 노드당 Pod 50개"), pts=ENIS_10, peak=(17, 562), back=333.5,
         peak_note=("peak 562: 62 new + 500 other", "최대 562개: 새 Pod 62 + 그 밖 500"),
         back_note=("500 at 333.5 s", "333.5초에 500개"),
         steps_note=("new Pods' ENIs: 62 → 182 → 265 → 405 → 464 → 500",
                     "새 Pod의 ENI: 62 → 182 → 265 → 405 → 464 → 500")),
    dict(title=("63 nodes, 7 to 8 Pods per node", "노드 63대, 노드당 Pod 7~8개"), pts=ENIS_63, peak=(57, 1001), back=168.8,
         peak_note=("peak 1001: 498 new + 503 other", "최대 1001개: 새 Pod 498 + 그 밖 503"),
         back_note=("500 at 168.8 s", "168.8초에 500개"), steps_note=None),
]

FIG3_LABEL = ("Figure 3. Share of Pods that had a branch ENI, by seconds since Pod creation on a log axis, for 500 Pods "
              "started at once on 10 nodes. With the default limits 475 Pods (95%) had one within 80 seconds and the "
              "other 25 waited 1625 to 1645 seconds. With the raised limits all 500 had one within 23 seconds",
              "그림 3. 노드 10대에 Pod 500개를 한 번에 띄웠을 때, Pod 생성부터 경과 시간(로그 축)별로 branch ENI를 받은 "
              "Pod 비율. 기본 제한에서는 475개(95%)가 80초 안에 받았고 나머지 25개는 1625~1645초를 기다렸습니다. 제한을 "
              "올린 뒤에는 500개 모두 23초 안에 받았습니다")
FIG5_LABEL = ("Figure 5. Branch ENIs in the VPC during the rollout restart of 500 Pods with the raised limits, every "
              "10 seconds, split into the new Pods' ENIs and all others. On 10 nodes the new Pods had 62 for about a "
              "minute and then got the rest in steps; the total peaked at 562 and was back to 500 after 333.5 seconds. "
              "On 63 nodes 498 new Pods had theirs within 57 seconds while the old ENIs were still there, so the total "
              "peaked at 1001 and was back to 500 after 168.8 seconds",
              "그림 5. 제한을 올린 뒤 Pod 500개 rollout restart 중 VPC의 branch ENI 수를 새 Pod의 것과 그 밖의 것으로 "
              "나눈 그래프(10초 간격). 노드 10대에서는 새 Pod가 약 1분 동안 62개만 받았고 나머지는 계단식으로 받았습니다. "
              "전체는 최대 562개였고 333.5초 뒤에 500개로 돌아왔습니다. 노드 63대에서는 이전 ENI가 남아 있는 동안 새 Pod "
              "498개가 57초 안에 받아 전체가 1001개까지 늘었고, 168.8초 뒤에 500개로 돌아왔습니다")


def series_key(x, y, cls, en, ko):
    """Legend sample for a chart series: a 2 px line with a dot."""
    return (path(f"M{x},{y - 4} L{x + 28},{y - 4}", "plain", "none").replace("k-p-plain", f"k-p-{cls}")
            + f'<circle cx="{x + 14}" cy="{y - 4}" r="4" class="k-fill-{cls}"/>' + t(x + 36, y, en, ko, 12, 400, "ink"))


def dot(x, y, cls):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="k-fill-{cls}"/>'


def cdf_path(counts, X, Y):
    total = sum(counts.values())
    first = min(counts)
    d = f"M{X(first):.1f},{Y(0):.1f}"
    acc = 0
    for sec in sorted(counts):
        acc += counts[sec]
        d += f" H{X(sec):.1f} V{Y(100 * acc / total):.1f}"
    return d


def wait_chart(w, x0, x1, y0, y1, xticks, narrow):
    span = math.log10(2000)
    X = lambda v: x0 + math.log10(v) / span * (x1 - x0)
    Y = lambda p: y1 - p / 100 * (y1 - y0)
    s = ""
    if narrow:
        s += series_key(12, 18, "s2", "Default limits", "기본 제한") + series_key(12, 40, "s1", "Raised limits", "제한 상향 후")
    else:
        s += series_key(12, 20, "s2", "Default limits", "기본 제한") + series_key(180, 20, "s1", "Raised limits", "제한 상향 후")
    for p in (0, 25, 50, 75, 100):
        s += kit.line(x0, Y(p), x1, Y(p)) + t(x0 - 6, Y(p) + 4, f"{p}%", None, 12, 400, "muted", "end")
    for v in xticks:
        s += kit.line(X(v), y0, X(v), y1) + t(X(v), y1 + 18, f"{v}", None, 12, 400, "muted", "middle")
    s += t(x0 + (x1 - x0) / 2, y1 + 38, "seconds from Pod creation to its branch ENI (log axis)",
           "Pod 생성부터 branch ENI까지(초, 로그 축)", 12, 400, "muted", "middle")
    s += path(cdf_path(WAIT_DEFAULT, X, Y), "plain", "none").replace("k-p-plain", "k-p-s2")
    s += path(cdf_path(WAIT_RAISED, X, Y), "plain", "none").replace("k-p-plain", "k-p-s1")
    s += dot(X(23), Y(100), "s1") + dot(X(80), Y(95), "s2") + dot(X(1645), Y(100), "s2")
    notes = [(("all by 23 s", "모두 23초 안"), "s1"), (("475 Pods (95%) by 80 s", "475개(95%)는 80초 안"), "s2"),
             (("last at 1645 s", "마지막 1645초"), "s2")]
    h = y1 + 50
    if narrow:  # no room in the plot: the three marked points become a list under it
        for i, ((en, ko), cls) in enumerate(notes):
            y = y1 + 64 + i * 20
            s += dot(18, y - 4, cls) + t(30, y, en, ko, 12, 400, "ink")
        h = y1 + 64 + 3 * 20
    else:
        s += t(X(23) + 8, Y(100) + 16, *notes[0][0], 12, 700, "ink")
        s += t(X(80) + 8, Y(95) + 18, *notes[1][0], 12, 400, "ink")
        s += t(X(1645) - 8, Y(95) + 18, *notes[2][0], 12, 700, "ink", "end")
    return svg(w, h, s, *FIG3_LABEL, cls="bdk-narrow" if narrow else "bdk-wide")


def band(pts, X, Y, lower, upper, cls):
    """Filled band between two columns of (t, new, total) samples."""
    top = [f"{X(r[0]):.1f},{Y(upper(r)):.1f}" for r in pts]
    bottom = [f"{X(r[0]):.1f},{Y(lower(r)):.1f}" for r in reversed(pts)]
    return f'<path d="M{" L".join(top + bottom)} Z" class="k-area-{cls}"/>'


def eni_chart(w, x0, x1, ph, xticks, narrow):
    X = lambda v: x0 + max(v, 0) / 340 * (x1 - x0)
    keys = [(12, 18), (12, 40), (12, 62)] if narrow else [(12, 20), (250, 20), (580, 20)]
    s = series_key(*keys[0], "s1", "branch ENIs of the new Pods", "새 Pod의 branch ENI")
    s += series_key(*keys[1], "s2", "all other branch ENIs (old Pods, in cooldown, etc.)",
                    "그 밖의 branch ENI(이전 Pod, cooldown 중 등)")
    kx, ky = keys[2]
    s += path(f"M{kx},{ky - 4} L{kx + 28},{ky - 4}", "plain", "none") + t(kx + 36, ky, "Pod count (500)", "Pod 수(500개)",
                                                                          12, 400, "ink")
    y0 = 98 if narrow else 64
    for p in ENI_PANELS:
        y1 = y0 + ph
        Y = lambda n, y1=y1: y1 - n / 1200 * ph
        s += t(x0, y0 - 12, *p["title"], 13, 700, "ink")
        for n in (0, 500, 1000):
            s += kit.line(x0, Y(n), x1, Y(n)) + t(x0 - 6, Y(n) + 4, f"{n}", None, 12, 400, "muted", "end")
        for v in xticks:
            s += kit.line(X(v), y0, X(v), y1) + t(X(v), y1 + 18, f"{v}", None, 12, 400, "muted", "middle")
        s += band(p["pts"], X, Y, lambda r: 0, lambda r: r[1], "s1") + band(p["pts"], X, Y, lambda r: r[1], lambda r: r[2], "s2")
        s += path(f"M{x0},{Y(500):.1f} L{x1},{Y(500):.1f}", "plain", "none")
        (pt, pn), back = p["peak"], p["back"]
        s += dot(X(pt), Y(pn), "s2") + dot(X(back), Y(500), "s1")
        notes = [(p["peak_note"], "s2", 700), (p["back_note"], "s1", 700)]
        if p["steps_note"]:
            notes.append((p["steps_note"], "s1", 400))
        if narrow:  # no room in the plot: the marked points become a list under it
            for i, (note, cls, weight) in enumerate(notes):
                y = y1 + 40 + i * 20
                s += dot(18, y - 4, cls) + t(30, y, *note, 12, weight, "ink")
            y0 = y1 + 40 + len(notes) * 20 + 30
        else:
            s += t(X(pt) + 10, Y(pn) - 10, *p["peak_note"], 12, 700, "ink")
            if X(back) > (x0 + x1) / 2:
                s += t(X(back) - 8, Y(500) - 16, *p["back_note"], 12, 700, "ink", "end")
            else:
                s += t(X(back) + 10, Y(500) - 10, *p["back_note"], 12, 700, "ink")
            if p["steps_note"]:
                s += t(x0 + 8, Y(860), *p["steps_note"], 12, 400, "ink")
            y0 = y1 + 66
    yb = y0 - (30 if narrow else 66)
    s += t(x0 + (x1 - x0) / 2, yb + (0 if narrow else 38), "seconds after the rollout restart",
           "rollout restart 후 경과 시간(초)", 12, 400, "muted", "middle")
    return svg(w, yb + (14 if narrow else 50), s, *FIG5_LABEL, cls="bdk-narrow" if narrow else "bdk-wide")


def wait_wide():
    return wait_chart(820, 64, 790, 52, 300, [1, 10, 60, 180, 600, 1800], False)


def wait_narrow():
    return wait_chart(360, 48, 344, 72, 290, [1, 10, 60, 600], True)


def eni_wide():
    return eni_chart(820, 64, 790, 170, [0, 60, 120, 180, 240, 300], False)


def eni_narrow():
    return eni_chart(360, 44, 344, 150, [0, 60, 120, 180, 240, 300], True)


# ============================================================================ Figure 4, rollout restart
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
FIG4_LABEL = ("Figure 4. Why a rollout restart of 500 Pods on 10 nodes waited and the same rollout on 63 nodes did not. "
              "With 50 Pods per node and a 25% surge a node needs about 63 branch ENIs but holds at most 54, and a "
              "replaced Pod's branch ENI is kept 60 seconds, so new Pods got branch ENIs in waves about 60 seconds apart "
              "and the rollout took 334.3 s, or 332.1 s with raised limits. With 7 to 8 Pods per node on 63 nodes the "
              "rollout took 61.8 s, and DeleteNetworkInterface was throttled 491 of 993 times",
              "그림 4. 노드 10대에서 Pod 500개 rollout restart는 기다렸고, 노드 63대에서는 기다리지 않은 이유. 노드당 "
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


def rollout_wide():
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
    return svg(820, 474, s, *FIG4_LABEL, cls="bdk-wide")


def rollout_narrow():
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
    return svg(360, y + 166, s, *FIG4_LABEL, cls="bdk-narrow")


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
        written[f"fig1.{lang}.html"] = resp(flow_wide(), flow_narrow())
        written[f"fig2.{lang}.html"] = resp(setup_wide(), setup_narrow())
        written[f"fig3.{lang}.html"] = resp(wait_wide(), wait_narrow())
        written[f"fig4.{lang}.html"] = resp(rollout_wide(), rollout_narrow())
        written[f"fig5.{lang}.html"] = resp(eni_wide(), eni_narrow())
    kit.set_lang(None)
    css, sprite = kit.css(), kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for n in [f"fig{i}.{lang}" for i in range(1, 6) for lang in ("en", "ko")]:
        rep = inject(rep, n, written[f"{n}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")


if __name__ == "__main__":
    main()
