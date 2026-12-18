---
layout: report
title: "Security groups for Pods at scale: EC2 API limits and branch ENIs per node"
title_ko: "Pod 보안 그룹으로 Pod 수백 개를 한 번에 띄울 때: EC2 API 제한과 노드당 branch ENI"
date: 2026-12-18 14:00:00 +0900
categories: networking
# Post list icon, see _data/post-icons.yml.
icon: amazon-eks
tags: [Security groups for Pods, EC2 API throttling, Amazon VPC CNI, Amazon EKS, Karpenter]
report_src: /assets/reports/sgpp-scale-pod-start.html
read_time: false
toc: false
excerpt: "In my Seoul Region tests, starting 400 or 500 Pods with security groups for Pods at once ran into the account's EC2 API limits and some Pods waited 18 to 27 minutes; with raised limits the same runs finished in under a minute. A rollout restart at 50 Pods per node stayed slow, with timing that matches the limit of 54 branch ENIs per node and the 60-second cooldown of a replaced Pod's branch ENI."
excerpt_ko: "서울 리전에서 직접 테스트해 봤는데요, Pod 보안 그룹이 붙은 Pod 400~500개를 한 번에 띄우면 계정의 EC2 API 제한에 걸려 일부 Pod가 18~27분을 기다렸고, 제한을 올리자 1분 안에 끝났습니다. 노드당 Pod 50개에서 rollout restart는 제한을 올린 뒤에도 느렸는데, 시간 패턴이 노드당 branch ENI 한도 54개, 60초 cooldown과 맞아떨어졌습니다."
---

With security groups for Pods, every Pod needs its own branch ENI, which the VPC Resource Controller creates with EC2 API calls. In my Seoul Region tests, starting 400 or 500 such Pods at once was slowed by the account's EC2 API request rate limits for `CreateNetworkInterface` and `CreateNetworkInterfacePermission`: some Pods waited 18 to 27 minutes. After the limits were raised, the same runs finished in under a minute with no throttling. A rollout restart of 500 Pods on 10 nodes stayed slow even with the higher limits. Its timing matches two facts: each m6i.4xlarge holds at most 54 branch ENIs, and a replaced Pod's branch ENI is kept for 60 seconds. Spread over 63 nodes at 7 to 8 Pods per node, the same rollout finished in about a minute, and the next limit to show up was `DeleteNetworkInterface`.
