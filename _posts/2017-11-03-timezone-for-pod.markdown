---
title: "Timezone for pod"
date: "2017-11-03 11:14"
# No category (adding one would change the URL); pick the list icon directly.
icon: kubernetes
tags: [Kubernetes, Helm, Time zone, Environment variables]
classes: wide
---

# Setup time zone for helm chart

## values.yaml

```yaml
...
timezone: Asia/Seoul
"deployment.yaml" 변수 추가
...
```

## deployment.yaml

```yaml
...
env:
  - name: TZ
    value: {{ .Values.timezone }}
...
```
