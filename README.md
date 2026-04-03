# 合规差距扫描台账

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Project Status](https://img.shields.io/badge/status-alpha-orange.svg)](README.md)

合规差距扫描台账 — 录入监管法规清单，对接院内运行数据，自动检查合规差距并输出整改建议清单，支持按科室/指标分类、可视化热力图和PDF导出。

## 功能特性

- **法规解析引擎**：支持 TXT/MD/DOCX/PDF 格式法规文件解析，自动提取条款编号、内容和关键指标
- **指标抽取与规则定义**：从法规条款中抽取可量化指标，建立指标-阈值-合规条件映射规则
- **RAG 检索模块**：基于 sentence-transformers 的文本 embedding 和向量存储，支持条款相似度检索
- **院内数据适配器**：支持 JSON/CSV 数据加载，提供模拟数据生成器便于 demo 演示
- **差距判定引擎**：自动判定合规差距，计算严重度评分，区分差距归因（数据缺失/不达标/口径不一致）
- **可视化报告**：科室级差距热力图、严重度分布直方图、合规率柱状图、趋势图
- **PDF 导出**：专业格式差距报告，支持分科室导出和全院汇总导出
- **CLI 命令行**：scan、report、visualize、export 四个子命令
- **FastAPI 服务**：REST API 接口，支持法规上传、数据上传、扫描执行、报告获取
- **Streamlit 前端**：Web 可视化界面，支持上传文件和导出 PDF

## 技术架构

```
compliance-gap-scanner/
├── src/
│   ├── regulation_parser.py    # 法规文本解析器
│   ├── indicator_extractor.py  # 指标抽取与规则定义
│   ├── hospital_data_adapter.py # 院内数据适配器
│   ├── rag_retriever.py        # RAG 检索模块
│   ├── gap_detector.py         # 差距判定引擎
│   ├── gap_report_generator.py # 差距报告生成器
│   ├── gap_visualizer.py        # 可视化模块
│   ├── pdf_exporter.py         # PDF 导出模块
│   ├── cli.py                  # CLI 命令行入口
│   ├── api.py                  # FastAPI 服务
│   ├── main.py                 # 项目主程序
│   ├── config.py               # 配置管理
│   ├── models.py               # 数据模型
│   ├── logger.py               # 日志模块
│   ├── metric_mapper.py        # 指标口径映射
│   ├── version_manager.py      # 法规版本追踪
│   ├── setup_wizard.py         # CLI 配置向导
│   └── app.py                  # Streamlit 前端
├── data/
│   ├── regulations/            # 法规文件目录
│   └── sample_hospital_metrics.json
├── tests/
├── README.md
└── requirements.txt
```

### 架构流程图

```
┌─────────────────────────────────────────────────────────────────┐
│                        合规差距扫描台账                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐    ┌─────────────────┐    ┌───────────────┐ │
│  │  法规文件     │───▶│  regulation_parser │───▶│  条款列表     │ │
│  │  (TXT/MD/    │    │    (法规解析引擎)   │    │  (含指标)     │ │
│  │   PDF/DOCX)  │    └─────────────────┘    └───────┬───────┘ │
│  └──────────────┘                                     │         │
│                                                        ▼         │
│                    ┌─────────────────┐    ┌───────────────┐   │
│                    │ indicator_extractor│───▶│  指标规则     │   │
│                    │   (指标抽取)      │    │  (阈值/条件)   │   │
│                    └─────────────────┘    └───────┬───────┘   │
│                                                    │           │
│  ┌──────────────┐    ┌─────────────────┐          │           │
│  │  院内数据     │───▶│ hospital_data   │          │           │
│  │  (JSON/CSV)  │    │    _adapter      │          │           │
│  └──────────────┘    └────────┬────────┘          │           │
│                                │                   │           │
│                                ▼                   ▼           │
│                    ┌─────────────────────────────────────┐    │
│                    │           gap_detector              │    │
│                    │         (差距判定引擎)               │    │
│                    │  - 指标匹配  - 阈值比较  - 严重度计算  │    │
│                    └───────────────┬─────────────────────┘    │
│                                    │                           │
│              ┌─────────────────────┼─────────────────────┐    │
│              ▼                     ▼                     ▼     │
│  ┌───────────────────┐  ┌─────────────────┐  ┌──────────────┐  │
│  │ gap_report        │  │ gap_visualizer  │  │ pdf_exporter │  │
│  │ _generator        │  │  (可视化模块)    │  │ (PDF导出)    │  │
│  │ (报告生成器)       │  │  - 热力图       │  │  - 汇总PDF   │  │
│  │  - 汇总报告       │  │  - 柱状图       │  │  - 科室PDF   │  │
│  │  - 科室报告       │  │  - 散点图       │  │  - 批量导出   │  │
│  │  - 整改建议       │  │  - Dashboard    │  └──────────────┘  │
│  └───────────────────┘  └─────────────────┘                   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    接口层                                │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────────┐ │   │
│  │  │  CLI    │  │ FastAPI │  │Streamlit│  │   RAG       │ │   │
│  │  │ 命令行   │  │   API   │  │  Web    │  │  向量检索    │ │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────────┘ │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## 安装使用

### 环境要求

- Python 3.10+
- pip

### 安装步骤

```bash
# 克隆仓库
git clone <repository-url>
cd compliance-gap-scanner

# 方法一：使用 pip install（推荐）
pip install .

# 方法二：使用 pyproject.toml
pip install -e .

# 方法三：使用 requirements.txt
pip install -r requirements.txt

# 方法四：开发模式（含测试工具）
pip install -e ".[dev]"
```

### Makefile 快捷命令

项目提供 Makefile，方便快速运行常用命令：

```bash
make install       # 安装项目及依赖
make install-dev   # 安装项目及开发依赖（含 pytest、ruff、black）
make test          # 运行测试
make lint          # 运行代码检查（ruff）
make format        # 格式化代码（black）
make clean         # 清理构建产物
make run           # 使用示例数据运行扫描
make scan          # 运行完整扫描流程（JSON + HTML + PDF）
make api           # 启动 API 服务（uvicorn）
make streamlit     # 启动 Streamlit 前端
```

### 快速开始（5步完成首次扫描）

```bash
# 第1步：安装项目
pip install compliance-gap-scanner

# 第2步：准备法规文件（已有示例法规在 data/regulations/）
# 第3步：准备院内数据（已有示例数据在 data/sample_hospital_metrics.json）
# 第4步：运行扫描
python -m src scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output

# 第5步：查看结果
# - 报告：output/summary_report.json
# - 可视化：output/dashboard.html
# - PDF：output/gap_report.pdf
```

### 命令行参考

#### scan — 执行差距扫描

```bash
compliance-gap-scanner scan [选项]
# 或
python -m src scan [选项]

选项：
  -r, --regulation-dir DIR    法规文件目录（必填）
  -d, --data FILE             院内数据文件路径（必填）
  -o, --output DIR            输出目录（默认：output/）
  -f, --format FORMAT        输出格式：json/html/pdf（默认：json）
  -c, --config FILE          配置文件路径
  --verbose                   显示详细日志
  -h, --help                  显示帮助

示例：
  compliance-gap-scanner scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output
  compliance-gap-scanner scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output -f html
```

#### report — 生成报告

```bash
compliance-gap-scanner report [选项]
# 或
python -m src report [选项]

选项：
  -s, --scan-result FILE     扫描结果JSON文件（必填）
  -f, --format FORMAT         报告格式：summary/department/remediation/json（默认：summary）
  -o, --output DIR            输出目录（默认：output/）
  -h, --help                  显示帮助

示例：
  compliance-gap-scanner report -s output/scan_result.json -f summary -o ./output
  compliance-gap-scanner report -s output/scan_result.json -f department -o ./output
```

#### visualize — 生成可视化

```bash
compliance-gap-scanner visualize [选项]
# 或
python -m src visualize [选项]

选项：
  -s, --scan-result FILE     扫描结果JSON文件（必填）
  -t, --type TYPE            可视化类型：dashboard/heatmap/severity/compliance_rate/attribution（默认：dashboard）
  -o, --output FILE          输出HTML文件路径（默认：output/dashboard.html）
  -h, --help                  显示帮助

示例：
  compliance-gap-scanner visualize -s output/scan_result.json -t dashboard -o output/dashboard.html
  compliance-gap-scanner visualize -s output/scan_result.json -t heatmap -o output/heatmap.html
```

#### export — 导出文件

```bash
compliance-gap-scanner export [选项]
# 或
python -m src export [选项]

选项：
  -s, --scan-result FILE     扫描结果JSON文件（必填）
  -e, --export-type TYPE     导出类型：summary/department/all/combined（默认：summary）
  -f, --format FORMAT        文件格式：pdf/json（默认：pdf）
  -o, --output FILE          输出文件路径（默认：output/gap_report.pdf）
  -h, --help                  显示帮助

示例：
  compliance-gap-gap-scanner export -s output/scan_result.json -e summary -o output/report.pdf
  compliance-gap-scanner export -s output/scan_result.json -e all -o output/all_departments/
```

#### api — 启动API服务

```bash
compliance-gap-scanner api [选项]
# 或
python -m src api [选项]

选项：
  --host HOST                监听主机（默认：0.0.0.0）
  --port PORT                监听端口（默认：8000）
  --reload                   开启热重载（开发模式）
  -h, --help                  显示帮助

示例：
  compliance-gap-scanner api --host 0.0.0.0 --port 8000
```

#### setup — 配置向导

```bash
compliance-gap-scanner setup [选项]
# 或
python -m src setup [选项]

选项：
  -p, --project-path DIR     项目根目录路径
  -h, --help                 显示帮助

示例：
  compliance-gap-scanner setup
  compliance-gap-scanner setup -p /path/to/project
```

### 配置文件

创建 `config.yaml` 或使用 `.env` 文件配置：

```yaml
regulation_dir: data/regulations/
data_source: data/sample_hospital_metrics.json
output_dir: output/
vector_db_path: config/chroma_db/
```

完整配置示例（config.yaml.example）：

```yaml
# ============ 业务配置 ============
regulation_dir: data/regulations/
data_source: data/sample_hospital_metrics.json
output_dir: output/

# ============ 向量数据库配置 ============
vector_db:
  persist_directory: config/chroma_db
  collection_name: regulation_clauses

# ============ RAG 检索配置 ============
rag:
  model_name: all-MiniLM-L6-v2
  top_k: 5
  use_bm25_fallback: true

# ============ 日志配置 ============
logging:
  level: INFO
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file_path: null

# ============ 阈值覆盖规则 ============
threshold_overrides: []
```

### 配置向导

首次使用项目时，可以运行交互式配置向导生成配置文件：

```bash
# 使用 setup 子命令启动配置向导
python -m src setup

# 或直接运行 setup_wizard.py
python -m src.setup_wizard

# 指定项目根目录
python -m src setup -p /path/to/project
```

配置向导会引导您完成以下设置：
1. 法规文件目录路径
2. 院内运行数据文件路径
3. 输出目录路径
4. 是否使用 OpenAI API
5. 向量模型选择（轻量/高精度/多语言）
6. 日志级别
7. Chroma 向量数据库路径

配置完成后会生成 `config.yaml` 文件，并提供后续使用建议。

## 法规数据

本项目内置三套模拟法规数据，用于演示合规差距扫描功能：

### 数据文件位置

- `data/regulations/grade_review_standards.json` - 三级医院评审标准（2022年版）
- `data/regulations/medical_insurance_rules.json` - 基本医疗保险定点医疗机构服务协议
- `data/regulations/infection_control_standards.json` - 医疗机构感染预防与控制规范

### 法规指标统计

| 法规文件 | 条款数 | 主要指标类型 |
|---------|--------|-------------|
| 三级医院评审标准 | 25条 | 床位配置、人员配比、病案质量、手术安全、患者安全、预约诊疗、检验质量、临床路径、药事管理等 |
| 医保服务协议 | 20条 | 费用控制、DRG/DIP管理、目录管理、服务质量、结算及时性等 |
| 院感控制规范 | 20条 | 感染发病率、器械相关感染、手卫生、环境消毒、废物管理、职业暴露等 |

### 添加自定义法规

可将自有法规文件（JSON格式）放入 `data/regulations/` 目录，JSON结构参考上述示例文件。每条法规条款需包含：

- `clause_number`: 条款编号
- `title`: 条款标题
- `content`: 条款内容
- `keywords`: 关键词列表
- `indicator`: 关联指标对象（metric_name, threshold, operator, unit, description）

## 项目结构

- `src/regulation_parser.py` - 法规文本解析器
- `src/indicator_extractor.py` - 指标抽取与规则定义
- `src/hospital_data_adapter.py` - 院内数据适配器
- `src/rag_retriever.py` - RAG 检索模块
- `src/gap_detector.py` - 差距判定引擎
- `src/gap_report_generator.py` - 差距报告生成器
- `src/gap_visualizer.py` - 可视化模块
- `src/pdf_exporter.py` - PDF 导出模块
- `src/cli.py` - CLI 命令行入口
- `src/api.py` - FastAPI 服务
- `src/main.py` - 项目主程序
- `src/config.py` - 配置管理
- `src/models.py` - 数据模型
- `src/logger.py` - 日志模块
- `src/metric_mapper.py` - 指标口径映射
- `src/version_manager.py` - 法规版本追踪
- `src/setup_wizard.py` - CLI 配置向导
- `src/app.py` - Streamlit 前端

## 常见错误排查

### 法规解析错误

| 错误信息 | 可能原因 | 解决建议 |
|---------|---------|---------|
| `文件不存在` | 法规文件路径错误 | 检查文件路径是否正确，文件是否存在 |
| `不支持的文件格式` | 使用了不支持的格式 | 支持格式：.txt, .md, .pdf, .docx |
| `PDF文件中未提取到文本内容` | PDF为扫描件图片 | 尝试用Adobe Reader打开后另存为文本 |
| `DOCX文件读取失败` | 文件已损坏 | 用Word打开后另存为新文件 |
| `文件编码错误` | 文件不是UTF-8编码 | 用VS Code或记事本转换编码为UTF-8 |
| `未提取到条款` | 内容不符合条款格式 | 确保法规内容包含「第X条」格式的条款 |

### 数据加载错误

| 错误信息 | 可能原因 | 解决建议 |
|---------|---------|---------|
| `文件不存在` | 数据文件路径错误 | 检查文件路径是否正确 |
| `JSON文件格式错误` | JSON语法错误 | 用JSON验证工具检查语法 |
| `数据文件中未找到有效的指标数据` | 数据为空或格式错误 | 检查JSON/CSV是否包含metrics数组 |

### 差距检测错误

| 错误信息 | 可能原因 | 解决建议 |
|---------|---------|---------|
| `没有可用的指标规则` | 法规解析失败或无条款 | 检查法规文件内容是否正确解析 |
| `院内数据为空` | 数据未加载 | 检查数据文件是否正确加载 |
| `院内数据中没有科室信息` | 数据缺少department字段 | 检查数据格式是否包含department字段 |

### PDF导出错误

| 错误信息 | 可能原因 | 解决建议 |
|---------|---------|---------|
| `无法创建输出目录` | 路径不存在或无写权限 | 检查目录是否存在，或更换输出路径 |
| `PDF文件生成失败` | 磁盘空间不足或字体问题 | 释放磁盘空间，检查中文字体是否安装 |
| `字体加载失败` | 系统缺少中文字体 | 安装中文字体（Windows: simhei.ttf） |

### API服务错误

API返回的错误响应格式如下：
```json
{
  "success": false,
  "error": {
    "error_type": "RegulationParseError",
    "message": "法规文件不存在",
    "details": {"file_path": "/path/to/file.txt"},
    "suggestion": "请检查文件是否存在"
  }
}
```

常见HTTP状态码：
- `400`：请求参数错误（法规/数据解析失败）
- `404`：资源不存在（法规ID/数据ID/扫描ID不存在）
- `500`：服务器内部错误

## API 文档

FastAPI 服务提供 RESTful 接口，支持法规上传、数据上传、扫描执行、报告获取等功能。

### 启动 API 服务

```bash
# 使用 CLI 启动
compliance-gap-scanner api

# 或直接运行
python -m src api --host 0.0.0.0 --port 8000
```

服务地址：`http://localhost:8000`
API 文档：`http://localhost:8000/docs`（Swagger UI）

### API 接口列表

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/upload/regulations` | 上传法规文件 |
| POST | `/upload/hospital-data` | 上传院内数据 |
| POST | `/scan` | 执行差距扫描 |
| GET | `/scan/{scan_id}/gaps` | 获取差距列表 |
| GET | `/scan/{scan_id}/report` | 获取报告摘要 |
| GET | `/scan/{scan_id}/visualize` | 获取可视化HTML |
| POST | `/scan/{scan_id}/export` | 导出PDF |

### 使用示例

#### curl 示例

```bash
# 健康检查
curl http://localhost:8000/health

# 上传法规文件
curl -X POST http://localhost:8000/upload/regulations \
  -F "file=@data/regulations/grade_review_standards.json"

# 上传院内数据
curl -X POST http://localhost:8000/upload/hospital-data \
  -F "file=@data/sample_hospital_metrics.json"

# 执行扫描
curl -X POST "http://localhost:8000/scan?regulation_id=<id>&data_id=<id>"

# 获取差距列表
curl http://localhost:8000/scan/<scan_id>/gaps

# 获取报告摘要
curl http://localhost:8000/scan/<scan_id>/report

# 获取可视化HTML
curl http://localhost:8000/scan/<scan_id>/visualize -o dashboard.html

# 导出PDF
curl -X POST http://localhost:8000/scan/<scan_id>/export -o gap_report.pdf
```

#### Python requests 示例

```python
import requests

BASE_URL = "http://localhost:8000"

# 健康检查
response = requests.get(f"{BASE_URL}/health")
print(response.json())

# 上传法规文件
with open("data/regulations/grade_review_standards.json", "rb") as f:
    files = {"file": f}
    response = requests.post(f"{BASE_URL}/upload/regulations", files=files)
    regulation_id = response.json()["regulation_id"]
    print(f"Regulation ID: {regulation_id}")

# 上传院内数据
with open("data/sample_hospital_metrics.json", "rb") as f:
    files = {"file": f}
    response = requests.post(f"{BASE_URL}/upload/hospital-data", files=files)
    data_id = response.json()["data_id"]
    print(f"Data ID: {data_id}")

# 执行扫描
response = requests.post(
    f"{BASE_URL}/scan",
    params={"regulation_id": regulation_id, "data_id": data_id}
)
scan_id = response.json()["scan_id"]
print(f"Scan ID: {scan_id}")

# 获取差距列表
response = requests.get(f"{BASE_URL}/scan/{scan_id}/gaps")
gaps = response.json()["gaps"]
print(f"Found {len(gaps)} gaps")

# 获取报告摘要
response = requests.get(f"{BASE_URL}/scan/{scan_id}/report")
report = response.json()
print(f"Summary: {report['summary']}")

# 导出PDF
response = requests.post(f"{BASE_URL}/scan/{scan_id}/export")
with open("gap_report.pdf", "wb") as f:
    f.write(response.content)
print("PDF exported to gap_report.pdf")
```

### 请求/响应格式

#### 上传文件响应
```json
{
  "success": true,
  "file_id": "uuid-string",
  "filename": "grade_review_standards.json",
  "upload_time": "2024-01-15T10:30:00"
}
```

#### 扫描响应
```json
{
  "success": true,
  "scan_id": "uuid-string",
  "status": "completed",
  "gap_count": 15,
  "department_count": 8
}
```

#### 差距列表响应
```json
{
  "success": true,
  "scan_id": "uuid-string",
  "gaps": [
    {
      "gap_id": "uuid-string",
      "metric_name": "床位使用率",
      "department": "内科",
      "actual_value": 75.5,
      "threshold": 90.0,
      "severity_score": 72,
      "gap_description": "床位使用率低于标准",
      "attribution": "数据不达标"
    }
  ],
  "total": 15
}
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |