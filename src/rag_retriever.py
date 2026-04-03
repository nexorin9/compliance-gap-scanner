"""
RAG检索模块
基于sentence-transformers的文本embedding和向量存储，支持条款相似度检索
"""

import os
import json
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path

from .logger import get_logger

# 获取模块日志记录器
logger = get_logger(__name__)

# 尝试导入依赖，未安装时提供降级方案
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers 未安装，将使用BM25备选检索")

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("chromadb 未安装，将使用内存存储")


@dataclass
class ClauseEmbedding:
    """条款向量数据类"""
    clause_id: str
    clause_number: str
    title: str
    content: str
    keywords: List[str]
    regulation_name: str
    embedding: Optional[List[float]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClauseEmbedding":
        return cls(**data)

    def get_text_for_embedding(self) -> str:
        """获取用于向量化的文本"""
        parts = [self.title, self.content]
        if self.keywords:
            parts.extend(self.keywords)
        return " ".join(parts)


class RAGRetriever:
    """RAG检索器：条款向量化与相似度检索"""

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        persist_directory: str = "config/chroma_db",
        collection_name: str = "regulation_clauses"
    ):
        """
        初始化RAG检索器

        Args:
            model_name: sentence-transformers模型名称
            persist_directory: Chroma向量数据库持久化目录
            collection_name: Collection名称
        """
        self.model_name = model_name
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.model = None
        self.chroma_client = None
        self.collection = None
        self.logger = get_logger(__name__)

        # BM25备选检索器
        self._bm25_index: Dict[str, List[Tuple[str, float]]] = {}

    def _init_model(self) -> bool:
        """初始化embedding模型"""
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            self.logger.warning("sentence-transformers未安装，将使用BM25备选检索")
            return False

        try:
            self.model = SentenceTransformer(self.model_name)
            self.logger.info(f"已加载embedding模型: {self.model_name}")
            return True
        except Exception as e:
            self.logger.warning(f"无法加载模型 {self.model_name}: {e}")
            return False

    def _init_chroma(self) -> bool:
        """初始化Chroma向量数据库"""
        if not CHROMADB_AVAILABLE:
            self.logger.warning("chromadb未安装，将使用内存存储")
            return False

        try:
            os.makedirs(self.persist_directory, exist_ok=True)
            self.chroma_client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )
            self.collection = self.chroma_client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "法规条款向量存储"}
            )
            self.logger.info(f"已初始化Chroma collection: {self.collection_name}")
            return True
        except Exception as e:
            self.logger.warning(f"无法初始化Chroma: {e}")
            return False

    def initialize(self) -> bool:
        """初始化所有组件"""
        self.logger.info("开始初始化RAG检索器组件")
        model_ok = self._init_model()
        chroma_ok = self._init_chroma()

        if not model_ok and not chroma_ok:
            self.logger.warning("embedding和向量数据库都不可用，将仅使用BM25检索")
            return False

        self.logger.info("RAG检索器初始化完成")
        return True

    def embed_clauses(self, clauses: List[Dict[str, Any]]) -> List[ClauseEmbedding]:
        """
        将条款列表向量化

        Args:
            clauses: 条款列表，每个条款包含 id, clause_number, title, content, keywords

        Returns:
            ClauseEmbedding列表
        """
        clause_embeddings = []

        for clause in clauses:
            ce = ClauseEmbedding(
                clause_id=clause.get("id", ""),
                clause_number=clause.get("clause_number", ""),
                title=clause.get("title", ""),
                content=clause.get("content", ""),
                keywords=clause.get("keywords", []),
                regulation_name=clause.get("regulation_name", "")
            )
            clause_embeddings.append(ce)

        # 批量向量化
        if self.model is not None:
            texts = [ce.get_text_for_embedding() for ce in clause_embeddings]
            embeddings = self.model.encode(texts, show_progress_bar=True)

            for ce, emb in zip(clause_embeddings, embeddings):
                ce.embedding = emb.tolist()

        return clause_embeddings

    def add_clauses_to_collection(self, clause_embeddings: List[ClauseEmbedding]) -> int:
        """
        将条款向量添加到collection

        Args:
            clause_embeddings: ClauseEmbedding列表

        Returns:
            添加的数量
        """
        if self.collection is None:
            self.logger.error("collection未初始化")
            return 0

        ids = []
        documents = []
        metadatas = []
        embeddings = []

        for ce in clause_embeddings:
            ce_id = ce.clause_id or hashlib.md5(
                f"{ce.regulation_name}_{ce.clause_number}".encode()
            ).hexdigest()

            ids.append(ce_id)
            documents.append(ce.get_text_for_embedding())
            metadatas.append({
                "clause_id": ce.clause_id,
                "clause_number": ce.clause_number,
                "title": ce.title,
                "regulation_name": ce.regulation_name,
                "keywords": json.dumps(ce.keywords) if ce.keywords else "[]"
            })

            if ce.embedding is not None:
                embeddings.append(ce.embedding)
            else:
                # 如果没有embedding，使用零向量
                embeddings.append([0.0] * 384)

        try:
            self.collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings if embeddings else None
            )
            self.logger.debug(f"已添加 {len(ids)} 条条款到collection")
            return len(ids)
        except Exception as e:
            self.logger.error(f"添加条款到collection失败: {e}")
            return 0

    def retrieve_similar(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        根据关键词检索最相关的法规条款

        Args:
            query: 查询文本（指标关键词或问题）
            top_k: 返回结果数量
            filter_metadata: 元数据过滤条件

        Returns:
            相关条款列表
        """
        if self.collection is None or self.model is None:
            # 降级到BM25
            return self._bm25_retrieve(query, top_k)

        try:
            # 将查询向量化
            query_embedding = self.model.encode([query])[0].tolist()

            # 执行相似度搜索
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=filter_metadata
            )

            # 格式化结果
            formatted_results = []
            if results and results["ids"]:
                for i, clause_id in enumerate(results["ids"][0]):
                    metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                    distance = results["distances"][0][i] if results["distances"] else 0

                    formatted_results.append({
                        "clause_id": metadata.get("clause_id", clause_id),
                        "clause_number": metadata.get("clause_number", ""),
                        "title": metadata.get("title", ""),
                        "regulation_name": metadata.get("regulation_name", ""),
                        "keywords": json.loads(metadata.get("keywords", "[]")),
                        "relevance_score": 1.0 - distance if distance <= 1.0 else 0.0,
                        "distance": distance
                    })

            return formatted_results

        except Exception as e:
            self.logger.error(f"相似度检索失败: {e}")
            return self._bm25_retrieve(query, top_k)

    def _bm25_retrieve(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        BM25备选检索（当embedding不可用时）
        支持中英文混合检索

        Args:
            query: 查询文本
            top_k: 返回结果数量

        Returns:
            相关条款列表
        """
        if not self._bm25_index:
            self.logger.warning("BM25索引为空，请先调用index_clauses_for_bm25()")
            return []

        # 生成查询的n-gram
        query_ngrams = self._generate_ngrams(query.lower())
        scores: Dict[str, float] = {}

        for clause_id, terms in self._bm25_index.items():
            # 使用子串匹配：对每个索引词，检查是否包含查询n-gram
            score = 0.0
            for term, freq in terms:
                term_lower = term.lower()
                for q_gram in query_ngrams:
                    # 检查查询n-gram是否在条款词中
                    if q_gram in term_lower:
                        score += freq
                    # 同时检查条款词是否在查询中（双向匹配）
                    if term_lower in query.lower():
                        score += freq * 2  # 精确匹配权重更高
            if score > 0:
                scores[clause_id] = score

        # 排序并返回top_k
        sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        results = []
        for clause_id, score in sorted_results:
            # 从原始数据中获取条款详情
            if hasattr(self, '_clause_store') and clause_id in self._clause_store:
                clause_info = self._clause_store[clause_id].copy()
                clause_info["relevance_score"] = score / len(query_ngrams) if query_ngrams else 0
                results.append(clause_info)

        return results

    def _generate_ngrams(self, text: str, min_len: int = 2, max_len: int = 4) -> List[str]:
        """
        生成文本的n-gram列表（用于中文分词）

        Args:
            text: 输入文本
            min_len: 最小n-gram长度
            max_len: 最大n-gram长度

        Returns:
            n-gram列表
        """
        ngrams = []
        text_len = len(text)

        for n in range(min_len, min(max_len + 1, text_len + 1)):
            for i in range(text_len - n + 1):
                ngram = text[i:i+n]
                # 排除纯数字和纯符号，但允许中英文混合和纯中文
                # 注意：isalpha()对中文返回True，所以需要特殊处理
                if ngram.isdigit():
                    continue
                # 如果全是字母（英文），检查是否需要过滤
                if ngram.isalpha() and not any('\u4e00' <= c <= '\u9fff' for c in ngram):
                    # 纯英文n-gram，可能太长，跳过太短的
                    if len(ngram) < 3:
                        continue
                ngrams.append(ngram)

        return ngrams

    def index_clauses_for_bm25(self, clauses: List[Dict[str, Any]]) -> None:
        """
        为BM25检索构建索引（支持中文n-gram）

        Args:
            clauses: 条款列表
        """
        self._bm25_index = {}
        self._clause_store = {}

        for clause in clauses:
            clause_id = clause.get("id", "")
            # 合并标题、内容和关键词
            text = f"{clause.get('title', '')} {clause.get('content', '')}"
            if clause.get("keywords"):
                text += " " + " ".join(clause.get("keywords", []))

            # 生成n-gram并统计词频
            ngrams = self._generate_ngrams(text.lower())
            term_freq: Dict[str, int] = {}
            for ngram in ngrams:
                term_freq[ngram] = term_freq.get(ngram, 0) + 1

            # 存储
            self._bm25_index[clause_id] = [(t, f) for t, f in term_freq.items()]
            self._clause_store[clause_id] = {
                "clause_id": clause_id,
                "clause_number": clause.get("clause_number", ""),
                "title": clause.get("title", ""),
                "content": clause.get("content", ""),
                "regulation_name": clause.get("regulation_name", ""),
                "keywords": clause.get("keywords", [])
            }

        self.logger.info(f"已为 {len(clauses)} 条条款建立BM25索引")

    def get_collection_stats(self) -> Dict[str, Any]:
        """获取collection统计信息"""
        if self.collection is None:
            return {"status": "not_initialized"}

        try:
            count = self.collection.count()
            return {
                "status": "ok",
                "count": count,
                "model": self.model_name if self.model else None,
                "persist_directory": self.persist_directory
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def clear_collection(self) -> bool:
        """清空collection"""
        if self.chroma_client is None:
            return False

        try:
            self.chroma_client.delete_collection(self.collection_name)
            self.collection = self.chroma_client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "法规条款向量存储"}
            )
            self.logger.info(f"已清空collection: {self.collection_name}")
            return True
        except Exception as e:
            self.logger.error(f"清空collection失败: {e}")
            return False


