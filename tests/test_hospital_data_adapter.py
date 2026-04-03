"""
院内数据适配器测试
"""

import json
import os
import sys
import tempfile

from src.hospital_data_adapter import (
    HospitalMetric,
    HospitalDataAdapter,
    MockDataGenerator,
    load_hospital_data,
    generate_mock_data
)


def test_hospital_metric_dataclass():
    """测试 HospitalMetric 数据类"""
    metric = HospitalMetric(
        department="内科",
        metric_name="床位使用率",
        value=92.5,
        period="2024Q1",
        period_start="2024-01-01",
        period_end="2024-03-31",
        source="test",
        unit="%"
    )

    assert metric.department == "内科"
    assert metric.metric_name == "床位使用率"
    assert metric.value == 92.5
    assert metric.period == "2024Q1"

    # 测试 to_dict
    d = metric.to_dict()
    assert d["department"] == "内科"
    assert d["value"] == 92.5

    # 测试 from_dict
    metric2 = HospitalMetric.from_dict(d)
    assert metric2.department == metric.department
    assert metric2.value == metric.value


def test_normalize_metric_name():
    """测试指标名称标准化"""
    adapter = HospitalDataAdapter()

    # 精确匹配
    assert adapter.normalize_metric_name("床位使用率") == "床位使用率"
    assert adapter.normalize_metric_name("床位利用率") == "床位使用率"
    assert adapter.normalize_metric_name("病床使用率") == "床位使用率"

    # 包含关系
    assert adapter.normalize_metric_name("平均住院天数") == "平均住院日"
    assert adapter.normalize_metric_name("门诊人次") == "门诊量"
    assert adapter.normalize_metric_name("急诊人次数") == "急诊量"

    # 未匹配
    assert adapter.normalize_metric_name("未知指标") == "未知指标"


def test_load_from_json():
    """测试从 JSON 文件加载数据"""
    # 创建临时 JSON 文件
    test_data = {
        "metrics": [
            {
                "department": "内科",
                "metric_name": "床位使用率",
                "value": 92.5,
                "period": "2024Q1",
                "source": "test"
            },
            {
                "department": "外科",
                "metric_name": "手术量",
                "value": 580,
                "period": "2024Q1",
                "source": "test"
            }
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        metrics = adapter.load_from_json(temp_path)

        assert len(metrics) == 2
        assert adapter.departments == ["内科", "外科"]
        assert "床位使用率" in adapter.metric_names

        # 验证指标名称标准化
        metric_names_normalized = [m.metric_name for m in metrics]
        assert "床位使用率" in metric_names_normalized
    finally:
        os.unlink(temp_path)


def test_load_from_json_direct_list():
    """测试从直接是列表的 JSON 文件加载数据"""
    test_data = [
        {
            "department": "内科",
            "metric_name": "床位使用率",
            "value": 92.5,
            "period": "2024Q1"
        },
        {
            "department": "外科",
            "metric_name": "手术量",
            "value": 580,
            "period": "2024Q1"
        }
    ]

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        metrics = adapter.load_from_json(temp_path)

        assert len(metrics) == 2
    finally:
        os.unlink(temp_path)


def test_load_from_csv():
    """测试从 CSV 文件加载数据"""
    csv_content = """department,metric_name,value,period,source
内科,床位使用率,92.5,2024Q1,test
外科,手术量,580,2024Q1,test
妇产科,床位使用率,95.2,2024Q1,test
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
        f.write(csv_content)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        metrics = adapter.load_from_csv(temp_path)

        assert len(metrics) == 3
        assert set(adapter.departments) == {"内科", "外科", "妇产科"}
    finally:
        os.unlink(temp_path)


def test_get_metrics_by_department():
    """测试按科室获取指标"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"},
            {"department": "内科", "metric_name": "平均住院日", "value": 8.2, "period": "2024Q1"},
            {"department": "外科", "metric_name": "床位使用率", "value": 88.3, "period": "2024Q1"},
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        adapter.load_from_json(temp_path)

        neike_metrics = adapter.get_metrics_by_department("内科")
        assert len(neike_metrics) == 2

        waike_metrics = adapter.get_metrics_by_department("外科")
        assert len(waike_metrics) == 1
    finally:
        os.unlink(temp_path)


def test_get_value():
    """测试获取特定值"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"},
            {"department": "外科", "metric_name": "床位使用率", "value": 88.3, "period": "2024Q1"},
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        adapter.load_from_json(temp_path)

        # 测试精确匹配
        val = adapter.get_value("内科", "床位使用率", "2024Q1")
        assert val == 92.5

        # 测试标准化匹配（别名）
        val = adapter.get_value("内科", "床位利用率", "2024Q1")
        assert val == 92.5

        # 测试不存在的值
        val = adapter.get_value("内科", "不存在的指标", "2024Q1")
        assert val is None
    finally:
        os.unlink(temp_path)


def test_mock_data_generator():
    """测试模拟数据生成器"""
    generator = MockDataGenerator(seed=42)

    # 生成指定科室和指标的数据
    metrics = generator.generate_metrics(
        departments=["内科", "外科"],
        metrics=["床位使用率", "平均住院日"],
        periods=["2024Q1", "2024Q2"]
    )

    assert len(metrics) == 8  # 2科室 × 2指标 × 2周期

    # 验证数据结构
    for m in metrics:
        assert m.department in ["内科", "外科"]
        assert m.metric_name in ["床位使用率", "平均住院日"]
        assert m.period in ["2024Q1", "2024Q2"]
        assert m.value > 0
        assert m.unit in ["%", "天"]


def test_mock_data_generator_all_departments():
    """测试生成全部科室数据"""
    generator = MockDataGenerator(seed=42)
    metrics = generator.generate_metrics(
        metrics=["床位使用率"],
        periods=["2024Q1"]
    )

    # 应该有所有默认科室
    assert len(metrics) == len(MockDataGenerator.DEPARTMENTS)

    departments_generated = set(m.department for m in metrics)
    for dept in MockDataGenerator.DEPARTMENTS:
        assert dept in departments_generated


def test_mock_data_generator_compliance_bias():
    """测试合规倾向参数"""
    generator = MockDataGenerator(seed=42)

    # 高合规倾向
    high_compliance = generator.generate_metrics(
        departments=["内科"],
        metrics=["床位使用率"],
        periods=["2024Q1"],
        compliance_bias=0.9
    )

    # 低合规倾向
    low_compliance = generator.generate_metrics(
        departments=["内科"],
        metrics=["床位使用率"],
        periods=["2024Q1"],
        compliance_bias=0.3
    )

    # 高合规倾向的值应该更高（床位使用率越高越好）
    assert high_compliance[0].value > low_compliance[0].value


def test_generate_and_save():
    """测试生成并保存数据"""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = os.path.join(tmpdir, "test_metrics.json")

        generator = MockDataGenerator(seed=42)
        generator.generate_and_save(
            output_path,
            departments=["内科"],
            metrics=["床位使用率"],
            periods=["2024Q1"]
        )

        # 验证文件存在
        assert os.path.exists(output_path)

        # 验证文件内容
        with open(output_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        assert "metrics" in data
        assert len(data["metrics"]) == 1
        assert data["metrics"][0]["department"] == "内科"
        assert data["metrics"][0]["metric_name"] == "床位使用率"


def test_load_hospital_data_convenience_function():
    """测试便捷加载函数"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"}
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        metrics = load_hospital_data(temp_path)
        assert len(metrics) == 1
        assert metrics[0].department == "内科"
    finally:
        os.unlink(temp_path)


