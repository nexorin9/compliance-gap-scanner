# Compliance Gap Scanner Ledger

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Project Status](https://img.shields.io/badge/status-alpha-orange.svg)](README.md)

Compliance Gap Scanner Ledger — Input regulatory requirement lists, connect to hospital operational data, automatically check compliance gaps and output remediation suggestion lists, support classification by department/indicator, visualization heatmaps and PDF export.

## Features

- **Regulation Parsing Engine**: Supports TXT/MD/DOCX/PDF format regulatory file parsing, automatically extracts clause numbers, content and key indicators
- **Indicator Extraction & Rule Definition**: Extract quantifiable indicators from regulatory clauses, establish indicator-threshold-compliance condition mapping rules
- **RAG Retrieval Module**: Text embedding and vector storage based on sentence-transformers, supports clause similarity retrieval
- **Hospital Data Adapter**: Supports JSON/CSV data loading, provides mock data generator for demo purposes
- **Gap Detection Engine**: Automatically detects compliance gaps, calculates severity scores, distinguishes gap attribution (missing data/non-compliant/standard mismatch)
- **Visualization Reports**: Department-level gap heatmaps, severity distribution histograms, compliance rate bar charts, trend charts
- **PDF Export**: Professional format gap reports, supports per-department export and hospital-wide summary export
- **CLI Commands**: Four subcommands: scan, report, visualize, export
- **FastAPI Service**: REST API endpoints, supports regulation upload, data upload, scan execution, report retrieval
- **Streamlit Frontend**: Web visualization interface, supports file upload and PDF export

## Technical Architecture

```
compliance-gap-scanner/
├── src/
│   ├── regulation_parser.py    # Regulation text parser
│   ├── indicator_extractor.py  # Indicator extraction & rule definition
│   ├── hospital_data_adapter.py # Hospital data adapter
│   ├── rag_retriever.py        # RAG retrieval module
│   ├── gap_detector.py         # Gap detection engine
│   ├── gap_report_generator.py # Gap report generator
│   ├── gap_visualizer.py        # Visualization module
│   ├── pdf_exporter.py         # PDF export module
│   ├── cli.py                  # CLI entry point
│   ├── api.py                  # FastAPI service
│   ├── main.py                 # Project main program
│   ├── config.py               # Configuration management
│   ├── models.py               # Data models
│   ├── logger.py               # Logging module
│   ├── metric_mapper.py        # Indicator mapping
│   ├── version_manager.py      # Regulation version tracking
│   ├── setup_wizard.py         # CLI configuration wizard
│   └── app.py                  # Streamlit frontend
├── data/
│   ├── regulations/            # Regulation files directory
│   └── sample_hospital_metrics.json
├── tests/
├── README.md
└── requirements.txt
```

### Architecture Flowchart

```
┌─────────────────────────────────────────────────────────────────┐
│                    Compliance Gap Scanner                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐    ┌─────────────────┐    ┌───────────────┐ │
│  │  Regulation  │───▶│ regulation_parser │───▶│  Clause List  │ │
│  │  Files       │    │ (Regulation      │    │  (with       │ │
│  │  (TXT/MD/    │    │  Parsing Engine) │    │   indicators)│ │
│  │   PDF/DOCX)  │    └─────────────────┘    └───────┬───────┘ │
│  └──────────────┘                                     │         │
│                                                        ▼         │
│                    ┌─────────────────┐    ┌───────────────┐   │
│                    │ indicator_extractor│───▶│  Indicator   │   │
│                    │   (Extraction)    │    │  Rules       │   │
│                    └─────────────────┘    └───────┬───────┘   │
│                                                    │           │
│  ┌──────────────┐    ┌─────────────────┐          │           │
│  │  Hospital    │───▶│ hospital_data   │          │           │
│  │  Data        │    │    _adapter     │          │           │
│  │  (JSON/CSV)  │    └────────┬────────┘          │           │
│  └──────────────┘             │                   │           │
│                                │                   │           │
│                                ▼                   ▼           │
│                    ┌─────────────────────────────────────┐    │
│                    │           gap_detector              │    │
│                    │         (Gap Detection Engine)      │    │
│                    │  - Indicator Matching               │    │
│                    │  - Threshold Comparison             │    │
│                    │  - Severity Calculation             │    │
│                    └───────────────┬─────────────────────┘    │
│                                    │                           │
│              ┌─────────────────────┼─────────────────────┐    │
│              ▼                     ▼                     ▼     │
│  ┌───────────────────┐  ┌─────────────────┐  ┌──────────────┐  │
│  │ gap_report        │  │ gap_visualizer  │  │ pdf_exporter │  │
│  │ _generator        │  │ (Visualization) │  │ (PDF Export) │  │
│  │ (Report Generator) │  │  - Heatmap      │  │  - Summary   │  │
│  │  - Summary Report  │  │  - Bar Chart    │  │  - Dept PDF  │  │
│  │  - Dept Report     │  │  - Scatter Plot │  │  - Batch     │  │
│  │  - Remediation     │  │  - Dashboard    │  └──────────────┘  │
│  │    Suggestions      │  └─────────────────┘                   │
│  └───────────────────┘                                          │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                      Interface Layer                     │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────────┐ │   │
│  │  │  CLI    │  │ FastAPI │  │Streamlit│  │   RAG       │ │   │
│  │  │ Command │  │   API   │  │  Web    │  │ Vector Search│ │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────────┘ │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Installation

### Requirements

- Python 3.10+
- pip

### Installation Steps

```bash
# Clone the repository
git clone <repository-url>
cd compliance-gap-scanner

# Method 1: Using pip install (recommended)
pip install .

# Method 2: Using pyproject.toml
pip install -e .

# Method 3: Using requirements.txt
pip install -r requirements.txt

# Method 4: Development mode (with testing tools)
pip install -e ".[dev]"
```

### Makefile Quick Commands

The project provides a Makefile for quick access to common commands:

```bash
make install       # Install project and dependencies
make install-dev   # Install project and dev dependencies (includes pytest, ruff, black)
make test          # Run tests
make lint          # Run code checks (ruff)
make format        # Format code (black)
make clean         # Clean build artifacts
make run           # Run scan with sample data
make scan          # Run complete scan process (JSON + HTML + PDF)
make api           # Start API service (uvicorn)
make streamlit     # Start Streamlit frontend
```

### Quick Start (5 Steps for First Scan)

```bash
# Step 1: Install the project
pip install compliance-gap-scanner

# Step 2: Prepare regulation files (sample regulations are in data/regulations/)
# Step 3: Prepare hospital data (sample data is in data/sample_hospital_metrics.json)
# Step 4: Run scan
python -m src scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output

# Step 5: View results
# - Report: output/summary_report.json
# - Visualization: output/dashboard.html
# - PDF: output/gap_report.pdf
```

### CLI Reference

#### scan — Execute Gap Scan

```bash
compliance-gap-scanner scan [OPTIONS]
# or
python -m src scan [OPTIONS]

Options:
  -r, --regulation-dir DIR    Regulation files directory (required)
  -d, --data FILE             Hospital data file path (required)
  -o, --output DIR            Output directory (default: output/)
  -f, --format FORMAT        Output format: json/html/pdf (default: json)
  -c, --config FILE          Config file path
  --verbose                   Show detailed logs
  -h, --help                  Show help

Examples:
  compliance-gap-scanner scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output
  compliance-gap-scanner scan -r data/regulations/ -d data/sample_hospital_metrics.json -o ./output -f html
```

#### report — Generate Report

```bash
compliance-gap-scanner report [OPTIONS]
# or
python -m src report [OPTIONS]

Options:
  -s, --scan-result FILE     Scan result JSON file (required)
  -f, --format FORMAT         Report format: summary/department/remediation/json (default: summary)
  -o, --output DIR            Output directory (default: output/)
  -h, --help                  Show help

Examples:
  compliance-gap-scanner report -s output/scan_result.json -f summary -o ./output
  compliance-gap-scanner report -s output/scan_result.json -f department -o ./output
```

#### visualize — Generate Visualization

```bash
compliance-gap-scanner visualize [OPTIONS]
# or
python -m src visualize [OPTIONS]

Options:
  -s, --scan-result FILE     Scan result JSON file (required)
  -t, --type TYPE            Visualization type: dashboard/heatmap/severity/compliance_rate/attribution (default: dashboard)
  -o, --output FILE          Output HTML file path (default: output/dashboard.html)
  -h, --help                  Show help

Examples:
  compliance-gap-scanner visualize -s output/scan_result.json -t dashboard -o output/dashboard.html
  compliance-gap-scanner visualize -s output/scan_result.json -t heatmap -o output/heatmap.html
```

#### export — Export Files

```bash
compliance-gap-scanner export [OPTIONS]
# or
python -m src export [OPTIONS]

Options:
  -s, --scan-result FILE     Scan result JSON file (required)
  -e, --export-type TYPE     Export type: summary/department/all/combined (default: summary)
  -f, --format FORMAT        File format: pdf/json (default: pdf)
  -o, --output FILE          Output file path (default: output/gap_report.pdf)
  -h, --help                  Show help

Examples:
  compliance-gap-gap-scanner export -s output/scan_result.json -e summary -o output/report.pdf
  compliance-gap-scanner export -s output/scan_result.json -e all -o output/all_departments/
```

#### api — Start API Service

```bash
compliance-gap-scanner api [OPTIONS]
# or
python -m src api [OPTIONS]

Options:
  --host HOST                Listen host (default: 0.0.0.0)
  --port PORT                Listen port (default: 8000)
  --reload                   Enable hot reload (development mode)
  -h, --help                  Show help

Examples:
  compliance-gap-scanner api --host 0.0.0.0 --port 8000
```

#### setup — Configuration Wizard

```bash
compliance-gap-scanner setup [OPTIONS]
# or
python -m src setup [OPTIONS]

Options:
  -p, --project-path DIR     Project root directory path
  -h, --help                 Show help

Examples:
  compliance-gap-scanner setup
  compliance-gap-scanner setup -p /path/to/project
```

### Configuration File

Create `config.yaml` or use `.env` file for configuration:

```yaml
regulation_dir: data/regulations/
data_source: data/sample_hospital_metrics.json
output_dir: output/
vector_db_path: config/chroma_db/
```

Complete configuration example (config.yaml.example):

```yaml
# ============ Business Configuration ============
regulation_dir: data/regulations/
data_source: data/sample_hospital_metrics.json
output_dir: output/

# ============ Vector Database Configuration ============
vector_db:
  persist_directory: config/chroma_db
  collection_name: regulation_clauses

# ============ RAG Retrieval Configuration ============
rag:
  model_name: all-MiniLM-L6-v2
  top_k: 5
  use_bm25_fallback: true

# ============ Logging Configuration ============
logging:
  level: INFO
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file_path: null

# ============ Threshold Override Rules ============
threshold_overrides: []
```

### Configuration Wizard

When using the project for the first time, you can run the interactive configuration wizard to generate a configuration file:

```bash
# Start configuration wizard using the setup subcommand
python -m src setup

# Or run setup_wizard.py directly
python -m src.setup_wizard

# Specify project root directory
python -m src setup -p /path/to/project
```

The configuration wizard will guide you through:
1. Regulation files directory path
2. Hospital operational data file path
3. Output directory path
4. Whether to use OpenAI API
5. Vector model selection (lightweight/high-precision/multilingual)
6. Logging level
7. Chroma vector database path

After configuration is complete, a `config.yaml` file will be generated with suggestions for subsequent use.

## Regulation Data

The project includes three sets of mock regulation data for demonstrating compliance gap scanning:

### Data File Locations

- `data/regulations/grade_review_standards.json` - Grade A Hospital Review Standards (2022 Edition)
- `data/regulations/medical_insurance_rules.json` - Basic Medical Insurance Designated Medical Institution Service Agreement
- `data/regulations/infection_control_standards.json` - Medical Institution Infection Prevention and Control Standards

### Regulation Indicator Statistics

| Regulation File | Number of Clauses | Main Indicator Types |
|-----------------|-------------------|----------------------|
| Grade A Hospital Review Standards | 25 | Bed allocation, staff ratio, medical record quality, surgical safety, patient safety, appointment system, laboratory quality, clinical pathways, pharmacy management |
| Medical Insurance Service Agreement | 20 | Cost control, DRG/DIP management, catalog management, service quality, settlement timeliness |
| Infection Control Standards | 20 | Infection incidence rate, device-related infections, hand hygiene, environmental disinfection, waste management, occupational exposure |

### Adding Custom Regulations

Place your own regulation files (JSON format) in the `data/regulations/` directory. Refer to the example files above for JSON structure. Each regulation clause should include:

- `clause_number`: Clause number
- `title`: Clause title
- `content`: Clause content
- `keywords`: Keyword list
- `indicator`: Associated indicator object (metric_name, threshold, operator, unit, description)

## Project Structure

- `src/regulation_parser.py` - Regulation text parser
- `src/indicator_extractor.py` - Indicator extraction & rule definition
- `src/hospital_data_adapter.py` - Hospital data adapter
- `src/rag_retriever.py` - RAG retrieval module
- `src/gap_detector.py` - Gap detection engine
- `src/gap_report_generator.py` - Gap report generator
- `src/gap_visualizer.py` - Visualization module
- `src/pdf_exporter.py` - PDF export module
- `src/cli.py` - CLI entry point
- `src/api.py` - FastAPI service
- `src/main.py` - Project main program
- `src/config.py` - Configuration management
- `src/models.py` - Data models
- `src/logger.py` - Logging module
- `src/metric_mapper.py` - Indicator mapping
- `src/version_manager.py` - Regulation version tracking
- `src/setup_wizard.py` - CLI configuration wizard
- `src/app.py` - Streamlit frontend

## Troubleshooting

### Regulation Parsing Errors

| Error Message | Possible Cause | Solution |
|--------------|----------------|----------|
| `File does not exist` | Incorrect regulation file path | Check if the file path is correct and if the file exists |
| `Unsupported file format` | Using an unsupported format | Supported formats: .txt, .md, .pdf, .docx |
| `No text content extracted from PDF` | PDF is a scanned image | Try opening with Adobe Reader and saving as text |
| `DOCX file read failed` | File is corrupted | Open with Word and save as a new file |
| `File encoding error` | File is not UTF-8 encoded | Convert encoding to UTF-8 using VS Code or Notepad |
| `No clauses extracted` | Content doesn't match clause format | Ensure regulation content contains clauses in "Article X" format |

### Data Loading Errors

| Error Message | Possible Cause | Solution |
|--------------|----------------|----------|
| `File does not exist` | Incorrect data file path | Check if the file path is correct |
| `JSON file format error` | JSON syntax error | Use JSON validator to check syntax |
| `No valid indicator data found in data file` | Data is empty or malformed | Check if JSON/CSV contains a metrics array |

### Gap Detection Errors

| Error Message | Possible Cause | Solution |
|--------------|----------------|----------|
| `No indicator rules available` | Regulation parsing failed or no clauses | Check if regulation file content was parsed correctly |
| `Hospital data is empty` | Data not loaded | Check if data file was loaded correctly |
| `No department information in hospital data` | Data missing department field | Check if data format includes department field |

### PDF Export Errors

| Error Message | Possible Cause | Solution |
|--------------|----------------|----------|
| `Cannot create output directory` | Path doesn't exist or no write permission | Check if directory exists or change output path |
| `PDF file generation failed` | Insufficient disk space or font issue | Free up disk space, check if Chinese fonts are installed |
| `Font loading failed` | System missing Chinese fonts | Install Chinese fonts (Windows: simhei.ttf) |

### API Service Errors

Error responses from the API follow this format:
```json
{
  "success": false,
  "error": {
    "error_type": "RegulationParseError",
    "message": "Regulation file does not exist",
    "details": {"file_path": "/path/to/file.txt"},
    "suggestion": "Please check if the file exists"
  }
}
```

Common HTTP status codes:
- `400`: Request parameter error (regulation/data parsing failed)
- `404`: Resource not found (regulation ID/data ID/scan ID does not exist)
- `500`: Server internal error

## API Documentation

The FastAPI service provides RESTful endpoints for regulation upload, data upload, scan execution, and report retrieval.

### Starting the API Service

```bash
# Start using CLI
compliance-gap-scanner api

# Or run directly
python -m src api --host 0.0.0.0 --port 8000
```

Service URL: `http://localhost:8000`
API Documentation: `http://localhost:8000/docs` (Swagger UI)

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/upload/regulations` | Upload regulation file |
| POST | `/upload/hospital-data` | Upload hospital data |
| POST | `/scan` | Execute gap scan |
| GET | `/scan/{scan_id}/gaps` | Get gap list |
| GET | `/scan/{scan_id}/report` | Get report summary |
| GET | `/scan/{scan_id}/visualize` | Get visualization HTML |
| POST | `/scan/{scan_id}/export` | Export PDF |

### Usage Examples

#### curl Examples

```bash
# Health check
curl http://localhost:8000/health

# Upload regulation file
curl -X POST http://localhost:8000/upload/regulations \
  -F "file=@data/regulations/grade_review_standards.json"

# Upload hospital data
curl -X POST http://localhost:8000/upload/hospital-data \
  -F "file=@data/sample_hospital_metrics.json"

# Execute scan
curl -X POST "http://localhost:8000/scan?regulation_id=<id>&data_id=<id>"

# Get gap list
curl http://localhost:8000/scan/<scan_id>/gaps

# Get report summary
curl http://localhost:8000/scan/<scan_id>/report

# Get visualization HTML
curl http://localhost:8000/scan/<scan_id>/visualize -o dashboard.html

# Export PDF
curl -X POST http://localhost:8000/scan/<scan_id>/export -o gap_report.pdf
```

#### Python requests Example

```python
import requests

BASE_URL = "http://localhost:8000"

# Health check
response = requests.get(f"{BASE_URL}/health")
print(response.json())

# Upload regulation file
with open("data/regulations/grade_review_standards.json", "rb") as f:
    files = {"file": f}
    response = requests.post(f"{BASE_URL}/upload/regulations", files=files)
    regulation_id = response.json()["regulation_id"]
    print(f"Regulation ID: {regulation_id}")

# Upload hospital data
with open("data/sample_hospital_metrics.json", "rb") as f:
    files = {"file": f}
    response = requests.post(f"{BASE_URL}/upload/hospital-data", files=files)
    data_id = response.json()["data_id"]
    print(f"Data ID: {data_id}")

# Execute scan
response = requests.post(
    f"{BASE_URL}/scan",
    params={"regulation_id": regulation_id, "data_id": data_id}
)
scan_id = response.json()["scan_id"]
print(f"Scan ID: {scan_id}")

# Get gap list
response = requests.get(f"{BASE_URL}/scan/{scan_id}/gaps")
gaps = response.json()["gaps"]
print(f"Found {len(gaps)} gaps")

# Get report summary
response = requests.get(f"{BASE_URL}/scan/{scan_id}/report")
report = response.json()
print(f"Summary: {report['summary']}")

# Export PDF
response = requests.post(f"{BASE_URL}/scan/{scan_id}/export")
with open("gap_report.pdf", "wb") as f:
    f.write(response.content)
print("PDF exported to gap_report.pdf")
```

### Request/Response Formats

#### File Upload Response
```json
{
  "success": true,
  "file_id": "uuid-string",
  "filename": "grade_review_standards.json",
  "upload_time": "2024-01-15T10:30:00"
}
```

#### Scan Response
```json
{
  "success": true,
  "scan_id": "uuid-string",
  "status": "completed",
  "gap_count": 15,
  "department_count": 8
}
```

#### Gap List Response
```json
{
  "success": true,
  "scan_id": "uuid-string",
  "gaps": [
    {
      "gap_id": "uuid-string",
      "metric_name": "Bed Utilization Rate",
      "department": "Internal Medicine",
      "actual_value": 75.5,
      "threshold": 90.0,
      "severity_score": 72,
      "gap_description": "Bed utilization rate is below standard",
      "attribution": "Non-compliant"
    }
  ],
  "total": 15
}
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
