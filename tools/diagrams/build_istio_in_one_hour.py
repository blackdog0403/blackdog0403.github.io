"""Builds every figure of the post "Understanding Istio in One Hour" and puts them into the report.

    python3 tools/diagrams/build_istio_in_one_hour.py

Copies the kit block and the twelve figures into assets/reports/istio-in-one-hour.html between the
<!-- bdk:NAME --> ... <!-- /bdk:NAME --> markers, and keeps a copy of those blocks in
tools/diagrams/out/istio-in-one-hour/ (not published; tools/ is excluded from the site):
    kit.html                kit <style> and sprite (icons, arrowheads), once per page
    figN.en.html / .ko      Figure N (wide + phone layout), one per language block
Each figure function returns (height, body, (caption EN, caption KO)); the report's p.cap captions use
the same caption text. Numbering follows the order of appearance in the post.
"""
import re
from pathlib import Path

import kit
from kit import icon, legend_icon, legend_line, lines, mark, num, path, rect, svg, t, tag  # noqa: F401

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "assets/reports/istio-in-one-hour.html"
FRAGS = Path(__file__).resolve().parent / "out" / "istio-in-one-hour"  # build fragments, not published
W = 820

POD, SVC, DEP, CRD, NS, SEC = "k8s-pod.svg", "k8s-svc.svg", "k8s-deploy.svg", "k8s-crd.svg", "k8s-ns.svg", "k8s-secret.svg"
EC2, EKS, ECS = "Arch_Amazon-EC2_48.svg", "Arch_Amazon-Elastic-Kubernetes-Service_48.svg", "Arch_Amazon-Elastic-Container-Service_48.svg"
ELB, CF, NLB = "Arch_Elastic-Load-Balancing_48.svg", "Arch_Amazon-CloudFront_48.svg", "Res_Elastic-Load-Balancing_Network-Load-Balancer_48.svg"
ACCT = "AWS-Account_32.svg"

CREDIT_K8S = ("Icons: Kubernetes icons, CC BY 4.0", "아이콘: Kubernetes 아이콘(CC BY 4.0)")
CREDIT_ALL = ("Icons: AWS Architecture Icons; Kubernetes icons, CC BY 4.0", "아이콘: AWS Architecture Icons, Kubernetes 아이콘(CC BY 4.0)")
WARN = []


def tw(s, size):
    """Rough rendered width: Hangul ~1 em, Latin ~0.56 em."""
    return sum(size * (0.98 if ord(c) > 0x1100 else 0.62 if c.isupper() else 0.55) for c in s)


def L():
    return kit.CUR["lang"] or "en"


def pick(en, ko):
    return ko if L() == "ko" else en


def fit(x, w, s, size, where):
    if tw(s, size) > w:
        WARN.append(f"{where}: '{s}' ~{tw(s, size):.0f} > {w}")


def txt(x, y, en, ko, size=13, weight=400, cls="ink", anchor="start", maxw=None, where=""):
    if maxw:
        fit(x, maxw, pick(en, ko), size, where or en)
    return t(x, y, en, ko, size, weight, cls, anchor)


def card(x, y, w, h, title, rows=(), ic=None, cls="card", isz=30, tsize=14, step=18, tcls="ink"):
    """Card with optional icon top-left, a bold title and muted/ink rows. rows: (en, ko[, cls, size, weight])."""
    s = rect(x, y, w, h, cls, 8)
    tx = x + (isz + 18 if ic else 14)
    if ic:
        s += icon(ic, x + 10, y + 10, isz)
    s += txt(tx, y + 26, *title, tsize, 700, tcls, maxw=x + w - tx - 8, where="card title")
    yy = y + 26 + step + 2
    for r in rows:
        en, ko = r[0], r[1]
        c = r[2] if len(r) > 2 else "muted"
        sz = r[3] if len(r) > 3 else 12.5
        wt = r[4] if len(r) > 4 else 400
        s += txt(tx, yy, en, ko, sz, wt, c, maxw=x + w - tx - 8, where="card row")
        yy += step
    return s


def chip(x, y, w, en, ko, cls="card2", size=12.5, weight=600, tcls="ink", h=26, anchor="middle"):
    s = rect(x, y, w, h, cls, 6)
    tx = x + w / 2 if anchor == "middle" else x + 10
    return s + txt(tx, y + h / 2 + size * 0.36, en, ko, size, weight, tcls, anchor, maxw=w - 12, where="chip")


def label_bg(x, y, en, ko, size=12, cls="muted", anchor="middle", weight=400):
    """Text with a page-coloured backing so it stays readable over lines."""
    s_ = pick(en, ko)
    wdt = tw(s_, size) + 10
    x0 = x - wdt / 2 if anchor == "middle" else x - 5
    return (f'<rect x="{x0:.1f}" y="{y - size}" width="{wdt:.1f}" height="{size + 6}" rx="3" class="k-lbl"/>'
            + t(x, y, en, ko, size, weight, cls, anchor))


def legend(y, items, credit=CREDIT_K8S, x0=16, width=W):
    """items: ("icon", file, en, ko) | ("line", kind, en, ko). Wraps to a new row when full."""
    s, x = "", x0
    for it in items:
        en, ko = it[2], it[3]
        wdt = (26 if it[0] == "icon" else 58 if it[1] in ("ok", "deny") else 38) + tw(pick(en, ko), 12) * 0.92 + 20
        if x + wdt > width - 8:
            x, y = x0, y + 24
        s += legend_icon(x, y, it[1], en, ko) if it[0] == "icon" else legend_line(x, y, it[1], en, ko)
        x += wdt
    s += t(x0, y + 24, *credit, 12, 400, "muted")
    return s, y + 34


def head(x, y, en, ko, size=15):
    return t(x, y, en, ko, size, 700, "ink")


# ============================================================================ Figure 1
def fig_arch():
    """Classic Istio architecture: istiod above, sidecars and gateways below, traffic in and out."""
    s = chip(16, 260, 110, "Client", "클라이언트", "card", 12.5, 600, h=36) + txt(16, 314, "outside the mesh", "메시 밖", 12, 400, "muted")
    s += chip(704, 260, 100, "External", "외부 서비스", "card", 12.5, 600, h=36) + txt(704, 314, "outside the mesh", "메시 밖", 12, 400, "muted")
    s += rect(140, 14, 550, 384, "ghost", 10) + txt(154, 38, "Service mesh", "서비스 메시", 14, 700)
    s += rect(156, 52, 518, 70, "branch", 8) + txt(170, 76, "Control plane", "컨트롤 플레인", 12.5, 600, "muted")
    s += txt(170, 102, "istiod", "istiod", 17, 700) + txt(232, 102, "service discovery · config (xDS) · certificates (CA)",
                                                      "서비스 디스커버리 · 설정(xDS) · 인증서(CA)", 12.5, 600, maxw=430)
    s += rect(156, 160, 518, 220, "card", 8) + txt(559, 184, "Data plane", "데이터 플레인", 12.5, 600, "muted", "middle")
    for x, w, en, ko in ((168, 90, ("Ingress", "gateway"), ("인그레스", "게이트웨이")), (580, 84, ("Egress", "gateway"), ("이그레스", "게이트웨이"))):
        s += rect(x, 200, w, 100, "card2", 8) + txt(x + 10, 222, en[0], ko[0], 12.5, 700) + txt(x + 10, 240, en[1], ko[1], 12.5, 700)
        s += chip(x + 10, 266, w - 20, "Envoy", "Envoy", "pill", 12, 600, h=24)
    for x, en, ko in ((272, "Service A", "서비스 A"), (426, "Service B", "서비스 B")):
        s += rect(x, 196, 140, 104, "card2", 8) + icon(POD, x + 8, 202, 24) + txt(x + 38, 220, en, ko, 13, 700)
        s += chip(x + 12, 236, 116, "app", "앱", "card", 12, 600, h=24)
        s += chip(x + 12, 266, 116, "Envoy (sidecar)", "Envoy(사이드카)", "pill", 12, 600, h=24)
    s += path("M126,278 L166,278", "ok") + path("M258,278 L282,278", "ok") + path("M400,278 L436,278", "ok")
    s += path("M554,278 L590,278", "ok") + path("M664,278 L702,278", "ok")
    for x in (213, 342, 496, 622):
        s += path(f"M{x},122 L{x},{196 if x in (342, 496) else 198}", "route")
    s += label_bg(419, 146, "config (xDS) + certificates to every Envoy", "모든 Envoy에 설정(xDS)과 인증서", 12, "acc", weight=600)
    s += txt(213, 326, "ingress traffic", "들어오는 트래픽", 12, 600, "ok", "middle")
    s += txt(419, 326, "mesh traffic (mTLS)", "메시 안 트래픽(mTLS)", 12, 600, "ok", "middle")
    s += txt(622, 326, "egress traffic", "나가는 트래픽", 12, 600, "ok", "middle")
    s += txt(170, 362, "Every request passes through an Envoy; istiod only configures them.", "요청은 모두 Envoy를 지나고, istiod는 설정만 내려줌", 12, 400, "muted", maxw=490)
    s += txt(16, 424, "Sidecar mode. In ambient mode a per-node ztunnel (plus an optional waypoint) takes the sidecar's place.",
             "사이드카 모드 기준. ambient 모드에서는 노드별 ztunnel(필요하면 waypoint)이 사이드카 자리를 맡음", 12, 400, "muted", maxw=790)
    lg, h = legend(452, [("line", "ok", "request traffic", "요청 트래픽"), ("line", "route", "config and certificates", "설정·인증서"),
                         ("icon", POD, "Pod", "Pod")])
    return h, s + lg, ("Istio architecture: istiod is the control plane; Envoy sidecars and gateways form the data plane that every request passes through",
                       "Istio 아키텍처: istiod가 컨트롤 플레인이고, 사이드카와 게이트웨이의 Envoy가 모든 요청이 지나는 데이터 플레인")


