---
layout: report
title: "Per-instance-size node IP cache (VPC CNI warm IP) with Kyverno"
title_ko: "Kyverno로 노드 크기별 node IP cache(VPC CNI warm IP) 설정하기"
date: 2026-12-03 18:00:00 +0900
categories: kubernetes
# Post list icon, see _data/post-icons.yml.
icon: amazon-eks
tags: [Amazon VPC CNI, Kyverno, Karpenter, Amazon EKS, Security groups for Pods]
report_src: /assets/reports/vpc-cni-warmip-kyverno.html
read_time: false
toc: false
excerpt: "On an EKS cluster where Karpenter mixes instance sizes, I used Kyverno to set per-size WARM_IP_TARGET / MINIMUM_IP_TARGET on aws-node. With only the small nodes lowered to WARM 1 / MIN 3, eight small nodes used 40 subnet IPs instead of 64. In exchange, regular Pods started more slowly when many started at once, and some Kyverno failures and upgrades dropped the values."
excerpt_ko: "Karpenter가 여러 인스턴스 크기를 섞어 띄우는 EKS 클러스터에서 직접 테스트해 봤습니다. Kyverno로 aws-node에 노드 크기별 WARM_IP_TARGET / MINIMUM_IP_TARGET을 넣고 작은 노드만 WARM 1 / MIN 3으로 낮추자 작은 노드 8대의 서브넷 IP가 64개에서 40개로 줄었습니다. 대신 일반 Pod를 한꺼번에 띄울 때 시작이 늦어졌고, Kyverno 장애나 업그레이드 방식에 따라 값이 빠지기도 했습니다."
---

Amazon VPC CNI sets how many IPs each node reserves with environment variables (WARM_IP_TARGET / MINIMUM_IP_TARGET) on the single aws-node DaemonSet, so every node in the cluster gets the same values. I tested the [Kyverno workaround](https://github.com/aws/amazon-vpc-cni-k8s/issues/3630#issuecomment-4461368990) from public issue [#3630](https://github.com/aws/amazon-vpc-cni-k8s/issues/3630) on an EKS cluster where Karpenter mixes instance sizes. Kyverno set the values for each node's size when the aws-node Pod was bound to the node, and with only the small nodes lowered to WARM 1 / MIN 3, eight small nodes used 40 subnet IPs instead of 64. The cost was a slower start when many regular Pods started at once. aws-node fell back to the defaults when Kyverno was unreachable with failurePolicy Ignore or when the policy had no default, and an upgrade that replaced the whole aws-node manifest dropped them too.
