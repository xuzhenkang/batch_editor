# -*- coding: utf-8 -*-

from typing import List, Dict, Any
from dataclasses import dataclass, asdict
from operation import AtomicOperation


@dataclass
class PipelineConnection:
    """流水线连接定义"""
    connection_id: str
    source_op_id: str
    target_op_id: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PipelineConnection':
        return cls(**data)


@dataclass
class PipelineWorkflow:
    """流水线工作流定义"""
    workflow_id: str
    name: str
    description: str
    operations: List[AtomicOperation]
    connections: List[PipelineConnection]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "name": self.name,
            "description": self.description,
            "operations": [op.to_dict() for op in self.operations],
            "connections": [conn.to_dict() for conn in self.connections]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PipelineWorkflow':
        return cls(
            workflow_id=data["workflow_id"],
            name=data["name"],
            description=data["description"],
            operations=[AtomicOperation.from_dict(op) for op in data["operations"]],
            connections=[PipelineConnection.from_dict(conn) for conn in data["connections"]]
        )

