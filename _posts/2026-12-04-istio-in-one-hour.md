---
layout: report
title: "Understanding Istio in One Hour"
title_ko: "Istio 1시간 만에 이해하기"
date: 2026-12-04 07:00:00 +0900
categories: kubernetes
# Post list icon, see _data/post-icons.yml.
icon: kubernetes
tags: [Istio, Envoy, Service mesh, ELB for Envoy, Gateway API, Kubernetes]
report_src: /assets/reports/istio-in-one-hour.html
read_time: false
toc: false
excerpt: "A one-hour study guide to Istio and Envoy for teams without a service mesh, ending with where ELB for Envoy fits and what still needs a mesh."
excerpt_ko: "아직 서비스 메시를 쓰지 않는 분을 위해 Istio와 Envoy를 1시간 분량으로 정리하고, 마지막에 ELB for Envoy가 맡는 자리와 메시가 있어야 하는 자리를 나눠 봤습니다."
---

ELB for Envoy lets you use Envoy's L7 traffic control without running Envoy yourself. If you do not run a service mesh yet, you need to know how Istio and Envoy work before you can judge whether ELB for Envoy is enough or whether you need a mesh too. This post covers, in about an hour, what a service mesh is, Istio's control plane and data plane, Envoy config and xDS, the traffic and security resources, and Gateway API with Envoy Gateway. It ends by separating what ELB for Envoy takes on from what still needs a mesh.
