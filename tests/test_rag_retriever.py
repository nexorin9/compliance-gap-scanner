"""
RAG检索模块测试
"""

import pytest
import json
import os
import sys
from pathlib import Path

from src.rag_retriever import RAGRetriever, ClauseEmbedding, create_rag_retriever


class TestClauseEmbedding:
    """ClauseEmbedding数据类测试"""

    def test_create_clause_embedding(self):
        ce = ClauseEmbedding(
            clause_id="test_001",
            clause_number="1.2.3",
            title="测试条款",
            content="这是一个测试条款内容",
            keywords=["测试", "条款"],
            regulation_name="测试法规"
        )

        assert ce.clause_id == "test_001"
        assert ce.clause_number == "1.2.3"
        assert ce.title == "测试条款"
        assert ce.content == "这是一个测试条款内容"
        assert ce.keywords == ["测试", "条款"]
        assert ce.regulation_name == "测试法规"

    def test_get_text_for_embedding(self):
        ce = ClauseEmbedding(
            clause_id="test_001",
            clause_number="1.2.3",
            title="床位使用率",
            content="床位使用率应≥90%",
            keywords=["床位", "使用率"],
            regulation_name="评审标准"
        )

        text = ce.get_text_for_embedding()
        assert "床位使用率" in text
        assert "床位使用率应≥90%" in text
        assert "床位" in text
        assert "使用率" in text

    def test_to_dict_from_dict(self):
        ce = ClauseEmbedding(
            clause_id="test_001",
            clause_number="1.2.3",
            title="测试",
            content="内容",
            keywords=["测试"],
            regulation_name="法规"
        )

        d = ce.to_dict()
        ce2 = ClauseEmbedding.from_dict(d)

        assert ce.clause_id == ce2.clause_id
        assert ce.clause_number == ce2.clause_number
        assert ce.title == ce2.title


class TestRAGRetriever:
    """RAG检索器测试"""

    @pytest.fixture
    def sample_clauses(self):
        """测试用条款数据"""
        return [
            {
                "id": "clause_001",
                "clause_number": "4.2.1",
                "title": "床位使用率要求",
                "content": "三级医院床位使用率应≥90%，平均住院日≤10天",
                "keywords": ["床位使用率", "平均住院日"],
                "regulation_name": "三级医院评审标准"
            },
            {
                "id": "clause_002",
                "clause_number": "4.3.1",
                "title": "感染控制指标",
                "content": "院内感染发生率应<10%，手卫生依从率≥95%",
                "keywords": ["感染", "手卫生"],
                "regulation_name": "院感控制标准"
            },
            {
                "id": "clause_003",
                "clause_number": "5.1.2",
                "title": "处方合格率",
                "content": "处方合格率应达到98%以上，处方合格率是医疗质量重要指标",
                "keywords": ["处方", "合格率"],
                "regulation_name": "医疗质量管理规定"
            }
        ]

    @pytest.fixture
    def retriever(self, tmp_path):
        """创建测试用检索器"""
        db_path = tmp_path / "chroma_test"
        retriever = RAGRetriever(
            model_name="all-MiniLM-L6-v2",
            persist_directory=str(db_path)
        )
        # 不自动初始化，使用BM25模式
        retriever._bm25_index = {}
        retriever._clause_store = {}
        return retriever

    def test_embed_clauses_without_model(self, retriever, sample_clauses):
        """测试无模型情况下的条款向量化"""
        retriever.model = None
        embeddings = retriever.embed_clauses(sample_clauses)

        assert len(embeddings) == 3
        assert all(isinstance(e, ClauseEmbedding) for e in embeddings)
        # 无模型时embedding为None
        assert all(e.embedding is None for e in embeddings)

    def test_bm25_indexing(self, retriever, sample_clauses):
        """测试BM25索引构建"""
        retriever.index_clauses_for_bm25(sample_clauses)

        assert len(retriever._bm25_index) == 3
        assert "clause_001" in retriever._bm25_index
        assert "clause_002" in retriever._bm25_index
        assert "clause_003" in retriever._bm25_index

    def test_bm25_retrieve(self, retriever, sample_clauses):
        """测试BM25检索"""
        retriever.index_clauses_for_bm25(sample_clauses)

        # 检索床位相关
        results = retriever._bm25_retrieve("床位使用率", top_k=2)
        assert len(results) >= 1
        assert results[0]["clause_id"] == "clause_001"

    def test_bm25_retrieve_no_results(self, retriever, sample_clauses):
        """测试BM25检索无结果"""
        retriever.index_clauses_for_bm25(sample_clauses)

        results = retriever._bm25_retrieve("完全不相关的查询", top_k=5)
        assert len(results) == 0

    def test_retrieve_similar_fallback(self, retriever, sample_clauses):
        """测试retrieve_similar降级到BM25"""
        retriever.collection = None
        retriever.model = None
        retriever.index_clauses_for_bm25(sample_clauses)

        results = retriever.retrieve_similar("感染控制", top_k=2)
        assert len(results) >= 1

    def test_get_collection_stats_not_initialized(self, retriever):
        """测试未初始化时的统计信息"""
        retriever.collection = None
        stats = retriever.get_collection_stats()

        assert stats["status"] == "not_initialized"


class TestRAGRetrieverIntegration:
    """RAG检索器集成测试（需要实际模型）"""

    @pytest.fixture
    def sample_clauses(self):
        return [
            {
                "id": "clause_001",
                "clause_number": "4.2.1",
                "title": "床位使用率要求",
                "content": "三级医院床位使用率应≥90%，平均住院日≤10天",
                "keywords": ["床位使用率", "平均住院日"],
                "regulation_name": "三级医院评审标准"
            },
            {
                "id": "clause_002",
                "clause_number": "4.3.1",
                "title": "感染控制指标",
                "content": "院内感染发生率应<10%，手卫生依从率≥95%",
                "keywords": ["感染", "手卫生"],
                "regulation_name": "院感控制标准"
            }
        ]

    def test_full_pipeline_with_bm25(self, tmp_path, sample_clauses):
        """测试完整流程（使用BM25）"""
        db_path = tmp_path / "chroma_integration"
        retriever = RAGRetriever(persist_directory=str(db_path))
        retriever.initialize = lambda: (setattr(retriever, 'model', None), setattr(retriever, 'chroma_client', None), setattr(retriever, 'collection', None))

        # 初始化（降级模式）
        retriever.model = None
        retriever.chroma_client = None
        retriever.collection = None

        # 向量化（无模型）
        embeddings = retriever.embed_clauses(sample_clauses)
        assert len(embeddings) == 2

        # BM25索引
        retriever.index_clauses_for_bm25(sample_clauses)

        # 检索
        results = retriever.retrieve_similar("床位使用率", top_k=5)
        assert len(results) >= 1
        assert results[0]["clause_id"] == "clause_001"

    def test_create_factory_function(self, tmp_path):
        """测试工厂函数"""
        db_path = tmp_path / "chroma_factory"
        retriever = create_rag_retriever(persist_directory=str(db_path))
        assert retriever is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])