def create_rag_retriever(
    model_name: str = "all-MiniLM-L6-v2",
    persist_directory: str = "config/chroma_db"
) -> RAGRetriever:
    """工厂函数：创建并初始化RAG检索器"""
    retriever = RAGRetriever(
        model_name=model_name,
        persist_directory=persist_directory
    )
    retriever.initialize()
    return retriever


if __name__ == "__main__":
    # 简单测试
    test_logger = get_logger("rag_retriever_test")
    test_logger.info("RAG Retriever 模块测试")
    retriever = create_rag_retriever()

    # 测试条款数据
    test_clauses = [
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

    # 向量化
    embeddings = retriever.embed_clauses(test_clauses)
    test_logger.info(f"向量化完成: {len(embeddings)} 条条款")

    # 添加到collection
    if retriever.collection is not None:
        count = retriever.add_clauses_to_collection(embeddings)
        test_logger.info(f"已添加 {count} 条条款到collection")

    # 建立BM25索引
    retriever.index_clauses_for_bm25(test_clauses)

    # 检索测试
    results = retriever.retrieve_similar("床位使用率", top_k=5)
    test_logger.info(f"检索结果: {len(results)} 条")
    for r in results:
        test_logger.info(f"  - {r.get('title', 'N/A')}: {r.get('relevance_score', 0):.3f}")

    # 统计信息
    stats = retriever.get_collection_stats()
    test_logger.info(f"Collection统计: {stats}")