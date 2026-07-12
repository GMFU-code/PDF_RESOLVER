"""
2_parser/utils.py — 工具函数
================================

通用工具：序列化、ID 生成、日志配置。
"""

import hashlib
import json
import logging
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type, Union

logger = logging.getLogger(__name__)


# ── 日志 ───────────────────────────────────────────────────────────

def setup_logging(log_level: str = "INFO", log_file: Optional[Path] = None):
    """配置日志，与 0_document.py 保持一致。"""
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

def make_block_id(page_no: int, block_seq: int) -> str:
    """生成全局唯一的 block_id。"""
    return f"page_{page_no:03d}_block_{block_seq:03d}"


def make_page_id(page_no: int) -> str:
    """生成 page_id。"""
    return f"page_{page_no:03d}"


def make_image_id(page_no: int, img_seq: int) -> str:
    """生成图片 ID。"""
    return f"img_{page_no:03d}_{img_seq:03d}"


def make_table_id(page_no: int, tbl_seq: int) -> str:
    """生成表格 ID。"""
    return f"tbl_{page_no:03d}_{tbl_seq:03d}"


def make_image_path(doc_id: str, page_no: int, img_seq: int) -> Path:
    """生成图片保存路径（相对于项目根目录）。"""
    return Path("data") / doc_id / "images" / f"page_{page_no:03d}_img_{img_seq:03d}.png"


def make_image_output_dir(doc_id: str) -> Path:
    """生成图片输出目录。"""
    return Path("data") / doc_id / "images"


# ── 序列化 ────────────────────────────────────────────────────────

def dataclass_to_dict(obj: Any) -> Any:
    """递归将 dataclass/Enum 转为可 JSON 序列化的 dict。

    支持:
      - dataclass → dict
      - Enum → value
      - list/tuple → list
      - bytes → str (hex)
      - 其他 → 原样返回
    """
    if is_dataclass(obj) and not isinstance(obj, type):
        result = {}
        for f in fields(obj):
            value = getattr(obj, f.name)
            result[f.name] = dataclass_to_dict(value)
        return result
    elif isinstance(obj, Enum):
        return obj.value
    elif isinstance(obj, (list, tuple)):
        return [dataclass_to_dict(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: dataclass_to_dict(v) for k, v in obj.items()}
    elif isinstance(obj, bytes):
        return obj.hex()  # bytes → hex string
    else:
        return obj


def save_parsed_document(parsed_doc, output_dir: Path):
    """将 ParsedDocument 保存为 JSON。"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "parsed_document.json"

    data = dataclass_to_dict(parsed_doc)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    logger.info(f"ParsedDocument 已保存: {output_path}")
    return output_path


def load_json(json_path: Path) -> dict:
    """加载 JSON 文件。"""
    json_path = Path(json_path)
    if not json_path.exists():
        raise FileNotFoundError(f"文件不存在: {json_path}")
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)