# ============================================================================ Figure: control plane / data plane flow
def fig1():
    """Control plane vs data plane: components and how config flows."""
    s = head(16, 26, "What you do", "사용자가 하는 일") + head(270, 26, "Control plane", "컨트롤 플레인") + head(540, 26, "Data plane", "데이터 플레인")
    s += rect(16, 40, 220, 196, "card2", 8) + icon(CRD, 26, 50, 28) + txt(62, 70, "Istio resources", "Istio 리소스", 14, 700, maxw=170)
    for i, n in enumerate(["Gateway", "VirtualService", "DestinationRule", "PeerAuthentication"]):
        s += chip(30, 90 + i * 34, 192, n, n, "card", 12.5, 600, h=26)
    s += path("M126,236 L126,266", "plain") + tag(150, 252, "1", "acc", 20, 12) + txt(166, 256, "kubectl apply", "kubectl apply", 12, 600, "muted")
    s += card(16, 268, 220, 72, ("Kubernetes API", "Kubernetes API"), [("stores CRDs, Services, Pods", "CRD, Service, Pod 저장")], tsize=13.5)
    s += rect(270, 40, 240, 300, "branch", 8)
    s += txt(286, 68, "istiod", "istiod", 17, 700) + txt(346, 68, "one binary", "바이너리 하나", 12, 400, "muted")
    s += txt(286, 90, "Pilot + Galley + Citadel + injector,", "Pilot + Galley + Citadel + 주입기를", 12, 400, "muted", maxw=215)
    s += txt(286, 106, "merged in Istio 1.5", "Istio 1.5에서 하나로 합침", 12, 400, "muted", maxw=215)
    for i, (en, ko) in enumerate([("Service discovery", "서비스 디스커버리"), ("Rules → Envoy config", "규칙 → Envoy 설정 변환"),
                                  ("CA: signs mTLS certs", "CA: mTLS 인증서 서명"), ("Sidecar injection webhook", "사이드카 주입 webhook")]):
        s += f'<circle cx="296" cy="{138 + i * 34}" r="4" class="k-fill-acc"/>' + txt(308, 143 + i * 34, en, ko, 12.5, 600, maxw=195)
    s += tag(296, 296, "3", "acc", 20, 12) + txt(312, 300, "serves config over xDS", "xDS로 설정 전달", 12.5, 700, "acc")
    s += txt(286, 318, "gRPC :15012, plus certificates", "gRPC :15012, 인증서도 함께", 12, 400, "muted", maxw=215)
    s += path("M236,304 L268,304", "plain") + tag(252, 284, "2", "acc", 20, 12)
    s += rect(540, 40, 264, 300, "card2", 8)
    s += card(554, 52, 236, 58, ("Ingress gateway", "인그레스 게이트웨이"), [("standalone Envoy at the edge", "메시 경계의 독립 Envoy")], tsize=13.5, step=17)
    for j, (pn, py) in enumerate((("Pod A", 130), ("Pod B", 226))):
        s += rect(554, py, 236, 80, "card", 8) + icon(POD, 562, py + 6, 24) + txt(592, py + 24, pn, pn, 13.5, 700)
        s += chip(566, py + 40, 140, "istio-proxy", "istio-proxy", "branch", 12, 600, h=28)
        s += chip(714, py + 40, 64, "app", "앱", "card2", 12, 600, h=28)
    s += txt(566, 330, "istio-proxy = Istio agent + Envoy", "istio-proxy = Istio agent + Envoy", 12, 600, maxw=230)
    s += path("M510,190 L526,190 L526,81 L552,81", "route") + path("M526,190 L526,184 L564,184", "route") + path("M526,190 L526,280 L564,280", "route")
    s += path("M672,110 L672,128", "ok") + path("M760,210 L760,224", "ok")
    s += tag(26, 364, "4", "acc", 20, 12) + txt(42, 368, "Requests travel only between Envoys; istiod is not on the request path (inferred).",
             "요청은 Envoy끼리만 오가고, istiod는 요청 경로에 없음(추론).", 12.5, 600, maxw=770)
    s += txt(16, 388, "1 apply → 2 istiod watches the Kubernetes API → 3 xDS to every Envoy → 4 requests",
             "1 적용 → 2 istiod가 Kubernetes API 감시 → 3 모든 Envoy에 xDS → 4 요청", 12, 400, "muted", maxw=790)
    lg, h = legend(416, [("line", "plain", "you apply / istiod watches", "사용자 적용 / istiod 감시"), ("line", "route", "xDS config and certificates", "xDS 설정·인증서"),
                         ("line", "ok", "request", "요청"), ("icon", POD, "Pod", "Pod"), ("icon", CRD, "Custom resource", "커스텀 리소스")])
    return h, s + lg, ("Istio's control plane (istiod) and data plane (Envoy in gateways and in each Pod's istio-proxy), and how config flows",
                       "Istio의 컨트롤 플레인(istiod)과 데이터 플레인(게이트웨이와 Pod마다 있는 istio-proxy 안의 Envoy), 그리고 설정이 흐르는 순서")


# ============================================================================ Figure 2
def fig2():
    """Envoy config: listener -> route -> cluster -> endpoint, and which xDS delivers each."""
    s = rect(16, 14, 788, 46, "card2", 8)
    s += txt(30, 42, "Config source: an xDS server over gRPC (istiod, Envoy Gateway) or files Envoy watches",
             "설정 출처: gRPC xDS 서버(istiod, Envoy Gateway) 또는 Envoy가 감시하는 파일", 13, 600, maxw=770)
    s += txt(16, 92, "One request through one Envoy, left to right", "Envoy 하나를 지나는 요청 하나(왼쪽 → 오른쪽)", 13, 700)
    xs, w, y, h = [16, 216, 416, 616], 188, 112, 220
    titles = [("Listener", "Listener"), ("Route", "Route"), ("Cluster", "Cluster"), ("Endpoints", "Endpoint")]
    xds = ["LDS", "RDS", "CDS", "EDS"]
    for x, ti, xd in zip(xs, titles, xds):
        s += rect(x, y, w, h, "card", 8) + txt(x + 14, y + 30, *ti, 15, 700)
        s += tag(x + w - 34, y + 24, xd, "acc", 22, 12.5)
    x = xs[0]
    s += txt(x + 14, y + 54, ":443 HTTPS", ":443 HTTPS", 13, 600)
    s += txt(x + 14, y + 74, "filter chain, in order", "필터 체인, 순서대로", 12, 400, "muted")
    for i, (en, ko) in enumerate([("http_connection_manager", "http_connection_manager"), ("local_ratelimit", "local_ratelimit"), ("router (last)", "router (마지막)")]):
        s += chip(x + 14, y + 86 + i * 34, w - 28, en, ko, "card2", 12, 600)
        if i:
            s += path(f"M{x + w / 2},{y + 86 + i * 34 - 8} L{x + w / 2},{y + 86 + i * 34}", "plain", "none")
    x = xs[1]
    s += lines(x + 14, y + 56, [("host api.example.com", "host api.example.com", 12.5, 600, "ink"),
                                ("match /orders", "/orders 매칭", 12.5, 400, "muted")], 20)
    s += chip(x + 14, y + 104, w - 28, "order-stable  95%", "order-stable  95%", "card2", 12.5)
    s += chip(x + 14, y + 138, w - 28, "order-canary   5%", "order-canary   5%", "card2", 12.5)
    s += txt(x + 14, y + 190, "rewrite, headers, retries", "경로 재작성, 헤더, 재시도", 12, 400, "muted", maxw=w - 20)
    x = xs[2]
    s += chip(x + 14, y + 48, w - 28, "order-stable", "order-stable", "card2", 12.5)
    s += chip(x + 14, y + 82, w - 28, "order-canary", "order-canary", "card2", 12.5)
    s += lines(x + 14, y + 136, [("ROUND_ROBIN", "ROUND_ROBIN", 12.5, 600, "ink"), ("upstream TLS", "업스트림 TLS", 12, 400, "muted"),
                                 ("connection pool,", "연결 풀,", 12, 400, "muted"), ("circuit breaking", "회로 차단", 12, 400, "muted")], 18)
    x = xs[3]
    for i, ip in enumerate(["10.0.1.11:8080", "10.0.1.12:8080", "10.0.2.31:8080"]):
        s += chip(x + 14, y + 48 + i * 34, w - 28, ip, ip, "card2", 12.5, 500)
    s += lines(x + 14, y + 172, [("real Pod / task / VM IPs", "실제 Pod·태스크·VM IP", 12, 400, "muted"),
                                 ("STATIC · STRICT_DNS · EDS", "STATIC · STRICT_DNS · EDS", 12, 600, "ink")], 18)
    for a in range(3):
        x1 = xs[a] + w
        s += path(f"M{x1},{y + 110} L{xs[a + 1] - 2},{y + 110}", "ok")
    # SDS
    s += rect(16, 356, 188, 52, "card2", 8) + icon(SEC, 24, 362, 40)
    s += txt(70, 378, "SDS", "SDS", 13, 700) + txt(70, 396, "cert + private key", "인증서 + 개인키", 12, 400, "muted")
    s += path("M110,356 L110,334", "plain")
    s += txt(220, 380, "Listener TLS gets its certificate from SDS, without a restart.",
             "Listener TLS의 인증서는 SDS로 받는다(재시작 없이 교체).", 12.5, 400, "muted", maxw=590)
    s += txt(220, 400, "RDS/CDS updates swap in without breaking in-flight requests.",
             "RDS·CDS 갱신은 진행 중인 요청을 끊지 않고 교체된다.", 12.5, 400, "muted", maxw=590)
    lg, h = legend(436, [("line", "ok", "request path", "요청 경로"), ("line", "plain", "config / order", "설정·순서"),
                         ("icon", SEC, "Secret (cert, key)", "Secret(인증서, 키)")])
    return h, s + lg, ("Envoy configuration: listener, route, cluster and endpoints, each delivered by its own xDS API",
                       "Envoy 설정: listener, route, cluster, endpoint와 각각을 전달하는 xDS")


