"""
3_cleaner/utils.py — 工具函数
================================

ID 生成、日志配置。
"""

import logging
from pathlib import Path
from typing import List, Optional


# ── 日志 ───────────────────────────────────────────────────────────

def setup_logging(log_level: str = "INFO", log_file: Optional[Path] = None):
    """配置日志，与 Stage0/Stage2 保持一致。"""
    handlers = [logging.StreamHandler()]
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s.%(funcName)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )


# ── ID 生成 ───────────────────────────────────────────────────────

def generate_clean_element_id(block_id: str, seq: Optional[int] = None) -> str:
    """生成 CleanElement 的 element_id。

    规则（与设计文档一致）：
      1:1:       clean_<block_id>
      Split:     clean_<block_id>_<seq>
      Merge:     clean_<first_block_id>_merged

    Args:
        block_id: 来源 BlockInfo 的 block_id。
        seq:      拆分序号（None 表示 1:1 映射）。

    Returns:
        格式化后的 element_id。
    """
    if seq is not None:
        return f"clean_{block_id}_{seq:02d}"
    return f"clean_{block_id}"


def generate_merge_element_id(block_ids: List[str]) -> str:
    """生成 Merge 场景的 element_id。"""
    first = block_ids[0] if block_ids else "unknown"
    return f"clean_{first}_merged"


# ── 路径工具 ─────────────────────────────────────────────────────

def get_clean_output_dir(doc_id: str) -> Path:
    """获取 clean_document.json 的输出目录。"""
    return Path("data") / doc_id


def get_clean_json_path(doc_id: str) -> Path:
    """获取 clean_document.json 的完整路径。"""
    return get_clean_output_dir(doc_id) / "clean_document.json"
