# RTB Bidding System

AWS RTB Fabric是一项专为实时竞价(RTB)广告工作负载设计的全托管服务。该服务帮助广告技术公司通过三个简单步骤，在专用网络上连接合作伙伴(如Amazon Ads、TripleLift等)，实现高容量、低延迟的RTB工作负载运行。

本项目构建了一个简洁高效的实时竞价（RTB）系统，提供了完整的部署方案，用来展示如何使用AWS RTB Fabric服务，包含：
- 🚀 **一键部署脚本** - 自动化AWS资源创建
- 🔗 **RTB Fabric集成** - 专用网络连接配置
- 🧪 **端到端测试** - 完整的RTB工作流验证

## 🚀 特性

- ✅ 完整的RTB协议实现（基于OpenRTB标准）
- ✅ 高并发客户端压测工具
- ✅ 容器化部署（Docker）
- ✅ AWS Auto Scaling Group部署
- ✅ AWS EKS Auto Mode部署
- ✅ 无状态服务设计
- ✅ 自动扩缩容支持

## 📋 项目结构

```
rtb-bidding/
├── server.py                           # RTB服务器端
├── client.py                           # RTB客户端（压测工具）
├── rtb.json                            # RTB请求示例
├── requirements.txt                    # Python依赖
├── Dockerfile                          # Docker镜像构建
└── deployment/
    ├── cloudformation-asg.yaml         # ASG部署模板
    ├── cloudformation-eks.yaml         # EKS部署模板
    ├── eks-deployment-template.yaml    # K8s部署配置
    ├── rbac-template.yaml              # K8s RBAC配置
    ├── deploy-asg.sh                   # ASG一键部署脚本
    ├── deploy-eks.sh                   # EKS一键部署脚本
    ├── cleanup-asg.sh                  # ASG清理脚本
    └── cleanup-eks.sh                  # EKS清理脚本
```

## 🏃 快速开始

### 本地运行

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务器
python server.py

# 启动客户端（新终端）
python client.py -c 10 -d 30
```

### Docker运行

```bash
# 构建镜像
docker build -t rtb-server .

# 运行容器
docker run -p 8080:8080 rtb-server
```

## 📖 AWS 部署指南

### 方式一：Auto Scaling Group 部署（推荐用于生产）

**特点：**
- 基于EC2 + Docker
- 自动扩缩容（CPU > 70%）
- Application Load Balancer
- 成本较低

**部署步骤：**

```bash
cd deployment

# 部署（默认：test, ap-southeast-1）
./deploy-asg.sh

# 自定义前缀和区域
./deploy-asg.sh prod us-east-1

# 指定EC2密钥对
./deploy-asg.sh prod us-east-1 my-key-pair
```

**清理资源：**

```bash
./cleanup-asg.sh prod us-east-1
```

**访问服务：**
```bash
# 获取Load Balancer URL
aws cloudformation describe-stacks \
  --stack-name prod-rtb-asg-stack \
  --region us-east-1 \
  --query 'Stacks[0].Outputs[?OutputKey==`LoadBalancerURL`].OutputValue' \
  --output text

# 测试
curl -X POST http://<LB-URL> -H 'Content-Type: application/json' -d @rtb.json
```

### 方式二：EKS Auto Mode 部署（推荐用于Kubernetes）

**特点：**
- 完全托管的Kubernetes
- EKS Auto Mode（自动节点管理）
- Network Load Balancer
- Horizontal Pod Autoscaler
- 无需管理节点组

**部署步骤：**

```bash
cd deployment

# 部署（默认：test3, us-east-1）
./deploy-eks.sh

# 自定义前缀和区域
./deploy-eks.sh prod us-east-1
```

部署完成后会输出：
- 集群信息
- kubectl 配置命令
- create-responder-gateway 命令（用于创建RTB Fabric端点）

**检查状态：**

```bash
# 查看Pod
kubectl get pods

