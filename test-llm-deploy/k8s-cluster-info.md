# Kubernetes 集群信息

## 集群概览

| 项目               | 值                                       |
| ------------------ | ---------------------------------------- |
| K8s 版本           | v1.28.15                                 |
| 容器运行时         | containerd 1.6.33                        |
| 网络插件（CNI）    | Flannel v0.28.1                          |
| 存储插件（CSI）    | local-path-provisioner v0.0.30（默认 SC）|
| 节点数量           | 1（单节点，master 兼 worker）            |
| 操作系统           | CentOS Linux 7 (Core)                    |
| 内核版本           | 3.10.0-1160.83.1.el7.x86_64             |
| Pod 网段           | 10.244.0.0/16                            |
| Service 网段       | 10.96.0.0/12                             |
| API Server 地址    | https://192.168.0.37:6443                |

## 服务器访问信息

| 项目     | 内网               | 公网                    |
| -------- | ------------------ | ----------------------- |
| IP       | 192.168.0.37       | 14.116.240.84           |
| SSH 端口 | 22                 | 52060                   |
| 用户     | root               | root                    |
| 密码     | AICP@123           | AICP@123                |

```bash
# SSH 连接（公网）
ssh -p 52060 root@14.116.240.84
```

## kubectl 使用

登录服务器后，kubectl 已配置好，可直接使用：

```bash
# 查看节点
kubectl get nodes

# 查看所有 Pod
kubectl get pods -A

# 查看集群信息
kubectl cluster-info
```

## 部署容器服务

### 示例：部署一个 Nginx 服务

```bash
# 创建 Deployment
kubectl create deployment nginx --image=nginx:latest --replicas=1

# 暴露 Service（NodePort 方式）
kubectl expose deployment nginx --type=NodePort --port=80

# 查看分配的 NodePort 端口
kubectl get svc nginx
```

### 通过 YAML 文件部署

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      app: my-app
  template:
    metadata:
      labels:
        app: my-app
    spec:
      containers:
      - name: my-app
        image: your-image:tag
        ports:
        - containerPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: my-app
  namespace: default
spec:
  type: NodePort
  selector:
    app: my-app
  ports:
  - port: 8080
    targetPort: 8080
    nodePort: 30080  # 可选，范围 30000-32767
```

```bash
kubectl apply -f your-app.yaml
```

## 端口映射说明

服务暴露后，通过 NodePort 方式访问时，需注意：

- K8s NodePort 默认范围：**30000-32767**
- 服务器内网可用端口：**80-90**（已做 DNAT 映射到公网 52061-52071）
- 如需外网访问，建议使用 `hostPort` 或 `NodePort` 结合端口转发

| 内网端口 | 公网端口 | 用途建议         |
| -------- | -------- | ---------------- |
| 80       | 52061    | Web 服务 / 网关  |
| 81       | 52062    | 备用服务         |
| 82       | 52063    | 备用服务         |
| 83       | 52064    | 备用服务         |
| 84       | 52065    | 备用服务         |
| 85       | 52066    | 备用服务         |
| 86       | 52067    | 备用服务         |
| 87       | 52068    | 备用服务         |
| 88       | 52069    | 备用服务         |
| 89       | 52070    | 备用服务         |
| 90       | 52071    | 备用服务         |

使用 `hostPort` 映射到 80-90 端口的示例：

```yaml
containers:
- name: my-app
  image: your-image:tag
  ports:
  - containerPort: 8080
    hostPort: 80      # 绑定到宿主机 80 端口，公网通过 52061 访问
```

## 持久化存储（PVC）

已部署 `local-path-provisioner`，默认 StorageClass 为 `local-path`，支持自动创建 PV。

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-data
  namespace: default
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: local-path
  resources:
    requests:
      storage: 5Gi
```

在 Deployment 中挂载：

```yaml
spec:
  containers:
  - name: my-app
    volumeMounts:
    - name: data
      mountPath: /data
  volumes:
  - name: data
    persistentVolumeClaim:
      claimName: my-data
```

> 数据实际存储在宿主机 `/opt/local-path-provisioner/` 目录下。

## 节点加入命令

如需添加新的 worker 节点（token 有效期 24 小时）：

```bash
kubeadm join 192.168.0.37:6443 --token xe1agm.i8ieg1i04o4h6plh \
    --discovery-token-ca-cert-hash sha256:3a20aee67e5380e27bc58116f6f978b808a809a0588873c56e46ef227f5c227b
```

重新生成 token：

```bash
kubeadm token create --print-join-command
```

## 注意事项

1. **镜像拉取**：服务器无法直接访问 Docker Hub，已配置镜像加速（DaoCloud），也可使用以下镜像源：
   - `registry.aliyuncs.com` / `registry.cn-hangzhou.aliyuncs.com`（阿里云）
   - `ccr.ccs.tencentyun.com`（腾讯云）
   - `swr.cn-south-1.myhuaweicloud.com`（华为云）
   - `ghcr.io`（GitHub Container Registry）
2. **单节点集群**：master taint 已移除，Pod 可直接调度到当前节点
3. **存储**：已部署 local-path-provisioner 作为默认 StorageClass，存储路径 `/opt/local-path-provisioner`
