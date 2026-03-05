# -*- coding: utf-8 -*-

from enum import Enum
from dataclasses import dataclass
from typing import Dict, Any, List


class OperationType(Enum):
    """原子操作类型枚举 - 精简版"""
    ENCODING_CONVERT = "编码转换"
    REGEX_REPLACE = "正则替换"
    TEXT_REPLACE = "文本替换"
    ADD_CONTENT = "添加内容"


@dataclass
class OperationParam:
    """操作参数定义"""
    name: str
    display_name: str
    value: Any
    param_type: str
    required: bool = True
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "value": self.value,
            "param_type": self.param_type,
            "required": self.required,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OperationParam':
        return cls(
            name=data["name"],
            display_name=data.get("display_name", data["name"]),
            value=data["value"],
            param_type=data["param_type"],
            required=data.get("required", True),
            description=data.get("description", "")
        )


@dataclass
class AtomicOperation:
    """原子操作定义"""
    op_id: str
    op_type: OperationType
    display_name: str
    name: str
    description: str
    params: List[OperationParam]
    note: str = ""
    x: int = 0
    y: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "op_id": self.op_id,
            "op_type": self.op_type.value,
            "display_name": self.display_name,
            "name": self.name,
            "description": self.description,
            "params": [p.to_dict() for p in self.params],
            "note": self.note,
            "x": self.x,
            "y": self.y
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AtomicOperation':
        return cls(
            op_id=data["op_id"],
            op_type=OperationType(data["op_type"]),
            display_name=data.get("display_name", data["name"]),
            name=data["name"],
            description=data["description"],
            params=[OperationParam.from_dict(p) for p in data["params"]],
            note=data.get("note", ""),
            x=data.get("x", 0),
            y=data.get("y", 0)
        )