# 查看Service
kubectl get svc

# 查看节点
kubectl get nodes
```

**清理资源：**

```bash
./cleanup-eks.sh prod us-east-1
```

**访问服务：**
```bash
# 获取NLB地址
kubectl get svc rtb-bid-service-nlb -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'

# 测试
curl -X POST http://<NLB-URL> -H 'Content-Type: application/json' -d @rtb.json
```

### 部署参数说明

**deploy-asg.sh:**
```bash
./deploy-asg.sh [PREFIX] [REGION] [KEY_NAME]
```
- `PREFIX`: 资源前缀（默认：test）
- `REGION`: AWS区域（默认：ap-southeast-1）
- `KEY_NAME`: EC2密钥对名称（可选）

**deploy-eks.sh:**
```bash
./deploy-eks.sh [PREFIX] [REGION]
```
- `PREFIX`: 资源前缀（默认：test3）
- `REGION`: AWS区域（默认：us-east-1）


## 📊 使用说明

### 服务器端

服务器监听8080端口，接收POST请求到 `/bid` 端点：

- 默认70%请求返回BID
- 30%请求返回NO-BID
- 打印所有请求日志

修改 `server.py` 中的 `BID_RATE` 变量可调整比例。

### 客户端

支持高并发压测：

```bash
# 基本用法
python client.py

# 自定义并发数
python client.py -c 100

# 设置运行时长（秒）
python client.py -c 100 -d 60

# 持续运行
python client.py -c 50 -d 0
```

参数说明：
- `-c, --concurrency`: 并发请求数（默认10）
- `-d, --duration`: 持续时间秒数，0表示持续运行（默认0）

## 🏗️ 架构

### Auto Scaling Group架构
```
Internet → ALB → ASG (EC2 + Docker) → ECR
                  ↓
            Auto Scaling (CPU > 70%)
```

### EKS Auto Mode架构
```
Internet → NLB → K8s Service → Pods → ECR
                  ↓                ↓
            Auto Scaling    HPA (CPU > 50%)
            (Managed Nodes)
```

## 🔗 RTB Fabric集成配置

### 1. 创建RTB Fabric Gateway

部署完成后，运行生成的RTB Fabric脚本：

```bash
# EKS部署后会自动生成脚本
./rtb-fabric-script-${PREFIX}.sh
```

该脚本会执行：
1. **创建Responder Gateway**：
```bash
aws rtbfabric create-responder-gateway \
--vpc-id $VPC_ID \
--subnet-ids $SUBNET_IDS \
--security-group-ids $SG_ID1 $SG_ID2 \
--port 8080 \
--protocol HTTP \
--managed-endpoint-configuration '{
  "eksEndpoints": {
    "endpointsResourceName": "rtb-bid-service",
    "endpointsResourceNamespace": "default",
    "clusterApiServerEndpointUri": "$CLUSTER_ENDPOINT",
    "clusterApiServerCaCertificateChain": "$CLUSTER_CA",
    "clusterName": "$CLUSTER_NAME",
    "roleArn": "$ROLE_ARN"
  }
}' \
--region $REGION
```

2. **创建Inbound External Link**：
```bash
aws rtbfabric create-inbound-external-link --gateway-id $GATEWAY_ID \
    --region $REGION \
    --log-settings '{
      "applicationLogs": {
        "sampling": {
          "errorLog": 100,
          "filterLog": 100
        }
      }
    }'
```

### 2. 获取RTB Fabric端点URL

```bash
# 查看创建的Gateway信息
aws rtbfabric describe-responder-gateway --gateway-id $GATEWAY_ID --region $REGION