# ============================================================================ Figure 3
def fig3():
    """STATIC vs STRICT_DNS vs EDS + proportional split."""
    cols = [(16, "STATIC"), (288, "STRICT_DNS"), (560, "EDS")]
    w, y0, h = 244, 14, 300
    for x, n in cols:
        s_ = rect(x, y0, w, h, "card2", 8)
        s = s_ if x == 16 else s + s_
        s += txt(x + 14, y0 + 30, n, n, 16, 700)
    # STATIC
    x = 16
    s += card(x + 14, 62, w - 28, 74, ("Envoy cluster", "Envoy cluster"), [("10.0.1.11, 10.0.1.12", "10.0.1.11, 10.0.1.12", "ink", 12.5, 600),
                                                                           ("typed into the config", "설정 파일에 직접 적음")])
    s += card(x + 14, 196, w - 28, 62, ("Pod replaced", "Pod 교체"), [("new IP 10.0.1.40", "새 IP 10.0.1.40")], ic=POD, isz=28)
    s += path(f"M{x + 122},136 L{x + 122},192", "deny", "stop")
    s += mark(x + 150, 166, False, 10)
    s += lines(x + 14, 284, [("Envoy keeps the old IPs", "누가 설정을 고칠 때까지", 12, 400, "muted"),
                             ("until someone edits the file", "Envoy는 옛 IP를 계속 씀", 12, 400, "muted")], 17)
    # STRICT_DNS
    x = 288
    s += card(x + 14, 62, w - 28, 54, ("Envoy cluster", "Envoy cluster"), [("api.order.svc (DNS name)", "api.order.svc (DNS 이름)")])
    s += card(x + 14, 160, w - 28, 62, ("headless Service", "headless Service"), [("clusterIP: None", "clusterIP: None", "ink", 12.5, 600)], ic=SVC, isz=30)
    s += path(f"M{x + 80},116 L{x + 80},156", "route")
    s += label_bg(x + 150, 142, "re-resolve every 5 s*", "5초*마다 다시 조회", 12, "acc", weight=600)
    for i in range(3):
        s += icon(POD, x + 26 + i * 44, 238, 30)
    s += txt(x + 166, 258, "Ready Pods", "Ready Pod", 12.5, 600)
    s += lines(x + 14, 290, [("every returned IP = one host", "응답의 IP 하나 = 호스트 하나", 12, 400, "muted")], 16)
    # EDS
    x = 560
    s += card(x + 14, 62, w - 28, 62, ("xDS server", "xDS 서버"), [("istiod, Envoy Gateway, your own", "istiod, Envoy Gateway, 자체 서버")])
    s += card(x + 14, 160, w - 28, 54, ("Envoy cluster", "Envoy cluster"), [("endpoints + weight, locality", "엔드포인트 + 가중치, locality")])
    s += path(f"M{x + 80},124 L{x + 80},156", "route")
    s += label_bg(x + 150, 146, "push on change", "바뀌면 바로 전달", 12, "acc", weight=600)
    s += mark(x + 30, 248, True, 10) + txt(x + 48, 253, "Pod changes show up at once", "Pod 변경이 바로 반영", 12.5, 600, maxw=180)
    s += lines(x + 14, 284, [("server watches EndpointSlice", "서버가 EndpointSlice를 감시", 12, 400, "muted")], 16)
    s += txt(16, 338, "* Envoy default dns_refresh_rate is 5000 ms; you can set it per cluster.",
             "* Envoy의 dns_refresh_rate 기본값은 5000ms이고, cluster마다 바꿀 수 있음.", 12, 400, "muted")

    # proportional split
    s += txt(16, 378, "STRICT_DNS + headless Service + ROUND_ROBIN: each Ready Pod gets the same share",
             "STRICT_DNS + headless Service + ROUND_ROBIN: Ready Pod 하나가 같은 몫을 받음", 14, 700, maxw=790)
    s += txt(16, 398, "Worked example: 50 on-prem hosts + N EKS Pods in one cluster, EKS share = N / (N + 50)",
             "계산 예시: 한 cluster에 온프레미스 50개 + EKS Pod N개, EKS 몫 = N / (N + 50)", 12.5, 400, "muted")
    bx, bw = 150, 560
    for i, (n, pct) in enumerate([(10, 16.7), (50, 50.0), (300, 85.7)]):
        yy = 416 + i * 38
        s += txt(16, yy + 19, f"EKS Pods {n}", f"EKS Pod {n}개", 13, 600)
        s += rect(bx, yy, bw, 26, "card2", 4)
        s += f'<rect x="{bx}" y="{yy}" width="{bw * pct / 100:.1f}" height="26" rx="4" class="k-fill-acc"/>'
        s += t(bx + bw * pct / 100 + 8 if pct < 80 else bx + bw * pct / 100 - 8, yy + 18, f"{pct}%", f"{pct}%", 13, 700,
               "acc" if pct < 80 else "onb", "start" if pct < 80 else "end")
        s += t(bx + bw + 10, yy + 18, f"{n}/{n + 50}", f"{n}/{n + 50}", 12, 400, "muted")
    s += f'<rect x="{bx}" y="534" width="14" height="12" class="k-fill-acc"/>' + t(bx + 20, 545, "EKS share", "EKS 몫", 12, 400, "muted")
    s += rect(bx + 110, 534, 14, 12, "card2") + t(bx + 130, 545, "on-prem share", "온프레미스 몫", 12, 400, "muted")
    lg, h = legend(574, [("line", "route", "lookup / push of endpoints", "엔드포인트 조회·전달"),
                         ("line", "deny", "stale, not updated", "갱신 안 됨"), ("icon", POD, "Pod", "Pod"), ("icon", SVC, "Service", "Service")])
    return h, s + lg, ("How an Envoy cluster finds its endpoints: STATIC, STRICT_DNS and EDS",
                       "Envoy cluster가 엔드포인트를 찾는 방법: STATIC, STRICT_DNS, EDS")


# ============================================================================ Figure 4
def fig4():
    """Sidecar injection and traffic capture."""
    s = head(16, 26, "Injection, at Pod creation", "주입: Pod를 만들 때")
    steps = [((NS, "namespace label", "namespace 라벨"), ("istio-injection=enabled", "istio-injection=enabled")),
             ((None, "Pod is created", "Pod 생성"), ("kube-apiserver → webhook", "kube-apiserver → webhook")),
             ((None, "Mutating webhook (istiod)", "Mutating webhook(istiod)"), ("adds istio-init + istio-proxy", "istio-init + istio-proxy 추가")),
             ((POD, "READY 1/1 → 2/2", "READY 1/1 → 2/2"), ("running Pods: restart them", "이미 떠 있는 Pod는 재시작"))]
    for i, ((ic, en, ko), (sen, sko)) in enumerate(steps):
        y = 42 + i * 84
        s += card(16, y, 280, 64, (en, ko), [(sen, sko, "ink", 12.5, 500)], ic=ic, isz=30)
        s += num(16, y, i + 1, "acc", 10)
        if i < 3:
            s += path(f"M156,{y + 64} L156,{y + 82}", "plain")
    s += head(364, 26, "Inside the Pod, after injection", "주입 뒤 Pod 안")
    s += rect(364, 42, 440, 316, "card2", 8) + icon(POD, 374, 50, 30) + txt(412, 72, "Pod order/api", "Pod order/api", 14, 700)
    s += chip(388, 92, 392, "istio-init: iptables sends all traffic to the proxy", "istio-init: iptables로 모든 트래픽을 프록시로", "ghost", 12, 500, "muted")
    s += card(388, 136, 222, 202, ("istio-proxy", "istio-proxy"), [("Envoy + Istio agent", "Envoy + Istio agent"),
                                                                  (":15006 inbound", ":15006 inbound", "ink", 12.5, 600),
                                                                  ("= SIDECAR_INBOUND", "= SIDECAR_INBOUND"),
                                                                  (":15001 outbound", ":15001 outbound", "ink", 12.5, 600),
                                                                  ("= SIDECAR_OUTBOUND", "= SIDECAR_OUTBOUND"),
                                                                  (":15021 health", ":15021 헬스 체크"), (":15090 metrics", ":15090 메트릭")])
    s += card(644, 136, 136, 80, ("app", "앱"), [(":8080", ":8080", "ink", 13, 600)])
    s += path("M304,214 L386,214", "ok") + label_bg(334, 204, "request in", "요청 인입", 12, "ok", weight=600)
    s += path("M610,166 L642,166", "ok")
    s += path("M712,216 L712,290 L612,290", "ok")
    s += path("M470,338 L470,384", "ok")
    s += txt(458, 380, "out to other services", "다른 서비스로", 12, 600, "ok", "end")
    s += rect(604, 380, 200, 56, "branch", 8) + txt(618, 404, "istiod :15012", "istiod :15012", 13.5, 700)
    s += txt(618, 422, "xDS config + certificates", "xDS 설정 + 인증서", 12, 400, "muted", maxw=180)
    s += path("M604,408 L586,408 L586,340", "route")
    lg, h = legend(468, [("line", "ok", "request traffic", "요청 트래픽"), ("line", "route", "config and certificates", "설정·인증서"),
                         ("line", "plain", "step order", "단계 순서"), ("icon", POD, "Pod", "Pod"), ("icon", NS, "Namespace", "Namespace")])
    return h, s + lg, ("Automatic sidecar injection and how iptables sends Pod traffic through the istio-proxy",
                       "사이드카 자동 주입과 iptables로 Pod 트래픽이 istio-proxy를 거치는 구조")


