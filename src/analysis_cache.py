"""
增量分析缓存模块 - 支持增量分析和历史结果缓存
"""
import json
import hashlib
from pathlib import Path
from typing import Optional, Any
import logging

import pandas as pd

logger = logging.getLogger(__name__)


class Cache:
    """分析结果缓存类，支持增量分析"""

    def __init__(self, cache_dir: str = "data/.cache"):
        """
        初始化缓存管理器

        Args:
            cache_dir: 缓存目录路径
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _compute_hash(self, data: pd.DataFrame) -> str:
        """
        计算数据的哈希值，用于标识缓存

        Args:
            data: 输入数据 DataFrame

        Returns:
            哈希字符串（MD5，32位）
        """
        # 按关键列排序后计算哈希，确保相同数据产生相同哈希
        df_sorted = data.sort_values(
            by=['indicator_name', 'period', 'department']
        ).reset_index(drop=True)

        # 使用指标名、周期和数据值计算哈希
        content = df_sorted[['indicator_name', 'period', 'value', 'department']].to_json(
            orient='records', date_format='iso'
        )
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def _get_cache_path(self, cache_hash: str) -> Path:
        """
        获取缓存文件路径

        Args:
            cache_hash: 缓存哈希值

        Returns:
            缓存文件路径
        """
        return self.cache_dir / f"analysis_{cache_hash}.json"

    def save_results(self, results: dict, data_hash: str) -> str:
        """
        保存分析结果到缓存

        Args:
            results: 分析结果字典
            data_hash: 数据哈希值

        Returns:
            缓存文件路径
        """
        cache_path = self._get_cache_path(data_hash)

        # 将结果中的 set 转换为 list（JSON 不支持 set）
        def convert_sets(obj: Any) -> Any:
            if isinstance(obj, set):
                return sorted(list(obj))  # 排序保证一致性
            elif isinstance(obj, dict):
                return {k: convert_sets(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_sets(item) for item in obj]
            return obj

        results_converted = convert_sets(results)

        # 构建缓存数据结构
        cache_data = {
            'data_hash': data_hash,
            'results': results_converted,
            'saved_at': pd.Timestamp.now().isoformat(),
        }

        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)

        logger.info(f"分析结果已缓存: {cache_path}")
        return str(cache_path)

    def load_cached_results(self, data_hash: str) -> Optional[dict]:
        """
        从缓存加载分析结果

        Args:
            data_hash: 数据哈希值

        Returns:
            缓存的分析结果，如果不存在则返回 None
        """
        cache_path = self._get_cache_path(data_hash)

        if not cache_path.exists():
            logger.debug(f"缓存文件不存在: {cache_path}")
            return None

        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)

            logger.info(f"从缓存加载分析结果: {cache_path}")
            return cache_data.get('results')

        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"缓存文件读取失败: {e}")
            return None

    def get_cached_result_for_data(self, data: pd.DataFrame) -> Optional[dict]:
        """
        根据数据计算哈希并尝试加载缓存

        Args:
            data: 输入数据 DataFrame

        Returns:
            缓存的分析结果，如果不存在则返回 None
        """
        data_hash = self._compute_hash(data)
        return self.load_cached_results(data_hash)

    def get_new_periods(
        self,
        old_data: pd.DataFrame,
        new_data: pd.DataFrame
    ) -> tuple[pd.DataFrame, list[str]]:
        """
        获取新增月份的数据

        比较新旧数据，返回新增月份的数据和新增月份列表

        Args:
            old_data: 历史数据 DataFrame
            new_data: 新数据 DataFrame

        Returns:
            (新增数据 DataFrame, 新增月份列表)
        """
        # 获取旧的月份列表
        old_periods = set(old_data['period'].unique()) if 'period' in old_data.columns else set()

        # 获取新的月份列表
        new_periods = set(new_data['period'].unique()) if 'period' in new_data.columns else set()

        # 计算新增的月份
        added_periods = new_periods - old_periods

        logger.info(f"历史月份数: {len(old_periods)}, 新增月份数: {len(added_periods)}")

        if not added_periods:
            return pd.DataFrame(), []

        # 筛选新增月份的数据
        new_periods_list = sorted(list(added_periods))
        new_rows = new_data[new_data['period'].isin(added_periods)]

        return new_rows, new_periods_list

    def clear_cache(self) -> int:
        """
        清除所有缓存文件

        Returns:
            删除的缓存文件数量
        """
        count = 0
        for cache_file in self.cache_dir.glob("analysis_*.json"):
            try:
                cache_file.unlink()
                count += 1
                logger.info(f"已删除缓存: {cache_file}")
            except OSError as e:
                logger.warning(f"删除缓存失败: {cache_file}, {e}")

        logger.info(f"共清除 {count} 个缓存文件")
        return count

    def list_cached_results(self) -> list[dict]:
        """
        列出所有缓存结果

        Returns:
            缓存信息列表
        """
        cached = []
        for cache_file in self.cache_dir.glob("analysis_*.json"):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    cached.append({
                        'file': cache_file.name,
                        'hash': data.get('data_hash', 'unknown'),
                        'saved_at': data.get('saved_at', 'unknown'),
                    })
            except (json.JSONDecodeError, IOError):
                continue

        return cached
