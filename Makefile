.PHONY: help install install-dev test lint format clean run scan api streamlit

help:
	@echo "合规差距扫描台账 - Makefile"
	@echo ""
	@echo "可用命令:"
	@echo "  make install       安装项目及依赖"
	@echo "  make install-dev  安装项目及开发依赖"
	@echo "  make test         运行测试"
	@echo "  make lint         运行代码检查"
	@echo "  make format      格式化代码"
	@echo "  make clean        清理构建产物"
	@echo "  make run          运行扫描（使用示例数据）"
	@echo "  make scan         运行完整扫描流程"
	@echo "  make api          启动 API 服务"
	@echo "  make streamlit    启动 Streamlit 前端"

install:
	pip install .

install-dev:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

lint:
	ruff check src/ tests/

format:
	black src/ tests/

clean:
	rm -rf build/ dist/ *.egg-info/
	rm -rf src/**/*.pyc src/**/__pycache__
	rm -rf tests/**/*.pyc tests/**/__pycache__
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	rm -rf logs/*.log
	rm -rf output/

run:
	python -m src.main -r data/regulations/ -d data/sample_hospital_metrics.json -o output -f json

scan:
	python -m src.main -r data/regulations/ -d data/sample_hospital_metrics.json -o output -f json html pdf -v

api:
	uvicorn src.api:app --reload --host 0.0.0.0 --port 8000

streamlit:
	streamlit run src/app.py