# 获取Link URL
aws rtbfabric list-inbound-external-links --gateway-id $GATEWAY_ID --region $REGION
```

## 🧪 端到端测试验证

### 1. 修改客户端连接配置

编辑 `client.py` 文件，更新服务器URL：

```python
# 更新这些URL为你的实际端点
SERVER_URL_BID_FABRIC = "https://link-xxxxxx.xxxxxx.gateway.rtbfabric.us-east-1.amazonaws.com/bid"
SERVER_URL_BID_NLB = "http://your-nlb-url:8080/bid"
SERVER_URL_NORTB_FABRIC = "https://link-xxxxxx.xxxxxx.gateway.rtbfabric.us-east-1.amazonaws.com/no_rtb"

# 选择测试端点
SERVER_URL = SERVER_URL_BID_FABRIC  # 测试RTB Fabric
# SERVER_URL = SERVER_URL_BID_NLB   # 测试直连NLB
```

### 2. 运行RTB Fabric测试

**基础功能测试**：
```bash
# 测试RTB Fabric连接
python client.py -c 1 -d 10

# 测试直连NLB（对比）
# 修改client.py中SERVER_URL为SERVER_URL_BID_NLB后运行
python client.py -c 1 -d 10
```

**高并发压测**：
```bash
# RTB Fabric高并发测试
python client.py -c 100 -d 60

# 监控Pod扩容情况
watch -n 2 'kubectl get pods && kubectl get hpa'
```

**持续压测**：
```bash
# 持续运行测试
python client.py -c 50 -d 0
```

### 3. 测试不同端点类型

客户端支持两种请求类型：

**RTB竞价请求** (`/bid`端点)：
```python
# 在client.py中修改generate_request函数
def generate_request():
    return generate_bid_request()  # 使用RTB请求
```

**No-RTB请求** (`/no_rtb`端点)：
```python
# 在client.py中修改generate_request函数  
def generate_request():
    return generate_no_rtb_request()  # 使用No-RTB请求
```

### 4. 监控和验证

**查看RTB Fabric日志**：
```bash
# 查看Gateway日志
aws logs describe-log-groups --log-group-name-prefix "/aws/rtbfabric"

# 实时查看应用日志
kubectl logs -f deployment/rtb-bid-server
```

**监控性能指标**：
```bash
# 查看Pod资源使用
kubectl top pods

# 查看HPA状态
kubectl get hpa rtb-bid-hpa

# 查看服务状态
kubectl get svc rtb-bid-service-nlb
```

**验证RTB Fabric连接**：
```bash
# 检查Gateway状态
aws rtbfabric describe-responder-gateway --gateway-id $GATEWAY_ID --region $REGION

# 检查Link状态
aws rtbfabric list-inbound-external-links --gateway-id $GATEWAY_ID --region $REGION
```

### 5. 性能对比测试

运行以下脚本对比RTB Fabric和直连性能：

```bash
#!/bin/bash
echo "=== RTB Fabric vs Direct Connection Performance Test ==="

echo "Testing RTB Fabric endpoint..."
# 修改client.py使用SERVER_URL_BID_FABRIC
python client.py -c 50 -d 30 > fabric_test.log 2>&1

echo "Testing Direct NLB endpoint..."  
# 修改client.py使用SERVER_URL_BID_NLB
python client.py -c 50 -d 30 > nlb_test.log 2>&1

echo "Results:"
echo "RTB Fabric:" && tail -1 fabric_test.log
echo "Direct NLB:" && tail -1 nlb_test.log
```

## 📊 性能

- 单实例QPS: ~1000
- 支持水平扩展
- 自动扩缩容
- 无状态设计

## 🛠️ 技术栈

- **语言**: Python 3.11
- **框架**: Flask
- **容器**: Docker
- **云平台**: AWS (EC2, EKS, ECR, ALB, NLB, ASG)
- **IaC**: CloudFormation
- **编排**: Kubernetes (EKS Auto Mode)

## 📝 RTB协议

严格遵循OpenRTB协议格式，包含：
- Bid Request: 设备信息、用户信息、广告位信息
- Bid Response: 出价、广告创意、价格
- No-Bid Response: 拒绝竞价原因


## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📄 许可

MIT License