def test_adapter_to_dict():
    """测试适配器导出"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"}
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        adapter.load_from_json(temp_path)

        d = adapter.to_dict()
        assert "metrics" in d
        assert "departments" in d
        assert "metric_names" in d
        assert "内科" in d["departments"]
    finally:
        os.unlink(temp_path)


def test_get_all_periods():
    """测试获取所有周期"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"},
            {"department": "内科", "metric_name": "床位使用率", "value": 90.2, "period": "2024Q2"},
            {"department": "外科", "metric_name": "床位使用率", "value": 88.3, "period": "2024Q1"},
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        adapter.load_from_json(temp_path)

        periods = adapter.get_all_periods()
        assert set(periods) == {"2024Q1", "2024Q2"}
    finally:
        os.unlink(temp_path)


def test_get_department_summary():
    """测试科室汇总"""
    test_data = {
        "metrics": [
            {"department": "内科", "metric_name": "床位使用率", "value": 92.5, "period": "2024Q1"},
            {"department": "内科", "metric_name": "平均住院日", "value": 8.2, "period": "2024Q1"},
        ]
    }

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(test_data, f)
        temp_path = f.name

    try:
        adapter = HospitalDataAdapter()
        adapter.load_from_json(temp_path)

        summary = adapter.get_department_summary("内科")
        assert summary["department"] == "内科"
        assert summary["metric_count"] == 2
        assert "床位使用率" in summary["metrics"]
        assert "平均住院日" in summary["metrics"]
    finally:
        os.unlink(temp_path)


if __name__ == "__main__":
    # 运行所有测试
    test_hospital_metric_dataclass()
    print("✓ test_hospital_metric_dataclass")

    test_normalize_metric_name()
    print("✓ test_normalize_metric_name")

    test_load_from_json()
    print("✓ test_load_from_json")

    test_load_from_json_direct_list()
    print("✓ test_load_from_json_direct_list")

    test_load_from_csv()
    print("✓ test_load_from_csv")

    test_get_metrics_by_department()
    print("✓ test_get_metrics_by_department")

    test_get_value()
    print("✓ test_get_value")

    test_mock_data_generator()
    print("✓ test_mock_data_generator")

    test_mock_data_generator_all_departments()
    print("✓ test_mock_data_generator_all_departments")

    test_mock_data_generator_compliance_bias()
    print("✓ test_mock_data_generator_compliance_bias")

    test_generate_and_save()
    print("✓ test_generate_and_save")

    test_load_hospital_data_convenience_function()
    print("✓ test_load_hospital_data_convenience_function")

    test_adapter_to_dict()
    print("✓ test_adapter_to_dict")

    test_get_all_periods()
    print("✓ test_get_all_periods")

    test_get_department_summary()
    print("✓ test_get_department_summary")

    print("\n所有测试通过！")