# ============================================================================ Figure 5
def fig5():
    """Istio CRDs -> Envoy objects in the gateway."""
    s = head(16, 26, "Istio resources", "Istio 리소스") + head(470, 26, "Envoy config in the gateway", "게이트웨이 Envoy 설정")
    s += rect(296, 42, 144, 320, "branch", 8)
    s += txt(368, 232, "istiod", "istiod", 15, 700, "ink", "middle") + txt(368, 250, "translates", "번역", 12, 400, "muted", "middle")
    s += card(16, 42, 262, 84, ("Gateway", "Gateway"), [("port 443 HTTPS", "포트 443 HTTPS"), ("host api.example.com, TLS cert", "host api.example.com, TLS 인증서")], ic=CRD, isz=28)
    s += card(16, 144, 262, 84, ("VirtualService", "VirtualService"), [("gateways: public-gw", "gateways: public-gw"),
                                                                       ("/orders → stable 95, canary 5", "/orders → stable 95, canary 5")], ic=CRD, isz=28)
    s += card(16, 246, 262, 116, ("DestinationRule", "DestinationRule"), [("subset stable: version=stable", "subset stable: version=stable"),
                                                                          ("subset canary: version=canary", "subset canary: version=canary"),
                                                                          ("connectionPool,", "connectionPool,"), ("outlierDetection", "outlierDetection")], ic=CRD, isz=28)
    s += card(470, 42, 334, 84, ("Listener :443", "Listener :443"), [("filter chain + TLS from SDS", "필터 체인 + SDS로 받은 TLS")])
    s += card(470, 144, 334, 84, ("Route", "Route"), [("api.example.com /orders", "api.example.com /orders"),
                                                       ("weighted: stable 95, canary 5", "가중치: stable 95, canary 5")])
    s += rect(470, 246, 334, 116, "card", 8)
    s += txt(484, 270, "Clusters, one per subset (inferred)", "Cluster, subset마다 하나(추론)", 14, 700, maxw=310)
    s += txt(484, 290, "+ connection pool, outlier detection", "+ 연결 풀, 이상 감지", 12, 400, "muted", maxw=310)
    s += chip(484, 306, 150, "api | stable", "api | stable", "card2", 12.5)
    s += chip(640, 306, 150, "api | canary", "api | canary", "card2", 12.5)
    for y in (84, 186, 304):
        s += path(f"M278,{y} L468,{y}", "route")
    s += rect(16, 392, 788, 128, "card2", 8) + icon(SVC, 28, 404, 30)
    s += lines(68, 424, [("Service api", "Service api", 14, 700, "ink"), ("namespace order", "namespace order", 12, 400, "muted"),
                         ("one Service; Pods", "Service 하나, Pod는", 12, 400, "muted"), ("told apart by label", "라벨로 구분", 12, 400, "muted")], 18)
    for i in range(3):
        s += icon(POD, 452 + i * 64, 452, 34)
    s += txt(452, 504, "version=stable", "version=stable", 12.5, 600)
    s += icon(POD, 708, 452, 34) + txt(690, 504, "version=canary", "version=canary", 12.5, 600)
    s += path("M533,332 L533,448", "ok") + path("M725,332 L725,448", "ok")
    lg, h = legend(548, [("line", "route", "istiod translates", "istiod가 번역"), ("line", "ok", "traffic to the subset's Pods", "subset의 Pod로 가는 트래픽"),
                         ("icon", CRD, "Istio custom resource", "Istio 커스텀 리소스"), ("icon", SVC, "Service", "Service"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg, ("How istiod turns Gateway, VirtualService and DestinationRule into Envoy listener, route and clusters",
                       "istiod가 Gateway, VirtualService, DestinationRule을 Envoy listener, route, cluster로 바꾸는 방식")


# ============================================================================ Figure 6
def fig6():
    """Identity issuance and the two mTLS segments."""
    s = head(16, 26, "How a sidecar gets its identity certificate", "사이드카가 신원 인증서를 받는 과정")
    s += rect(16, 42, 200, 112, "branch", 8) + txt(30, 68, "istiod CA", "istiod CA", 15, 700)
    s += lines(30, 90, [("checks the CSR's", "CSR의 자격을", 12, 400, "muted"), ("credentials and signs it", "확인하고 서명", 12, 400, "muted")], 17)
    s += rect(318, 42, 486, 112, "ghost", 8) + txt(332, 62, "istio-proxy container", "istio-proxy 컨테이너", 12.5, 600, "muted")
    s += card(332, 72, 196, 70, ("Istio agent", "Istio agent"), [("makes key + CSR", "개인키 + CSR 생성"), ("rotates before expiry", "만료 전 자동 교체")])
    s += card(600, 72, 190, 70, ("Envoy", "Envoy"), [("uses the cert for mTLS", "mTLS에 인증서 사용")])
    s += path("M332,92 L218,92", "route") + label_bg(268, 84, "1 CSR", "1 CSR", 12, "acc", weight=600)
    s += path("M216,128 L330,128", "route") + label_bg(268, 120, "2 signed cert", "2 서명된 인증서", 12, "acc", weight=600)
    s += path("M528,107 L598,107", "route") + label_bg(563, 99, "3 SDS", "3 SDS", 12, "acc", weight=600)
    s += chip(16, 166, 788, "identity:  spiffe://<trust domain>/ns/order/sa/api", "신원:  spiffe://<trust domain>/ns/order/sa/api", "pill", 13, 600)

    s += head(16, 232, "Two different mTLS segments", "서로 다른 두 mTLS 구간")
    boxes = [(16, 104, ("Client", "클라이언트"), None), (176, 170, ("Gateway (Envoy)", "게이트웨이(Envoy)"), None),
             (406, 174, ("Pod A sidecar", "Pod A 사이드카"), POD), (636, 168, ("Pod B sidecar", "Pod B 사이드카"), POD)]
    for x, w, ti, ic in boxes:
        s += card(x, 248, w, 56, ti, [], ic=ic, isz=26, tsize=13.5)
    s += path("M120,276 L174,276", "ok") + path("M346,276 L404,276", "ok") + path("M580,276 L634,276", "ok")
    s += tag(147, 262, "a", "acc") + tag(375, 262, "b", "acc") + tag(607, 262, "c", "acc")
    segs = [(16, 170, "a", ("TLS", "TLS"), [("the gateway shows", "게이트웨이가"), ("a server certificate", "서버 인증서를 냄")]),
            (196, 300, "b", ("Gateway mTLS", "게이트웨이 mTLS"), [("gateway client cert; checks backend", "게이트웨이 클라이언트 인증서, 백엔드"),
                                                               ("cert by CA and SAN", "인증서는 CA와 SAN으로 검증"),
                                                               ("Gateway API: BackendTLSPolicy,", "Gateway API: BackendTLSPolicy,"),
                                                               ("Gateway tls.backend", "Gateway tls.backend")]),
            (506, 298, "c", ("Mesh mTLS", "메시 mTLS"), [("both sides show SPIFFE certs", "양쪽이 SPIFFE 인증서를 냄"),
                                                        ("issued by istiod", "istiod가 발급"),
                                                        ("PeerAuthentication STRICT:", "PeerAuthentication STRICT:"),
                                                        ("mTLS only", "mTLS만 받음")])]
    for x, w, n, ti, rows in segs:
        s += rect(x, 322, w, 160, "card", 8) + tag(x + 20, 344, n, "acc") + txt(x + 38, 349, *ti, 13.5, 700)
        s += lines(x + 14, 372, [(a, b, 12, 400, "muted") for a, b in rows], 18)
    s += path("M520,462 L566,462", "deny", "stop") + mark(584, 462, False, 9)
    s += txt(600, 467, "plaintext into STRICT: rejected", "STRICT로 평문: 거부", 12, 600, "deny", maxw=200)
    lg, h = legend(510, [("line", "route", "certificate flow", "인증서 흐름"), ("line", "ok", "request", "요청"),
                         ("line", "deny", "rejected", "거부"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg, ("How a sidecar gets its SPIFFE certificate, and gateway mTLS versus mesh mTLS",
                       "사이드카가 SPIFFE 인증서를 받는 과정과 게이트웨이 mTLS, 메시 mTLS의 차이")


# ============================================================================ Figure 7
def fig7():
    """Istio Gateway vs Gateway API Gateway."""
    s = rect(16, 14, 384, 420, "card2", 8) + rect(420, 14, 384, 420, "card2", 8)
    s += txt(30, 42, "Istio API", "Istio API", 16, 700) + txt(434, 42, "Kubernetes Gateway API", "Kubernetes Gateway API", 16, 700)
    # left
    s += card(30, 62, 356, 64, ("Deployment istio-ingressgateway", "Deployment istio-ingressgateway"), [("installed beforehand", "미리 설치돼 있음")], ic=DEP, isz=28)
    s += card(30, 156, 356, 64, ("Gateway", "Gateway"), [("selector: istio=ingressgateway", "selector: istio=ingressgateway")], ic=CRD, isz=28)
    s += card(30, 250, 356, 64, ("VirtualService", "VirtualService"), [("gateways: [public-gw], weight 95/5", "gateways: [public-gw], weight 95/5")], ic=CRD, isz=28)
    s += card(30, 344, 356, 74, ("DestinationRule + one Service", "DestinationRule + Service 하나"), [("subsets stable / canary by Pod label", "Pod 라벨로 subset stable / canary")], ic=SVC, isz=28)
    s += path("M208,156 L208,128", "plain") + label_bg(270, 146, "configures", "설정만 함", 12)
    s += path("M208,250 L208,222", "plain") + label_bg(270, 240, "binds to", "붙음", 12)
    s += path("M208,314 L208,342", "ok")
    # right
    s += card(434, 62, 356, 64, ("Gateway", "Gateway"), [("gatewayClassName: istio", "gatewayClassName: istio")], ic=CRD, isz=28)
    s += card(434, 156, 356, 64, ("Deployment + Service gateway-istio", "Deployment + Service gateway-istio"), [("created by the controller", "컨트롤러가 자동 생성")], ic=DEP, isz=28)
    s += card(434, 250, 356, 64, ("HTTPRoute", "HTTPRoute"), [("parentRefs: gateway; backendRefs weight", "parentRefs: gateway, backendRefs weight")], ic=CRD, isz=28)
    s += chip(434, 352, 172, "Service api-stable  95", "Service api-stable  95", "card", 12.5)
    s += chip(618, 352, 172, "Service api-canary  5", "Service api-canary  5", "card", 12.5)
    s += txt(434, 404, "subset → separate Services", "subset 대신 Service를 나눔", 12.5, 600, maxw=350)
    s += path("M612,126 L612,154", "route") + label_bg(670, 144, "creates", "배포까지", 12, "acc", weight=600)
    s += path("M612,250 L612,222", "plain") + label_bg(670, 240, "attaches", "붙음", 12)
    s += path("M520,314 L520,350", "ok") + path("M704,314 L704,350", "ok")
    lg, h = legend(462, [("line", "route", "controller deploys", "컨트롤러가 배포"), ("line", "plain", "configures / attaches", "설정·연결"),
                         ("line", "ok", "traffic weight", "트래픽 가중치"), ("icon", DEP, "Deployment", "Deployment"),
                         ("icon", CRD, "Custom resource", "커스텀 리소스"), ("icon", SVC, "Service", "Service")])
    return h, s + lg, ("Istio Gateway only configures a pre-installed gateway; a Gateway API Gateway also deploys one",
                       "Istio Gateway는 미리 설치된 게이트웨이를 설정만 하고, Gateway API Gateway는 배포까지 한다")


# ============================================================================ Figure 8
def fig8():
    """Local vs global rate limits."""
    s = rect(16, 14, 384, 380, "card2", 8) + rect(420, 14, 384, 380, "card2", 8)
    s += txt(30, 42, "Local: one token bucket per proxy", "로컬: 프록시마다 토큰 버킷", 15, 700, maxw=360)
    s += txt(434, 42, "Global: one shared counter", "글로벌: 공유 카운터 하나", 15, 700, maxw=360)
    s += chip(30, 62, 356, "requests to order/api", "order/api로 가는 요청", "card", 12.5, 600)
    for i in range(3):
        x = 30 + i * 122
        s += path(f"M{x + 54},88 L{x + 54},118", "ok")
        s += card(x, 120, 110, 120, (f"Pod {'ABC'[i]}", f"Pod {'ABC'[i]}"), [("sidecar", "사이드카"), ("bucket", "버킷", "ink", 12.5, 600), ("100 / s", "100 / 초", "ink", 13, 700)], ic=POD, isz=26, tsize=13)
    s += txt(30, 272, "Each Pod refills on its own: 3 Pods ≈ 300/s", "Pod마다 따로 채움: Pod 3개 ≈ 300/초", 13, 700, maxw=356)
    s += lines(30, 296, [("Istio: EnvoyFilter, SIDECAR_INBOUND,", "Istio: EnvoyFilter, SIDECAR_INBOUND,", 12, 400, "muted"),
                         ("local_ratelimit before router", "router 앞에 local_ratelimit", 12, 400, "muted"),
                         ("over the limit → 429", "한도 초과 → 429", 12, 600, "deny")], 18)
    # global
    s += card(434, 62, 160, 70, ("Envoy", "Envoy"), [("asks before forwarding", "넘기기 전에 물어봄")])
    s += card(630, 62, 160, 70, ("Rate limit service", "Rate limit service"), [("gRPC · shared count", "gRPC · 공유 카운트")])
    s += path("M594,86 L628,86", "route") + path("M630,110 L596,110", "route")
    s += txt(434, 156, "descriptor: path=/orders, limit 3", "descriptor: path=/orders, 한도 3", 12.5, 600, maxw=356)
    dests = [(EC2, "EC2"), (ECS, "ECS"), (EKS, "EKS")]
    for i, (ic, n) in enumerate(dests):
        x = 434 + i * 122
        s += rect(x, 176, 110, 56, "card", 8) + icon(ic, x + 8, 184, 36) + txt(x + 52, 210, n, n, 14, 700)
    for i, ok in enumerate([True, True, True, False]):
        y = 256 + i * 26
        s += mark(448, y, ok, 9) + txt(466, y + 4.5, f"request {i + 1}", f"요청 {i + 1}", 12.5, 600, "ok" if ok else "deny")
        s += txt(560, y + 4.5, "allowed" if ok else "429 over the shared limit", "허용" if ok else "공유 한도 초과 → 429", 12, 400, "muted")
    s += txt(434, 378, "three destinations share one limit", "목적지 셋이 한도 하나를 나눠 씀", 12.5, 600, maxw=356)
    lg, h = legend(422, [("line", "ok", "request", "요청"), ("line", "route", "quota check (gRPC)", "쿼터 확인(gRPC)"),
                         ("icon", POD, "Pod", "Pod"), ("icon", EC2, "Amazon EC2", "Amazon EC2"), ("icon", ECS, "Amazon ECS", "Amazon ECS"),
                         ("icon", EKS, "Amazon EKS", "Amazon EKS")], CREDIT_ALL)
    return h, s + lg, ("Local rate limits keep a bucket per proxy; global rate limits share one counter in a rate limit service",
                       "로컬 요청 제한은 프록시마다 버킷을 두고, 글로벌 요청 제한은 rate limit service의 카운터 하나를 나눠 쓴다")


# ============================================================================ Figure 9
def fig9():
    """ELB for Envoy with EKS: request path and config path."""
    s = head(16, 26, "Request path (example)", "요청 경로(예시)")
    nodes = [(16, CF, ("CloudFront", "CloudFront")), (196, NLB, ("internal NLB", "내부 NLB")), (376, ELB, ("ELB for Envoy", "ELB for Envoy"))]
    for x, ic, ti in nodes:
        s += rect(x, 40, 164, 60, "card", 8) + icon(ic, x + 10, 46, 46) + txt(x + 64, 76, *ti, 13.5, 700, maxw=98)
    for i, (ic, n) in enumerate([(EC2, "EC2"), (ECS, "ECS"), (EKS, "EKS")]):
        x = 584 + i * 74
        s += rect(x, 40, 68, 60, "card", 8) + icon(ic, x + 6, 44, 32) + txt(x + 34, 92, n, n, 12, 700, "ink", "middle")
    s += path("M180,70 L194,70", "ok") + path("M360,70 L374,70", "ok") + path("M540,70 L582,70", "ok")
    s += txt(584, 120, "no proxy on backends by default", "백엔드에는 기본적으로 프록시 없음", 12, 400, "muted", maxw=230)
    s += path("M458,100 L458,138 L665,138 L665,172", "plain", "none")
    s += txt(674, 160, "same proxies", "같은 프록시", 12, 400, "muted", maxw=130)

    s += head(16, 160, "Config path on EKS", "EKS에서의 설정 경로")
    s += rect(16, 174, 470, 330, "card2", 8) + icon(EKS, 26, 182, 30) + txt(64, 204, "Amazon EKS cluster", "Amazon EKS 클러스터", 14, 700)
    for i, n in enumerate(["Gateway", "HTTPRoute", "BackendTLSPolicy", "BackendTrafficPolicy", "ELBProxyConfiguration"]):
        s += chip(30, 222 + i * 32, 190, n, n, "card", 12.5, 600)
    s += txt(30, 400, "Gateway API · Envoy Gateway ·", "Gateway API · Envoy Gateway ·", 12, 400, "muted")
    s += txt(30, 416, "AWS extension resources", "AWS 확장 리소스", 12, 400, "muted")
    s += path("M220,300 L254,300", "plain")
    s += card(256, 222, 216, 120, ("Envoy Gateway", "Envoy Gateway"), [("xDS control plane", "xDS 컨트롤 플레인", "ink", 12.5, 600), ("", ""),
                                                                      ("remote infrastructure", "remote infrastructure"), ("provider", "provider")])
    s += rect(30, 432, 442, 58, "denybox", 8) + mark(50, 461, False, 10)
    s += txt(70, 456, "Istio CRDs are not read:", "Istio CRD는 읽지 않음:", 12.5, 700, "deny", maxw=390)
    s += txt(70, 476, "VirtualService, DestinationRule, EnvoyFilter", "VirtualService, DestinationRule, EnvoyFilter", 12.5, 600, "ink", maxw=390)
    s += rect(526, 174, 278, 330, "g-acct") + icon(ACCT, 526, 174, 30) + txt(564, 194, "ELB for Envoy account", "ELB for Envoy 계정", 13.5, 700, maxw=230)
    s += txt(564, 212, "AWS runs the proxy fleet", "프록시 fleet은 AWS가 운영", 12, 400, "muted", maxw=230)
    s += chip(546, 236, 238, "ELB for Envoy API", "ELB for Envoy API", "card2", 12.5, 600)
    for i in range(3):
        s += rect(546 + i * 82, 300, 74, 56, "card2", 6) + icon(ELB, 556 + i * 82, 306, 26) + txt(583 + i * 82, 348, "Envoy", "Envoy", 12, 600, "ink", "middle")
    s += txt(546, 384, "patching, scaling and AZ capacity", "패치, 확장, AZ 용량은", 12, 400, "muted", maxw=240)
    s += txt(546, 400, "are handled by AWS", "AWS가 맡음", 12, 400, "muted", maxw=240)
    s += path("M472,250 L544,250", "plain") + label_bg(508, 242, "create", "생성", 12)
    s += path("M472,320 L544,320", "route") + label_bg(508, 312, "xDS", "xDS", 12, "acc", weight=600)
    lg, h = legend(532, [("line", "ok", "request", "요청"), ("line", "route", "xDS config", "xDS 설정"), ("line", "plain", "API call / reference", "API 호출·참조"),
                         ("icon", CF, "Amazon CloudFront", "Amazon CloudFront"), ("icon", NLB, "Network Load Balancer", "Network Load Balancer"),
                         ("icon", ELB, "Elastic Load Balancing", "Elastic Load Balancing"), ("icon", ACCT, "AWS account", "AWS 계정")],
                   ("Icons: AWS Architecture Icons", "아이콘: AWS Architecture Icons"))
    return h, s + lg, ("ELB for Envoy on EKS: Envoy Gateway stays in the cluster as the xDS control plane and AWS runs the Envoy fleet",
                       "EKS와 ELB for Envoy: Envoy Gateway는 클러스터 안 xDS 컨트롤 플레인으로 남고 Envoy fleet은 AWS가 운영")


# ============================================================================ Figure 10
GW_ITEMS = [("Path / header routing, weights", "경로·헤더 라우팅, 가중치"), ("TLS, gateway-to-backend mTLS", "TLS, 게이트웨이-백엔드 mTLS"),
            ("Local rate limit per gateway", "게이트웨이 단위 로컬 요청 제한"), ("Wasm, Lua, external processing", "Wasm, Lua, external processing"),
            ("Patching, scaling, AZ capacity by AWS", "패치·확장·AZ별 용량은 AWS가")]
MESH_ITEMS = [("Service-to-service mTLS (SPIFFE)", "서비스 간 mTLS(SPIFFE 신원)"), ("AuthorizationPolicy between services", "서비스 간 인가(AuthorizationPolicy)"),
              ("Per-Pod limits (sidecar)", "Pod별 한도(사이드카)"), ("Routing and retries between services", "서비스끼리 호출의 라우팅·재시도"),
              ("Reading Istio CRDs (istiod)", "Istio CRD 해석(istiod)")]


def fig10():
    """Where ELB for Envoy fits (the edge) and what still needs a mesh (the inside)."""
    s = rect(16, 14, 384, 310, "okbox", 8) + rect(420, 14, 384, 310, "branch", 8)
    s += txt(32, 46, "ELB for Envoy (ingress gateway)", "ELB for Envoy(인그레스 게이트웨이)", 15, 700, "ok", maxw=350)
    s += txt(436, 46, "Needs a mesh (sidecar or ztunnel)", "메시가 있어야(사이드카·ztunnel)", 15, 700, maxw=350)
    for i, (en, ko) in enumerate(GW_ITEMS):
        s += chip(32, 70 + i * 48, 352, en, ko, "card", 13, 600, anchor="start", h=36)
    for i, (en, ko) in enumerate(MESH_ITEMS):
        s += chip(436, 70 + i * 48, 352, en, ko, "card", 13, 600, anchor="start", h=36)
    s += txt(16, 356, "ELB for Envoy runs the edge data plane; traffic between services inside the cluster is the mesh's job.",
             "ELB for Envoy는 입구의 데이터 플레인을 맡고, 클러스터 안 서비스끼리의 트래픽은 메시의 일", 13, 600, maxw=790)
    s += t(16, 384, "Based on the AWS ELB for Envoy docs and the Istio docs", "AWS ELB for Envoy 문서와 Istio 문서를 바탕으로 정리", 12, 400, "muted")
    return 398, s, ("Where ELB for Envoy fits and what still needs a mesh", "ELB for Envoy가 맡는 자리와 메시가 있어야 하는 자리")


# ============================================================================ Figure: service mesh, before and after
def fig_mesh():
    """What a service mesh changes: features move out of app code into proxies next to each app."""
    s = rect(16, 14, 300, 362, "card2", 8) + rect(336, 14, 468, 362, "card2", 8)
    s += txt(30, 42, "Without a mesh", "메시가 없을 때", 15, 700, maxw=270)
    s += txt(350, 42, "With a mesh (Istio)", "메시를 쓸 때(Istio)", 15, 700, maxw=430)
    for i, (name_en, name_ko) in enumerate([("Service A (Java)", "서비스 A (Java)"), ("Service B (Go)", "서비스 B (Go)")]):
        y = 58 + i * 146
        s += rect(30, y, 272, 116, "card", 8) + txt(44, y + 24, name_en, name_ko, 13.5, 700)
        s += txt(44, y + 44, "app code + libraries", "앱 코드 + 라이브러리", 12, 400, "muted")
        for j, (en, ko) in enumerate([("retry", "재시도"), ("timeout", "타임아웃"), ("TLS", "TLS"), ("metrics", "메트릭")]):
            s += chip(44 + (j % 2) * 124, y + 56 + (j // 2) * 28, 116, en, ko, "card2", 12, 600, h=24)
    s += path("M166,174 L166,202", "ok")
    s += txt(30, 346, "Each service builds the same", "서비스마다 같은 기능을", 12, 400, "muted")
    s += txt(30, 362, "features into its own code", "코드·라이브러리로 직접 넣음", 12, 400, "muted")
    s += rect(350, 54, 440, 42, "branch", 8)
    s += txt(364, 80, "Control plane (istiod): sends config and certificates", "컨트롤 플레인(istiod): 설정과 인증서를 내려줌", 13, 600, maxw=420)
    s += chip(350, 152, 72, "Client", "클라이언트", "card", 12.5, 600, h=36)
    s += rect(440, 128, 150, 84, "pill", 8) + txt(454, 154, "Ingress gateway", "인그레스 게이트웨이", 13, 700, maxw=130)
    s += txt(454, 174, "Envoy, mesh entry", "Envoy, 메시 입구", 12, 400, "muted", maxw=130)
    s += txt(440, 236, "the part that overlaps", "ELB for Envoy와", 12, 600, "acc")
    s += txt(440, 252, "with ELB for Envoy", "겹치는 부분", 12, 600, "acc")
    s += card(620, 116, 170, 90, ("Pod A", "Pod A"), [("app", "앱", "ink", 12.5, 600), ("+ proxy (Envoy)", "+ 프록시(Envoy)")], ic=POD, isz=28)
    s += card(620, 236, 170, 90, ("Pod B", "Pod B"), [("app", "앱", "ink", 12.5, 600), ("+ proxy (Envoy)", "+ 프록시(Envoy)")], ic=POD, isz=28)
    s += path("M422,170 L438,170", "ok") + path("M590,160 L618,160", "ok") + path("M705,206 L705,234", "ok")
    s += path("M515,96 L515,126", "route") + path("M705,96 L705,114", "route") + path("M604,96 L604,281 L618,281", "route")
    s += txt(350, 346, "App code stays the same; the proxy next to", "앱 코드는 그대로 두고, 앱 옆의 프록시가", 12, 400, "muted", maxw=440)
    s += txt(350, 362, "each app does the work", "이 일을 대신함", 12, 400, "muted", maxw=440)
    lg, h = legend(404, [("line", "ok", "request", "요청"), ("line", "route", "config and certificates", "설정·인증서"),
                         ("icon", POD, "Pod", "Pod")])
    return h, s + lg, ("A service mesh moves retries, TLS and metrics out of app code into proxies next to each app",
                       "서비스 메시는 재시도, TLS, 메트릭 같은 기능을 앱 코드에서 꺼내 앱 옆의 프록시로 옮긴다")


# ============================================================================ phone layouts (360 units wide)
NW = 360
CW = 328  # usable width, x = 16 .. 344


def nlegend(y, items, credit=CREDIT_K8S):
    """Phone legend: one item per row, credit split over two lines."""
    s = ""
    for it in items:
        en, ko = it[2], it[3]
        s += legend_icon(16, y, it[1], en, ko) if it[0] == "icon" else legend_line(16, y, it[1], en, ko)
        y += 24
    c_en, c_ko = credit
    if ";" in c_en:
        a, b = c_en.split("; ", 1)
        ka, kb = c_ko.split(", ", 1) if ", " in c_ko else (c_ko, "")
        s += t(16, y + 2, a + ";", ka + ("," if kb else ""), 12, 400, "muted") + t(16, y + 18, b, kb, 12, 400, "muted")
        return s, y + 28
    return s + t(16, y + 2, c_en, c_ko, 12, 400, "muted"), y + 12


def down(y1, y2, kind="plain", x=180):
    return path(f"M{x},{y1} L{x},{y2}", kind)


def n_mesh():
    s = rect(16, 10, CW, 250, "card2", 8) + txt(28, 36, "Without a mesh", "메시가 없을 때", 14, 700)
    for i, (en, ko) in enumerate([("Service A (Java)", "서비스 A (Java)"), ("Service B (Go)", "서비스 B (Go)")]):
        y = 50 + i * 102
        s += rect(28, y, 304, 84, "card", 8) + txt(40, y + 22, en, ko, 13, 700)
        for j, (cen, cko) in enumerate([("retry", "재시도"), ("timeout", "타임아웃"), ("TLS", "TLS"), ("metrics", "메트릭")]):
            s += chip(40 + (j % 2) * 144, y + 32 + (j // 2) * 26, 136, cen, cko, "card2", 12, 600, h=22)
    s += down(134, 150, "ok")
    s += txt(28, 252, "same features in every service's code", "서비스마다 같은 기능을 코드에 넣음", 12, 400, "muted", maxw=300)
    y = 276
    s += rect(16, y, CW, 330, "card2", 8) + txt(28, y + 26, "With a mesh (Istio)", "메시를 쓸 때(Istio)", 14, 700)
    s += rect(28, y + 40, 304, 40, "branch", 8) + txt(40, y + 65, "Control plane (istiod)", "컨트롤 플레인(istiod)", 13, 700)
    s += rect(28, y + 104, 304, 56, "pill", 8) + txt(40, y + 126, "Ingress gateway (Envoy)", "인그레스 게이트웨이(Envoy)", 13, 700)
    s += txt(40, y + 146, "the part that overlaps with ELB for Envoy", "ELB for Envoy와 겹치는 부분", 12, 600, "acc", maxw=285)
    s += card(28, y + 180, 304, 52, ("Pod A: app + proxy", "Pod A: 앱 + 프록시"), [], ic=POD, isz=26, tsize=13)
    s += card(28, y + 256, 304, 52, ("Pod B: app + proxy", "Pod B: 앱 + 프록시"), [], ic=POD, isz=26, tsize=13)
    s += down(y + 80, y + 102, "route", 300) + down(y + 160, y + 178, "ok") + down(y + 232, y + 254, "ok")
    lg, h = nlegend(y + 352, [("line", "ok", "request", "요청"), ("line", "route", "config and certificates", "설정·인증서"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n_arch():
    s = rect(16, 10, CW, 76, "branch", 8) + txt(28, 32, "Control plane", "컨트롤 플레인", 12, 600, "muted")
    s += txt(28, 54, "istiod", "istiod", 16, 700) + txt(28, 74, "discovery · config (xDS) · certs (CA)", "디스커버리 · 설정(xDS) · 인증서(CA)", 12, 400, "muted")
    s += path("M330,86 L330,148", "route")
    s += chip(16, 98, 290, "Client (outside the mesh)", "클라이언트(메시 밖)", "card2", 12.5, 600, h=30)
    s += rect(16, 150, CW, 304, "card", 8) + txt(332, 172, "Data plane: every Envoy", "데이터 플레인: 모든 Envoy", 12.5, 600, "muted", "end")
    s += path("M60,128 L60,184", "ok")
    y = 186
    rows = [(("Ingress gateway", "인그레스 게이트웨이"), None), (("Service A", "서비스 A"), POD), (("Service B", "서비스 B"), POD), (("Egress gateway", "이그레스 게이트웨이"), None)]
    for i, ((en, ko), ic) in enumerate(rows):
        if i:
            s += path(f"M60,{y - 16} L60,{y - 2}", "ok")
        s += rect(28, y, 304, 52, "card2", 8)
        if ic:
            s += icon(ic, 34, y + 13, 24)
        s += txt(66 if ic else 40, y + 31, en, ko, 13, 700)
        s += chip(208, y + 12, 116, "Envoy" if not ic else "Envoy (sidecar)", "Envoy" if not ic else "Envoy(사이드카)", "pill", 12, 600, h=28)
        if i == 2:
            s += label_bg(100, y - 6, "mTLS", "mTLS", 12, "ok", weight=600)
        y += 66
    s += path(f"M60,{y - 14} L60,{y + 20}", "ok")
    s += chip(16, y + 22, 290, "External service (outside the mesh)", "외부 서비스(메시 밖)", "card2", 12.5, 600, h=30)
    s += txt(16, y + 80, "sidecar mode; ambient uses ztunnel instead", "사이드카 모드 기준, ambient는 ztunnel이 대신함", 12, 400, "muted")
    lg, h = nlegend(y + 106, [("line", "ok", "request traffic", "요청 트래픽"), ("line", "route", "config and certificates", "설정·인증서"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n1():
    s = txt(16, 24, "1  You apply Istio resources", "1  사용자가 Istio 리소스를 적용", 14, 700)
    s += rect(16, 34, CW, 92, "card2", 8)
    for i, n in enumerate(["Gateway", "VirtualService", "DestinationRule", "PeerAuthentication"]):
        s += chip(28 + (i % 2) * 156, 46 + (i // 2) * 36, 148, n, n, "card", 12, 600, h=28)
    s += down(126, 144)
    s += rect(16, 146, CW, 40, "card", 8) + txt(28, 171, "Kubernetes API: stores them", "Kubernetes API: 저장", 13, 700)
    s += down(186, 214) + label_bg(240, 204, "2 istiod watches", "2 istiod가 감시", 12, "muted", weight=600)
    s += rect(16, 216, CW, 150, "branch", 8) + txt(28, 242, "istiod (control plane)", "istiod(컨트롤 플레인)", 14, 700)
    s += txt(28, 260, "one binary since Istio 1.5", "Istio 1.5부터 바이너리 하나", 12, 400, "muted")
    for i, (en, ko) in enumerate([("Service discovery", "서비스 디스커버리"), ("Rules → Envoy config", "규칙 → Envoy 설정 변환"),
                                  ("CA: signs mTLS certs", "CA: mTLS 인증서 서명"), ("Sidecar injection webhook", "사이드카 주입 webhook")]):
        s += f'<circle cx="38" cy="{280 + i * 22}" r="3.5" class="k-fill-acc"/>' + txt(50, 284 + i * 22, en, ko, 12, 600)
    s += down(366, 396, "route") + label_bg(250, 386, "3 xDS :15012", "3 xDS :15012", 12, "acc", weight=600)
    s += rect(16, 398, CW, 226, "card2", 8) + txt(28, 424, "Data plane (Envoy)", "데이터 플레인(Envoy)", 14, 700)
    s += card(28, 436, 304, 46, ("Ingress gateway (own Envoy)", "인그레스 게이트웨이(독립 Envoy)"), [], tsize=13)
    for j, py in enumerate((500, 562)):
        s += rect(28, py, 304, 50, "card", 8) + icon(POD, 34, py + 12, 24) + txt(64, py + 30, f"Pod {'AB'[j]}", f"Pod {'AB'[j]}", 13, 700)
        s += chip(118, py + 11, 136, "istio-proxy", "istio-proxy", "branch", 12, 600, h=28) + chip(262, py + 11, 62, "app", "앱", "card2", 12, 600, h=28)
    s += down(482, 498, "ok") + down(550, 560, "ok")
    s += txt(16, 646, "istio-proxy = Istio agent + Envoy", "istio-proxy = Istio agent + Envoy", 12, 600)
    s += txt(16, 666, "4 requests: Envoy to Envoy only", "4 요청은 Envoy끼리만 오감", 12, 600)
    lg, h = nlegend(694, [("line", "route", "xDS config and certificates", "xDS 설정·인증서"), ("line", "ok", "request", "요청"),
                         ("icon", CRD, "Custom resource", "커스텀 리소스"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n2():
    s = txt(16, 24, "One request, top to bottom", "요청 하나, 위에서 아래로", 14, 700)
    y = 36
    s += rect(16, y, CW, 150, "card", 8) + txt(28, y + 26, "Listener :443", "Listener :443", 14, 700) + tag(316, y + 20, "LDS", "acc", 22, 12.5)
    for i, n in enumerate(["http_connection_manager", "local_ratelimit", "router (last)"]):
        s += chip(28, y + 40 + i * 34, 304, n, n if i < 2 else "router (마지막)", "card2", 12, 600, h=28)
    y += 150
    s += down(y, y + 20, "ok")
    y += 22
    s += rect(16, y, CW, 96, "card", 8) + txt(28, y + 26, "Route", "Route", 14, 700) + tag(316, y + 20, "RDS", "acc", 22, 12.5)
    s += txt(28, y + 50, "/orders → stable 95%, canary 5%", "/orders → stable 95%, canary 5%", 12.5, 600)
    s += txt(28, y + 72, "rewrite, headers, retries", "경로 재작성, 헤더, 재시도", 12, 400, "muted")
    y += 96
    s += down(y, y + 20, "ok")
    y += 22
    s += rect(16, y, CW, 96, "card", 8) + txt(28, y + 26, "Cluster", "Cluster", 14, 700) + tag(316, y + 20, "CDS", "acc", 22, 12.5)
    s += chip(28, y + 38, 148, "order-stable", "order-stable", "card2", 12, 600, h=26) + chip(184, y + 38, 148, "order-canary", "order-canary", "card2", 12, 600, h=26)
    s += txt(28, y + 84, "ROUND_ROBIN · TLS · pool", "ROUND_ROBIN · TLS · 연결 풀", 12, 400, "muted")
    y += 96
    s += down(y, y + 20, "ok")
    y += 22
    s += rect(16, y, CW, 86, "card", 8) + txt(28, y + 26, "Endpoints", "Endpoint", 14, 700) + tag(316, y + 20, "EDS", "acc", 22, 12.5)
    s += txt(28, y + 50, "10.0.1.11:8080, 10.0.1.12:8080", "10.0.1.11:8080, 10.0.1.12:8080", 12.5, 500)
    s += txt(28, y + 72, "STATIC · STRICT_DNS · EDS", "STATIC · STRICT_DNS · EDS", 12, 600)
    y += 100
    s += rect(16, y, CW, 50, "card2", 8) + icon(SEC, 22, y + 5, 40) + txt(68, y + 22, "SDS: cert + private key", "SDS: 인증서 + 개인키", 12.5, 700)
    s += txt(68, y + 40, "to Listener TLS, no restart", "Listener TLS로, 재시작 없이", 12, 400, "muted")
    lg, h = nlegend(y + 76, [("line", "ok", "request path", "요청 경로"), ("icon", SEC, "Secret", "Secret")])
    return h, s + lg


def n3():
    s = ""
    y = 10
    s += rect(16, y, CW, 96, "card2", 8) + txt(28, y + 26, "STATIC", "STATIC", 14, 700) + mark(320, y + 20, False, 9)
    s += txt(28, y + 48, "IPs typed into the config", "IP를 설정에 직접 적음", 12.5, 600)
    s += txt(28, y + 68, "Pod replaced → Envoy keeps the old IP", "Pod 교체 → Envoy는 옛 IP를 계속 씀", 12, 400, "muted", maxw=300)
    s += txt(28, y + 86, "until someone edits the file", "누가 파일을 고칠 때까지", 12, 400, "muted")
    y += 108
    s += rect(16, y, CW, 150, "card2", 8) + txt(28, y + 26, "STRICT_DNS", "STRICT_DNS", 14, 700)
    s += txt(28, y + 48, "re-resolves the DNS name every 5 s*", "DNS 이름을 5초*마다 다시 조회", 12.5, 600, maxw=300)
    s += card(28, y + 58, 304, 46, ("headless Service", "headless Service"), [], ic=SVC, isz=26, tsize=13)
    for i in range(3):
        s += icon(POD, 40 + i * 40, y + 110, 28)
    s += txt(166, y + 130, "each Ready Pod IP = a host", "Ready Pod IP 하나 = 호스트", 12, 400, "muted", maxw=170)
    y += 162
    s += rect(16, y, CW, 96, "card2", 8) + txt(28, y + 26, "EDS", "EDS", 14, 700) + mark(320, y + 20, True, 9)
    s += txt(28, y + 48, "xDS server pushes the endpoint list", "xDS 서버가 엔드포인트 목록을 전달", 12.5, 600, maxw=300)
    s += txt(28, y + 68, "with weights and locality", "가중치, locality 포함", 12, 400, "muted")
    s += txt(28, y + 86, "Pod changes show up at once", "Pod 변경이 바로 반영", 12, 400, "muted")
    y += 112
    s += txt(16, y, "* default 5000 ms, set per cluster", "* 기본값 5000ms, cluster마다 설정", 12, 400, "muted")
    y += 30
    s += txt(16, y, "Share follows the Ready Pod count", "몫은 Ready Pod 수를 따라감", 14, 700)
    s += txt(16, y + 20, "example: 50 on-prem + N Pods, share N/(N+50)", "예시: 온프레미스 50 + Pod N, 몫 N/(N+50)", 12, 400, "muted")
    bx, bw = 112, 190
    for i, (n, pct) in enumerate([(10, 16.7), (50, 50.0), (300, 85.7)]):
        yy = y + 34 + i * 34
        s += txt(16, yy + 17, f"EKS {n}", f"EKS {n}개", 12.5, 600)
        s += rect(bx, yy, bw, 24, "card2", 4) + f'<rect x="{bx}" y="{yy}" width="{bw * pct / 100:.1f}" height="24" rx="4" class="k-fill-acc"/>'
        s += t(bx + bw + 8, yy + 17, f"{pct}%", f"{pct}%", 12.5, 700, "acc")
    lg, h = nlegend(y + 150, [("line", "deny", "stale", "갱신 안 됨"), ("icon", POD, "Pod", "Pod"), ("icon", SVC, "Service", "Service")])
    return h, s + lg


def n4():
    s = txt(16, 24, "Injection, at Pod creation", "주입: Pod를 만들 때", 14, 700)
    steps = [("namespace label istio-injection=enabled", "namespace 라벨 istio-injection=enabled"),
             ("Pod is created → kube-apiserver → webhook", "Pod 생성 → kube-apiserver → webhook"),
             ("webhook adds istio-init + istio-proxy", "webhook이 istio-init + istio-proxy 추가"),
             ("READY 1/1 → 2/2; restart running Pods", "READY 1/1 → 2/2, 떠 있는 Pod는 재시작")]
    y = 36
    for i, (en, ko) in enumerate(steps):
        s += rect(16, y, CW, 40, "card", 8) + num(34, y + 20, i + 1, "acc", 9) + txt(52, y + 25, en, ko, 12, 600, maxw=285)
        if i < 3:
            s += down(y + 40, y + 50)
        y += 52
    y += 14
    s += txt(16, y, "Inside the Pod", "Pod 안", 14, 700)
    y += 12
    s += rect(16, y, CW, 256, "card2", 8) + icon(POD, 24, y + 8, 26) + txt(56, y + 27, "Pod order/api", "Pod order/api", 13, 700)
    s += chip(28, y + 42, 304, "istio-init: iptables → proxy", "istio-init: iptables → 프록시", "ghost", 12, 500, "muted", h=26)
    s += rect(28, y + 80, 304, 104, "card", 8) + txt(40, y + 102, "istio-proxy (Envoy + agent)", "istio-proxy(Envoy + agent)", 13, 700)
    s += txt(40, y + 124, ":15006 inbound = SIDECAR_INBOUND", ":15006 inbound = SIDECAR_INBOUND", 12, 600, maxw=285)
    s += txt(40, y + 144, ":15001 outbound = SIDECAR_OUTBOUND", ":15001 outbound = SIDECAR_OUTBOUND", 12, 600, maxw=285)
    s += txt(40, y + 164, ":15021 health · :15090 metrics", ":15021 헬스 체크 · :15090 메트릭", 12, 400, "muted")
    s += rect(28, y + 204, 304, 40, "card", 8) + txt(40, y + 229, "app :8080", "앱 :8080", 13, 700)
    s += down(y + 184, y + 202, "ok", 120) + path(f"M240,{y + 202} L240,{y + 186}", "ok")
    s += label_bg(120, y + 197, "in", "인입", 12, "ok", weight=600) + label_bg(240, y + 197, "out", "나감", 12, "ok", weight=600)
    y += 270
    s += rect(16, y, CW, 44, "branch", 8) + txt(28, y + 27, "istiod :15012 → xDS + certificates", "istiod :15012 → xDS 설정 + 인증서", 12.5, 700, maxw=305)
    lg, h = nlegend(y + 70, [("line", "ok", "request traffic", "요청 트래픽"), ("line", "plain", "step order", "단계 순서"),
                            ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n5():
    pairs = [(("Gateway", "Gateway"), ("port 443, host, TLS", "포트 443, host, TLS"), ("Listener :443", "Listener :443")),
             (("VirtualService", "VirtualService"), ("/orders → stable 95, canary 5", "/orders → stable 95, canary 5"), ("Route (weighted)", "Route (가중치)")),
             (("DestinationRule", "DestinationRule"), ("subsets by label version", "라벨 version으로 subset"), ("Cluster per subset (inferred)", "subset마다 Cluster(추론)"))]
    s = txt(16, 24, "istiod translates each resource", "istiod가 리소스마다 번역", 14, 700)
    y = 36
    for (ti, row, env) in pairs:
        s += card(16, y, CW, 58, ti, [(row[0], row[1])], ic=CRD, isz=26, tsize=13.5)
        s += path(f"M180,{y + 58} L180,{y + 84}", "route") + label_bg(250, y + 76, "istiod", "istiod", 12, "acc", weight=600)
        s += rect(16, y + 86, CW, 40, "card2", 8) + txt(28, y + 111, *env, 13, 700, maxw=300)
        y += 146
    s += rect(16, y, CW, 112, "card2", 8) + icon(SVC, 24, y + 8, 26) + txt(58, y + 27, "Service api: one Service", "Service api: Service 하나", 13, 700)
    for i in range(3):
        s += icon(POD, 32 + i * 44, y + 40, 30)
    s += icon(POD, 236, y + 40, 30)
    s += txt(32, y + 96, "version=stable", "version=stable", 12, 600) + txt(220, y + 96, "version=canary", "version=canary", 12, 600)
    lg, h = nlegend(y + 136, [("line", "route", "istiod translates", "istiod가 번역"), ("icon", CRD, "Istio custom resource", "Istio 커스텀 리소스"),
                             ("icon", SVC, "Service", "Service"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n6():
    s = txt(16, 24, "Identity certificate", "신원 인증서 받기", 14, 700)
    s += rect(16, 36, CW, 44, "card", 8) + num(36, 58, 1, "acc", 9) + txt(54, 63, "Istio agent: private key + CSR", "Istio agent: 개인키 + CSR 생성", 12.5, 600, maxw=280)
    s += down(80, 96, "route")
    s += rect(16, 98, CW, 44, "branch", 8) + num(36, 120, 2, "acc", 9) + txt(54, 125, "istiod CA checks and signs", "istiod CA가 확인하고 서명", 12.5, 600, maxw=280)
    s += down(142, 158, "route")
    s += rect(16, 160, CW, 44, "card", 8) + num(36, 182, 3, "acc", 9) + txt(54, 187, "Envoy gets it from the agent (SDS)", "Envoy가 agent에게서 받음(SDS)", 12.5, 600, maxw=280)
    s += chip(16, 214, CW, "spiffe://<trust domain>/ns/order/sa/api", "spiffe://<trust domain>/ns/order/sa/api", "pill", 12, 600, h=28)
    s += txt(16, 274, "Two different mTLS segments", "서로 다른 두 mTLS 구간", 14, 700)
    segs = [("a", ("Client → gateway: TLS", "클라이언트 → 게이트웨이: TLS"), [("server certificate", "서버 인증서")]),
            ("b", ("Gateway → Pod: gateway mTLS", "게이트웨이 → Pod: 게이트웨이 mTLS"), [("client cert; backend cert by CA, SAN", "클라이언트 인증서, 백엔드는 CA·SAN 검증"), ("BackendTLSPolicy, tls.backend", "BackendTLSPolicy, tls.backend")]),
            ("c", ("Pod ↔ Pod: mesh mTLS", "Pod ↔ Pod: 메시 mTLS"), [("SPIFFE certs from istiod", "istiod가 발급한 SPIFFE 인증서"), ("PeerAuthentication STRICT", "PeerAuthentication STRICT")])]
    y = 286
    for n, ti, rows in segs:
        h_ = 44 + 18 * len(rows)
        s += rect(16, y, CW, h_, "card", 8) + tag(34, y + 20, n, "acc") + txt(52, y + 25, *ti, 13, 700, maxw=285)
        s += lines(28, y + 46, [(a, b, 12, 400, "muted") for a, b in rows], 18)
        y += h_ + 10
    s += path(f"M24,{y + 10} L64,{y + 10}", "deny", "stop") + mark(82, y + 10, False, 9) + txt(98, y + 15, "plaintext into STRICT: rejected", "STRICT로 평문: 거부", 12, 600, "deny")
    lg, h = nlegend(y + 44, [("line", "route", "certificate flow", "인증서 흐름"), ("line", "deny", "rejected", "거부")])
    return h, s + lg


def n7():
    s = rect(16, 10, CW, 228, "card2", 8) + txt(28, 36, "Istio API", "Istio API", 14, 700)
    rows = [((DEP, "Deployment istio-ingressgateway", "Deployment istio-ingressgateway"), ("installed beforehand", "미리 설치")),
            ((CRD, "Gateway (selector)", "Gateway (selector)"), ("only configures it", "설정만 함")),
            ((CRD, "VirtualService (gateways)", "VirtualService (gateways)"), ("subsets in a DestinationRule", "DestinationRule의 subset으로"))]
    y = 48
    for (ic, en, ko), (sen, sko) in rows:
        s += card(28, y, 304, 52, (en, ko), [(sen, sko)], ic=ic, isz=24, tsize=12.5, step=16)
        y += 60
    y = 254
    s += rect(16, y, CW, 232, "card2", 8) + txt(28, y + 26, "Kubernetes Gateway API", "Kubernetes Gateway API", 14, 700)
    rows = [((CRD, "Gateway (gatewayClassName: istio)", "Gateway (gatewayClassName: istio)"), ("creates Deployment + Service", "Deployment + Service까지 생성")),
            ((CRD, "HTTPRoute (parentRefs)", "HTTPRoute (parentRefs)"), ("backendRefs with weight", "backendRefs에 weight"))]
    y += 38
    for (ic, en, ko), (sen, sko) in rows:
        s += card(28, y, 304, 52, (en, ko), [(sen, sko)], ic=ic, isz=24, tsize=12.5, step=16)
        y += 60
    s += chip(28, y, 148, "api-stable 95", "api-stable 95", "card", 12.5, 600, h=30) + chip(184, y, 148, "api-canary 5", "api-canary 5", "card", 12.5, 600, h=30)
    s += txt(28, y + 54, "subset → separate Services", "subset 대신 Service를 나눔", 12.5, 600)
    lg, h = nlegend(y + 100, [("icon", DEP, "Deployment", "Deployment"), ("icon", CRD, "Custom resource", "커스텀 리소스")])
    return h, s + lg


def n8():
    s = txt(16, 24, "Request path (example)", "요청 경로(예시)", 14, 700)
    y = 36
    for ic, en, ko in [(CF, "CloudFront", "CloudFront"), (NLB, "internal NLB", "내부 NLB"), (ELB, "ELB for Envoy", "ELB for Envoy")]:
        s += rect(16, y, CW, 44, "card", 8) + icon(ic, 24, y + 6, 32) + txt(66, y + 27, en, ko, 13, 700)
        s += down(y + 44, y + 58, "ok")
        y += 60
    for i, (ic, n) in enumerate([(EC2, "EC2"), (ECS, "ECS"), (EKS, "EKS")]):
        s += rect(16 + i * 112, y, 104, 44, "card", 8) + icon(ic, 22 + i * 112, y + 6, 32) + txt(62 + i * 112, y + 27, n, n, 13, 700)
    y += 64
    s += txt(16, y, "Config path on EKS", "EKS에서의 설정 경로", 14, 700)
    y += 12
    s += rect(16, y, CW, 196, "card2", 8) + icon(EKS, 24, y + 8, 26) + txt(58, y + 27, "Amazon EKS cluster", "Amazon EKS 클러스터", 13, 700)
    for i, n in enumerate(["Gateway", "HTTPRoute", "BackendTLSPolicy", "BackendTrafficPolicy", "ELBProxyConfiguration"]):
        s += chip(28 + (i % 2) * 156, y + 42 + (i // 2) * 32, 148 if i < 4 else 304, n, n, "card", 12, 600, h=26)
    s += rect(28, y + 142, 304, 44, "card", 8) + txt(40, y + 162, "Envoy Gateway: xDS control plane", "Envoy Gateway: xDS 컨트롤 플레인", 12.5, 700, maxw=285)
    s += txt(40, y + 178, "+ remote infrastructure provider", "+ remote infrastructure provider", 12, 400, "muted")
    s += path(f"M120,{y + 196} L120,{y + 226}", "plain") + label_bg(120, y + 214, "create", "생성", 12)
    s += path(f"M240,{y + 196} L240,{y + 226}", "route") + label_bg(240, y + 214, "xDS", "xDS", 12, "acc", weight=600)
    y += 228
    s += rect(16, y, CW, 96, "g-acct") + icon(ACCT, 16, y, 26) + txt(50, y + 18, "ELB for Envoy account (AWS)", "ELB for Envoy 계정(AWS)", 13, 700, maxw=290)
    for i in range(3):
        s += rect(28 + i * 104, y + 34, 96, 50, "card2", 6) + icon(ELB, 34 + i * 104, y + 42, 26) + txt(66 + i * 104, y + 60, "Envoy", "Envoy", 12, 600)
    y += 110
    s += rect(16, y, CW, 50, "denybox", 8) + mark(34, y + 25, False, 9)
    s += txt(52, y + 21, "Istio CRDs are not read", "Istio CRD는 읽지 않음", 12.5, 700, "deny")
    s += txt(52, y + 39, "VirtualService, DestinationRule, EnvoyFilter", "VirtualService, DestinationRule, EnvoyFilter", 12, 600, maxw=285)
    lg, h = nlegend(y + 76, [("line", "ok", "request", "요청"), ("line", "route", "xDS config", "xDS 설정"), ("icon", ELB, "Elastic Load Balancing", "Elastic Load Balancing"),
                            ("icon", ACCT, "AWS account", "AWS 계정")], ("Icons: AWS Architecture Icons", "아이콘: AWS Architecture Icons"))
    return h, s + lg


def n9():
    s = rect(16, 10, CW, 216, "card2", 8) + txt(28, 36, "Local: one bucket per proxy", "로컬: 프록시마다 버킷", 14, 700, maxw=300)
    for i in range(3):
        x = 28 + i * 104
        s += card(x, 50, 96, 92, (f"Pod {'ABC'[i]}", f"Pod {'ABC'[i]}"), [("bucket", "버킷"), ("100/s", "100/초", "ink", 13, 700)], ic=POD, isz=22, tsize=12.5, step=17)
    s += txt(28, 166, "3 Pods ≈ 300/s in total", "Pod 3개 ≈ 전체 300/초", 13, 700)
    s += txt(28, 186, "EnvoyFilter, SIDECAR_INBOUND", "EnvoyFilter, SIDECAR_INBOUND", 12, 400, "muted")
    s += txt(28, 206, "over the limit → 429", "한도 초과 → 429", 12, 600, "deny")
    s += rect(16, 242, CW, 252, "card2", 8) + txt(28, 268, "Global: one shared counter", "글로벌: 공유 카운터 하나", 14, 700, maxw=300)
    s += rect(28, 282, 140, 48, "card", 8) + txt(40, 311, "Envoy", "Envoy", 13, 700)
    s += rect(192, 282, 140, 48, "card", 8) + txt(204, 304, "Rate limit", "Rate limit", 12.5, 700) + txt(204, 321, "service (gRPC)", "service (gRPC)", 12, 400, "muted")
    s += path("M168,298 L190,298", "route") + path("M192,316 L170,316", "route")
    s += txt(28, 352, "limit 3, shared by EC2 · ECS · EKS", "한도 3, EC2·ECS·EKS가 나눠 씀", 12.5, 600, maxw=300)
    for i, ok in enumerate([True, True, True, False]):
        yy = 376 + i * 26
        s += mark(40, yy, ok, 9) + txt(58, yy + 4.5, f"request {i + 1}", f"요청 {i + 1}", 12.5, 600, "ok" if ok else "deny")
        s += txt(150, yy + 4.5, "allowed" if ok else "429", "허용" if ok else "429", 12, 400, "muted")
    lg, h = nlegend(520, [("line", "route", "quota check (gRPC)", "쿼터 확인(gRPC)"), ("icon", POD, "Pod", "Pod")])
    return h, s + lg


def n10():
    s = rect(16, 10, CW, 50 + 40 * len(GW_ITEMS), "okbox", 8) + txt(28, 38, "ELB for Envoy (ingress gateway)", "ELB for Envoy(인그레스 게이트웨이)", 14, 700, "ok", maxw=300)
    for i, (en, ko) in enumerate(GW_ITEMS):
        s += chip(28, 52 + i * 40, 304, en, ko, "card", 12.5, 600, anchor="start", h=32)
    y = 10 + 50 + 40 * len(GW_ITEMS) + 14
    s += rect(16, y, CW, 50 + 40 * len(MESH_ITEMS), "branch", 8) + txt(28, y + 28, "Needs a mesh (sidecar or ztunnel)", "메시가 있어야(사이드카·ztunnel)", 14, 700, maxw=300)
    for i, (en, ko) in enumerate(MESH_ITEMS):
        s += chip(28, y + 42 + i * 40, 304, en, ko, "card", 12.5, 600, anchor="start", h=32)
    y += 50 + 40 * len(MESH_ITEMS) + 24
    s += t(16, y, "Based on the AWS and Istio docs", "AWS·Istio 문서를 바탕으로 정리", 12, 400, "muted")
    return y + 14, s


NARROW = {fig_mesh: n_mesh, fig_arch: n_arch, fig1: n1, fig2: n2, fig3: n3, fig4: n4, fig5: n5, fig6: n6, fig7: n7, fig9: n8, fig8: n9, fig10: n10}


# Numbered in order of appearance in the post: the service mesh figure comes first, and the ELB for Envoy
# figure (fig9) comes before the rate limit one (fig8).
FIGS = {f"fig{i}": f for i, f in enumerate([fig_mesh, fig_arch, fig1, fig2, fig3, fig4, fig5, fig6, fig7, fig9, fig8, fig10], 1)}
EXTRA_CSS = ".bdk .k-lbl{fill:var(--k-card)} .bdk .k-g-acct{fill:none;stroke:#E7157B;stroke-width:2}"


def resp(*svgs):
    return '<div class="bdk-resp">' + "".join(svgs) + "</div>"


def wide(fn):
    h, body, (cap_en, cap_ko) = fn()
    return svg(W, h, body, cap_en, cap_ko, "bdk-wide")


def narrow(fn):
    _, _, (cap_en, cap_ko) = fn()
    h, body = NARROW[fn]()
    return svg(NW, h, body, cap_en, cap_ko, "bdk-narrow")


def captions():
    """{"fig1": (EN, KO), ...}, the caption text the report uses under each figure."""
    kit.set_lang(None)
    out = {name: fn()[2] for name, fn in FIGS.items()}
    kit.reset()
    return out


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
        for name, fn in FIGS.items():
            written[f"{name}.{lang}.html"] = resp(wide(fn), narrow(fn))
    kit.set_lang(None)
    css, sprite = kit.css() + "\n" + EXTRA_CSS, kit.sprite()
    written["kit.html"] = f"<style>\n{css}\n</style>\n{sprite}"
    for name, body in written.items():
        (FRAGS / name).write_text(body + "\n", encoding="utf-8")

    rep = REPORT.read_text(encoding="utf-8")
    rep = inject(rep, "css", f"<style>\n{css}\n</style>")
    rep = inject(rep, "sprite", sprite)
    for name in FIGS:
        for lang in ("en", "ko"):
            rep = inject(rep, f"{name}.{lang}", written[f"{name}.{lang}.html"])
    REPORT.write_text(rep, encoding="utf-8")

    for f in [FRAGS / n for n in sorted(written)] + [REPORT]:
        print(f"{f.relative_to(REPO)}  {f.stat().st_size:,} B")
    for w in sorted(set(WARN)):
        print("WARN", w)


if __name__ == "__main__":
    main()
