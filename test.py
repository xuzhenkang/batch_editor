# -*- coding: utf-8 -*-

import os
import re
import json
import chardet
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import time
import copy
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional, Callable
from enum import Enum
import uuid as uuid_module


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


class OperationRegistry:
    """原子操作注册表 - 精简版"""

    @staticmethod
    def get_operation_templates() -> List[AtomicOperation]:
        """获取所有可用的原子操作模板"""
        templates = []

        # 编码转换操作
        templates.append(AtomicOperation(
            op_id="encoding_convert",
            op_type=OperationType.ENCODING_CONVERT,
            display_name="编码转换",
            name="编码转换",
            description="将文件从一种字符编码转换为另一种编码",
            params=[
                OperationParam("src_encoding", "源编码", "auto", "text",
                               description="原文件编码，auto为自动检测"),
                OperationParam("dst_encoding", "目标编码", "utf-8", "text",
                               description="转换后的编码格式")
            ],
            note="解决中文乱码问题"
        ))

        # 正则替换操作
        templates.append(AtomicOperation(
            op_id="regex_replace",
            op_type=OperationType.REGEX_REPLACE,
            display_name="正则替换",
            name="正则替换",
            description="使用正则表达式进行内容替换",
            params=[
                OperationParam("pattern", "正则模式", "", "text",
                               description="用于匹配的正则表达式"),
                OperationParam("replacement", "替换内容", "", "text",
                               description="替换为的内容"),
                OperationParam("ignore_case", "忽略大小写", False, "boolean", False,
                               description="是否忽略大小写"),
                OperationParam("multiline", "多行模式", False, "boolean", False,
                               description="是否启用多行模式")
            ],
            note="支持反向引用\\1、\\g<1>等"
        ))

        # 文本替换操作
        templates.append(AtomicOperation(
            op_id="text_replace",
            op_type=OperationType.TEXT_REPLACE,
            display_name="文本替换",
            name="文本替换",
            description="替换文本中的特定字符串",
            params=[
                OperationParam("old_text", "原字符串", "", "text",
                               description="要替换的文本"),
                OperationParam("new_text", "新字符串", "", "text",
                               description="替换后的文本")
            ],
            note="简单字符串替换"
        ))

        # 添加内容操作
        templates.append(AtomicOperation(
            op_id="add_content",
            op_type=OperationType.ADD_CONTENT,
            display_name="添加内容",
            name="添加内容",
            description="在文本的指定位置添加多行内容",
            params=[
                OperationParam("position_type", "位置类型", "line_number", "list",
                               description="添加位置的方式"),
                OperationParam("position", "位置", "1", "text",
                               description="行号、匹配内容或正则表达式"),
                OperationParam("content", "添加内容", "", "multiline_text",
                               description="要添加的多行文本"),
                OperationParam("location", "添加位置", "after", "list", False,
                               description="在匹配位置之前或之后添加")
            ],
            note="支持按行号、内容匹配、正则匹配添加，可添加到文末"
        ))

        return templates

    @staticmethod
    def create_operation_instance(op_type: OperationType) -> AtomicOperation:
        """创建指定类型的操作实例"""
        templates = OperationRegistry.get_operation_templates()
        for template in templates:
            if template.op_type == op_type:
                new_op = copy.deepcopy(template)
                new_op.op_id = str(uuid_module.uuid4())[:8]
                new_op.display_name = f"{template.display_name}_{new_op.op_id[:4]}"
                new_op.name = f"{template.name}_{new_op.op_id[:4]}"
                return new_op
        raise ValueError(f"未找到操作类型: {op_type}")

    @staticmethod
    def get_param_options(param_name: str) -> List[str]:
        """获取参数选项列表"""
        param_options = {
            "position_type": ["line_number", "content_match", "regex_match", "file_end"],
            "location": ["before", "after"]
        }
        return param_options.get(param_name, [])


class EnhancedPipelineCanvas(tk.Canvas):
    """增强版流水线画布 - 修复连接线点击灵敏度及缺失方法问题"""

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.parent = parent
        # 结构：op_id -> (operation, rect_id, text_id, input_circle, output_circle, hit_box_input, hit_box_output)
        self.operations = {}
        self.connections = {}  # connection_id -> (connection, line_id)
        self.selected_operation = None
        self.selected_connection = None
        self.dragging = False
        self.dragging_connection = False
        self.connection_source = None
        self.temp_line = None
        self.drag_start_x = 0
        self.drag_start_y = 0

        # 画布尺寸
        self.operation_width = 140
        self.operation_height = 70
        self.circle_radius = 8
        self.hit_box_radius = 15  # 扩大点击感应区域半径

        # 设置背景
        self.configure(bg="#f8f9fa", highlightthickness=1, highlightbackground="#dee2e6")

        # 绑定事件
        self.bind("<ButtonPress-1>", self.on_canvas_press)
        self.bind("<B1-Motion>", self.on_canvas_drag)
        self.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.bind("<Double-Button-1>", self.on_canvas_double_click)
        self.bind("<Delete>", self.on_delete_key)

        # 增加悬停效果提示
        self.bind("<Motion>", self.on_canvas_motion)

    def add_operation(self, operation: AtomicOperation):
        """添加操作到画布"""
        x, y = operation.x, operation.y
        if x == 0 and y == 0:
            x = 50 + len(self.operations) * 30
            y = 50 + len(self.operations) * 30

        display_name = operation.display_name

        # 创建操作矩形
        rect_id = self.create_rectangle(
            x, y, x + self.operation_width, y + self.operation_height,
            fill="#e3f2fd", outline="#1976d2", width=2,
            activefill="#bbdefb", activeoutline="#1565c0",
            tags=("operation", f"op_{operation.op_id}", "draggable")
        )

        # 添加操作名称
        text_id = self.create_text(
            x + self.operation_width / 2, y + self.operation_height / 2,
            text=display_name, width=self.operation_width - 20,
            font=("Arial", 9), fill="#0d47a1",
            tags=("operation_text", f"op_{operation.op_id}", "draggable")
        )

        # 计算端口中心坐标
        center_y = y + self.operation_height / 2
        input_x = x
        output_x = x + self.operation_width

        # 添加入口点（左侧）- 绿色
        input_circle = self.create_oval(
            input_x - self.circle_radius, center_y - self.circle_radius,
            input_x + self.circle_radius, center_y + self.circle_radius,
            fill="#4caf50", outline="#388e3c", width=2,
            activefill="#81c784", activeoutline="#66bb6a",
            tags=("input_port", f"op_{operation.op_id}", f"input_{operation.op_id}", "port")
        )

        # 【优化】添加隐形扩大点击区域 (Input)
        hit_box_input = self.create_oval(
            input_x - self.hit_box_radius, center_y - self.hit_box_radius,
            input_x + self.hit_box_radius, center_y + self.hit_box_radius,
            fill="", outline="", width=0,
            tags=("input_port_hit", f"op_{operation.op_id}", f"input_hit_{operation.op_id}", "port_hit")
        )

        # 添加出口点（右侧）- 红色
        output_circle = self.create_oval(
            output_x - self.circle_radius, center_y - self.circle_radius,
            output_x + self.circle_radius, center_y + self.circle_radius,
            fill="#f44336", outline="#d32f2f", width=2,
            activefill="#ef5350", activeoutline="#e53935",
            tags=("output_port", f"op_{operation.op_id}", f"output_{operation.op_id}", "port")
        )

        # 【优化】添加隐形扩大点击区域 (Output)
        hit_box_output = self.create_oval(
            output_x - self.hit_box_radius, center_y - self.hit_box_radius,
            output_x + self.hit_box_radius, center_y + self.hit_box_radius,
            fill="", outline="", width=0,
            tags=("output_port_hit", f"op_{operation.op_id}", f"output_hit_{operation.op_id}", "port_hit")
        )

        # 更新 operations 字典，存储新增的 hit_box ID
        self.operations[operation.op_id] = (
            operation, rect_id, text_id,
            input_circle, output_circle,
            hit_box_input, hit_box_output
        )

        # 绑定操作点击事件
        self.tag_bind(rect_id, "<ButtonPress-1>", lambda e, op_id=operation.op_id: self.on_operation_click(e, op_id))
        self.tag_bind(text_id, "<ButtonPress-1>", lambda e, op_id=operation.op_id: self.on_operation_click(e, op_id))

        # 【优化】绑定输出端口及其隐形区域的点击事件
        self.tag_bind(output_circle, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_output_port_click(e, op_id))
        self.tag_bind(hit_box_output, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_output_port_click(e, op_id))

        # 【优化】绑定输入端口及其隐形区域的点击事件
        self.tag_bind(input_circle, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_input_port_click(e, op_id))
        self.tag_bind(hit_box_input, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_input_port_click(e, op_id))

        # 保存操作位置
        operation.x = x
        operation.y = y

    def on_canvas_motion(self, event):
        """鼠标移动事件 - 改变光标提示"""
        clicked_items = self.find_overlapping(event.x - 5, event.y - 5, event.x + 5, event.y + 5)
        cursor_changed = False

        for item in clicked_items:
            tags = self.gettags(item)
            if "port" in tags or "port_hit" in tags:
                self.config(cursor="crosshair")  # 提示可以连线
                cursor_changed = True
                break

        if not cursor_changed:
            self.config(cursor="arrow")

    def on_operation_click(self, event, op_id):
        """操作点击事件 - 选中并准备拖拽"""
        # 如果正在连线中，点击操作主体不中断连线，除非是目标端口
        if self.dragging_connection:
            return

        self.selected_operation = op_id
        self.selected_connection = None
        self.cleanup_connection_drag()
        self.dragging = True
        self.drag_start_x = event.x
        self.drag_start_y = event.y

        # 高亮显示选中的操作
        self.highlight_selected_operation(op_id)

        # 通知父组件
        if hasattr(self.parent, 'on_operation_selected'):
            self.parent.on_operation_selected(op_id)

        # 将焦点设置到画布
        self.focus_set()

    def on_output_port_click(self, event, op_id):
        """输出端口点击事件 - 开始创建连接"""
        self.connection_source = op_id
        self.dragging_connection = True
        self.selected_operation = None
        self.selected_connection = None

        # 获取输出端口实际位置
        source_x, source_y = self.get_port_position(op_id, "output")

        # 创建临时连接线
        if self.temp_line:
            self.delete(self.temp_line)

        self.temp_line = self.create_line(
            source_x, source_y, event.x, event.y,
            arrow=tk.LAST, fill="#2196f3", width=2, dash=(4, 2),
            tags=("temp_connection")
        )

        # 高亮输出端口
        if op_id in self.operations:
            _, _, _, _, output_circle, _, _ = self.operations[op_id]
            self.itemconfig(output_circle, fill="#ff9800", outline="#f57c00", width=3)

        return "break"

    def on_input_port_click(self, event, op_id):
        """输入端口点击事件 - 完成创建连接"""
        if self.dragging_connection and self.connection_source and self.connection_source != op_id:
            self.create_connection(self.connection_source, op_id)
        return "break"

    def create_connection(self, source_op_id: str, target_op_id: str):
        """创建连接"""
        existing_connection = False
        for conn_id, (conn, _) in self.connections.items():
            if conn.source_op_id == source_op_id and conn.target_op_id == target_op_id:
                existing_connection = True
                break

        if existing_connection:
            self.cleanup_connection_drag()
            return

        connection_id = str(uuid_module.uuid4())[:8]
        source_x, source_y = self.get_port_position(source_op_id, "output")
        target_x, target_y = self.get_port_position(target_op_id, "input")

        line_id = self.create_line(
            source_x, source_y, target_x, target_y,
            arrow=tk.LAST, fill="#37474f", width=2,
            tags=("connection", f"conn_{connection_id}")
        )

        self.tag_bind(line_id, "<ButtonPress-1>",
                      lambda e, conn_id=connection_id: self.on_connection_click(e, conn_id))

        connection = PipelineConnection(
            connection_id=connection_id,
            source_op_id=source_op_id,
            target_op_id=target_op_id
        )

        self.connections[connection_id] = (connection, line_id)

        if hasattr(self.parent, 'add_connection_to_workflow'):
            self.parent.add_connection_to_workflow(connection)

        self.cleanup_connection_drag()

        source_name = "未知操作"
        target_name = "未知操作"
        if hasattr(self.parent, 'current_workflow') and self.parent.current_workflow:
            for op in self.parent.current_workflow.operations:
                if op.op_id == source_op_id: source_name = op.display_name
                if op.op_id == target_op_id: target_name = op.display_name

        if hasattr(self.parent, 'log'):
            self.parent.log(f"创建连接：{source_name} -> {target_name}")

    def on_connection_click(self, event, connection_id):
        """连接线点击事件 - 选中连接"""
        if self.dragging_connection:
            return

        self.selected_connection = connection_id
        self.selected_operation = None
        self.cleanup_connection_drag()

        # 高亮显示选中的连接
        self.highlight_selected_connection(connection_id)

        # 通知父组件
        if hasattr(self.parent, 'on_connection_selected'):
            self.parent.on_connection_selected(connection_id)

        self.focus_set()

    def on_canvas_press(self, event):
        """画布点击事件 - 优化检测顺序，修复 tag 未定义问题"""
        clicked_items = self.find_overlapping(event.x - 5, event.y - 5, event.x + 5, event.y + 5)

        item_clicked = False

        # 优先检测是否点击了端口（包括隐形区域）
        for item in clicked_items:
            tags = self.gettags(item)

            # 检查输出端口
            if "output_port" in tags or "output_port_hit" in tags:
                for tag in tags:
                    if tag.startswith("op_"):
                        op_id = tag[3:]
                        self.on_output_port_click(event, op_id)
                        item_clicked = True
                        break
                if item_clicked: break

            # 检查输入端口
            elif "input_port" in tags or "input_port_hit" in tags:
                for tag in tags:
                    if tag.startswith("op_"):
                        op_id = tag[3:]
                        if self.dragging_connection and self.connection_source and self.connection_source != op_id:
                            self.create_connection(self.connection_source, op_id)
                            item_clicked = True
                        else:
                            # 如果不是连线状态，点击输入端口视为点击操作
                            self.on_operation_click(event, op_id)
                            item_clicked = True
                        break
                if item_clicked: break

            # 检查连接线
            elif any(tag.startswith("conn_") for tag in tags):
                for tag in tags:
                    if tag.startswith("conn_"):
                        connection_id = tag[5:]
                        self.on_connection_click(event, connection_id)
                        item_clicked = True
                        break
                if item_clicked: break

            # 检查操作主体 (排除端口)
            elif any(tag.startswith("op_") for tag in tags) and not any(
                    "port" in t for t in tags) and "draggable" in tags:
                for tag in tags:
                    if tag.startswith("op_"):
                        op_id = tag[3:]
                        if op_id in self.operations:
                            self.on_operation_click(event, op_id)
                            item_clicked = True
                            break
                if item_clicked: break

        if not item_clicked:
            # 点击了空白区域，清除选择
            self.selected_operation = None
            self.selected_connection = None
            self.cleanup_connection_drag()

            # 重置所有高亮
            for _, (_, rect_id, _, _, _, _, _) in self.operations.items():
                self.itemconfig(rect_id, outline="#1976d2", width=2)
            for _, (_, line_id) in self.connections.items():
                self.itemconfig(line_id, fill="#37474f", width=2)

            # 通知父组件清除选择
            if hasattr(self.parent, 'clear_selection'):
                self.parent.clear_selection()

            self.focus_set()

    def on_canvas_drag(self, event):
        """画布拖拽事件"""
        if self.dragging and self.selected_operation:
            dx = event.x - self.drag_start_x
            dy = event.y - self.drag_start_y
            self.drag_start_x = event.x
            self.drag_start_y = event.y

            if self.selected_operation in self.operations:
                # 解包时注意增加了两个 hit_box (共7个元素)
                operation, rect_id, text_id, input_circle, output_circle, hit_in, hit_out = self.operations[
                    self.selected_operation]

                # 移动所有图形元素（包括隐形区域）
                self.move(rect_id, dx, dy)
                self.move(text_id, dx, dy)
                self.move(input_circle, dx, dy)
                self.move(output_circle, dx, dy)
                self.move(hit_in, dx, dy)
                self.move(hit_out, dx, dy)

                # 更新操作位置
                operation.x += dx
                operation.y += dy

                # 更新所有相关连接线
                self.update_connections_for_operation(self.selected_operation)

        elif self.dragging_connection and self.temp_line:
            # 更新临时连接线位置
            source_x, source_y = self.get_port_position(self.connection_source, "output")
            self.coords(self.temp_line, source_x, source_y, event.x, event.y)

    def on_canvas_release(self, event):
        """鼠标释放事件 - 增大检测范围"""
        if self.dragging_connection and self.temp_line:
            # 【优化】将检测范围从 10 扩大到 20，更容易捕捉到端口
            clicked_items = self.find_overlapping(event.x - 20, event.y - 20, event.x + 20, event.y + 20)

            for item in clicked_items:
                tags = self.gettags(item)
                # 同时检查可见端口和隐形区域
                if "input_port" in tags or "input_port_hit" in tags:
                    for tag2 in tags:
                        if tag2.startswith("op_"):
                            op_id = tag2[3:]
                            if op_id != self.connection_source:
                                self.create_connection(self.connection_source, op_id)
                                return
                    break

            # 在空白区域释放，取消连接创建
            self.cleanup_connection_drag()

        self.dragging = False

    def cleanup_connection_drag(self):
        """清理连接拖拽状态"""
        if self.temp_line:
            self.delete(self.temp_line)
            self.temp_line = None

        # 重置端口颜色
        for op_id, (_, _, _, input_circle, output_circle, _, _) in self.operations.items():
            self.itemconfig(input_circle, fill="#4caf50", outline="#388e3c", width=2)
            self.itemconfig(output_circle, fill="#f44336", outline="#d32f2f", width=2)

        self.dragging_connection = False
        self.connection_source = None

    def highlight_selected_operation(self, op_id):
        """高亮显示选中的操作"""
        for other_op_id, (_, rect_id, _, _, _, _, _) in self.operations.items():
            if other_op_id == op_id:
                self.itemconfig(rect_id, outline="#f44336", width=3)
            else:
                self.itemconfig(rect_id, outline="#1976d2", width=2)

    def highlight_selected_connection(self, connection_id):
        """高亮显示选中的连接"""
        for conn_id, (_, line_id) in self.connections.items():
            if conn_id == connection_id:
                self.itemconfig(line_id, fill="#f44336", width=3)
            else:
                self.itemconfig(line_id, fill="#37474f", width=2)

    def get_port_position(self, op_id, port_type):
        """获取端口位置"""
        if op_id not in self.operations:
            return (0, 0)

        # 解包包含 hit_box 的元组
        operation, rect_id, text_id, input_circle, output_circle, _, _ = self.operations[op_id]

        if port_type == "input":
            coords = self.coords(input_circle)
        else:
            coords = self.coords(output_circle)

        x = (coords[0] + coords[2]) / 2
        y = (coords[1] + coords[3]) / 2
        return (x, y)

    def update_connections_for_operation(self, op_id):
        """更新与操作相关的所有连接线"""
        connections_to_update = []

        for connection_id, (connection, line_id) in self.connections.items():
            if connection.source_op_id == op_id or connection.target_op_id == op_id:
                connections_to_update.append((connection, line_id))

        for connection, line_id in connections_to_update:
            source_x, source_y = self.get_port_position(connection.source_op_id, "output")
            target_x, target_y = self.get_port_position(connection.target_op_id, "input")
            self.coords(line_id, source_x, source_y, target_x, target_y)

    def on_canvas_double_click(self, event):
        """双击画布"""
        clicked_items = self.find_overlapping(event.x - 3, event.y - 3, event.x + 3, event.y + 3)

        for item in clicked_items:
            tags = self.gettags(item)
            for tag in tags:
                # 排除端口，只响应操作主体
                if tag.startswith("op_") and "port" not in tags:
                    op_id = tag[3:]
                    if hasattr(self.parent, 'edit_operation'):
                        self.parent.edit_operation(op_id)
                    return
                elif tag.startswith("conn_"):
                    connection_id = tag[5:]
                    if hasattr(self.parent, 'edit_connection'):
                        self.parent.edit_connection(connection_id)
                    return

    def on_delete_key(self, event):
        """删除键事件"""
        if self.selected_operation:
            if hasattr(self.parent, 'delete_selected_operation'):
                self.parent.delete_selected_operation()
        elif self.selected_connection:
            if hasattr(self.parent, 'delete_selected_connection'):
                self.parent.delete_selected_connection()

    def remove_operation(self, op_id: str):
        """从画布移除操作"""
        if op_id in self.operations:
            # 删除所有相关的图形对象 (现在是 7 个元素：0:data, 1:rect, 2:text, 3:in, 4:out, 5:hit_in, 6:hit_out)
            for i in range(1, 7):
                self.delete(self.operations[op_id][i])

            # 删除相关连接
            connections_to_remove = []
            for connection_id, (connection, line_id) in self.connections.items():
                if connection.source_op_id == op_id or connection.target_op_id == op_id:
                    self.delete(line_id)
                    connections_to_remove.append(connection_id)

            # 从字典中移除
            for connection_id in connections_to_remove:
                del self.connections[connection_id]

            del self.operations[op_id]

            # 更新选择状态
            self.selected_operation = None
            self.selected_connection = None

    def remove_connection(self, connection_id: str):
        """从画布移除连接"""
        if connection_id in self.connections:
            _, line_id = self.connections[connection_id]
            self.delete(line_id)
            del self.connections[connection_id]
            self.selected_connection = None

    def clear(self):
        """清空画布"""
        self.delete("all")
        self.operations.clear()
        self.connections.clear()
        self.selected_operation = None
        self.selected_connection = None
        self.cleanup_connection_drag()

    def add_connection(self, source_op_id: str, target_op_id: str):
        """添加连接线（供外部调用）"""
        if source_op_id in self.operations and target_op_id in self.operations:
            # 检查是否已存在相同连接
            for connection_id, (conn, _) in self.connections.items():
                if conn.source_op_id == source_op_id and conn.target_op_id == target_op_id:
                    return None

            # 获取端口位置
            source_x, source_y = self.get_port_position(source_op_id, "output")
            target_x, target_y = self.get_port_position(target_op_id, "input")

            # 创建连接 ID
            connection_id = str(uuid_module.uuid4())[:8]

            # 创建连接线
            line_id = self.create_line(
                source_x, source_y, target_x, target_y,
                arrow=tk.LAST, fill="#37474f", width=2,
                tags=("connection", f"conn_{connection_id}")
            )

            # 绑定点击事件
            self.tag_bind(line_id, "<ButtonPress-1>",
                          lambda e, conn_id=connection_id: self.on_connection_click(e, conn_id))

            # 创建连接对象
            connection = PipelineConnection(
                connection_id=connection_id,
                source_op_id=source_op_id,
                target_op_id=target_op_id
            )

            self.connections[connection_id] = (connection, line_id)

            return connection_id
        return None


class OperationExecutor:
    """操作执行器"""

    def __init__(self, log_callback: Callable = None):
        self.log_callback = log_callback or (lambda msg: None)

    def execute_operation(self, operation: AtomicOperation, file_data: Dict[str, Any],
                          context: Dict[str, Any]) -> Dict[str, Any]:
        """执行单个操作"""
        result = copy.deepcopy(file_data)

        try:
            if operation.op_type == OperationType.ENCODING_CONVERT:
                result = self._execute_encoding_convert(operation, result)
            elif operation.op_type == OperationType.REGEX_REPLACE:
                result = self._execute_regex_replace(operation, result)
            elif operation.op_type == OperationType.TEXT_REPLACE:
                result = self._execute_text_replace(operation, result)
            elif operation.op_type == OperationType.ADD_CONTENT:
                result = self._execute_add_content(operation, result)
            else:
                self.log_callback(f"未实现的操作类型: {operation.op_type}")
        except Exception as e:
            self.log_callback(f"操作 {operation.display_name} 执行失败: {str(e)}")
            raise

        return result

    def _get_param_value(self, operation: AtomicOperation, param_name: str) -> Any:
        """获取参数值"""
        for param in operation.params:
            if param.name == param_name:
                return param.value
        return None

    def _execute_encoding_convert(self, operation: AtomicOperation, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行编码转换"""
        src_encoding = self._get_param_value(operation, "src_encoding")
        dst_encoding = self._get_param_value(operation, "dst_encoding")

        content = file_data.get("content", "")
        if isinstance(content, bytes):
            if src_encoding == "auto":
                result = chardet.detect(content)
                src_encoding = result["encoding"] or "utf-8"
            try:
                content = content.decode(src_encoding, errors="ignore")
            except:
                content = content.decode("utf-8", errors="ignore")

        file_data["content"] = content.encode(dst_encoding, errors="ignore")
        return file_data

    def _execute_regex_replace(self, operation: AtomicOperation, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行正则替换"""
        pattern = self._get_param_value(operation, "pattern")
        replacement = self._get_param_value(operation, "replacement")
        ignore_case = self._get_param_value(operation, "ignore_case")
        multiline = self._get_param_value(operation, "multiline")

        flags = 0
        if ignore_case:
            flags |= re.IGNORECASE
        if multiline:
            flags |= re.MULTILINE

        content = file_data.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")

        try:
            compiled_pattern = re.compile(pattern, flags)
            new_content = compiled_pattern.sub(replacement, content)
            file_data["content"] = new_content
        except re.error as e:
            self.log_callback(f"正则表达式错误: {str(e)}")

        return file_data

    def _execute_text_replace(self, operation: AtomicOperation, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行文本替换"""
        old_text = self._get_param_value(operation, "old_text")
        new_text = self._get_param_value(operation, "new_text")

        content = file_data.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")

        new_content = content.replace(old_text, new_text)
        file_data["content"] = new_content
        return file_data

    def _execute_add_content(self, operation: AtomicOperation, file_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行添加内容操作"""
        position_type = self._get_param_value(operation, "position_type")
        position = self._get_param_value(operation, "position")
        content_to_add = self._get_param_value(operation, "content")
        location = self._get_param_value(operation, "location")

        file_content = file_data.get("content", "")
        if isinstance(file_content, bytes):
            file_content = file_content.decode("utf-8", errors="ignore")

        lines = file_content.splitlines(keepends=True)

        if position_type == "file_end":
            # 添加到文末
            lines.append(content_to_add + " ")
        elif position_type == "line_number":
            try:
                line_num = int(position) - 1
                if 0 <= line_num <= len(lines):
                    if location == "before":
                        lines.insert(line_num, content_to_add + " ")
                    else:
                        lines.insert(line_num + 1, content_to_add + " ")
            except ValueError:
                self.log_callback(f"无效的行号: {position}")
        elif position_type == "content_match":
            for i, line in enumerate(lines):
                if position in line:
                    if location == "before":
                        lines.insert(i, content_to_add + " ")
                    else:
                        lines.insert(i + 1, content_to_add + " ")
                    break
        elif position_type == "regex_match":
            try:
                pattern = re.compile(position)
                for i, line in enumerate(lines):
                    if pattern.search(line):
                        if location == "before":
                            lines.insert(i, content_to_add + " ")
                        else:
                            lines.insert(i + 1, content_to_add + " ")
                        break
            except re.error as e:
                self.log_callback(f"正则表达式错误: {str(e)}")

        new_content = ''.join(lines)
        file_data["content"] = new_content
        return file_data


class ResizablePanel(ttk.Frame):
    """可调整大小的面板"""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.bind("<Configure>", self.on_configure)

    def on_configure(self, event):
        """配置变化事件"""
        self.update_idletasks()


class PipelineOrchestrator:
    """流水线编排器主界面 - 优化版"""

    def __init__(self, root):
        self.root = root
        self.root.title("文档处理流水线编排系统 v4.0")
        self.root.geometry("1400x900")

        self.current_workflow = None
        self.is_running = False
        self.output_dir = os.path.expanduser("~")
        self.selected_files = []

        # 创建界面
        self.create_widgets()

        # 绑定键盘事件
        self.root.bind("<Delete>", self.on_delete_key)

        # 创建默认工作流
        self.create_default_workflow()

    def create_default_workflow(self):
        """创建默认工作流"""
        self.new_workflow()

        # 修改工作流名称
        if self.current_workflow:
            self.current_workflow.name = "默认工作流"
            self.current_workflow.description = "编码转换->正则替换->文本替换的示例流程"

            self.log("已创建默认工作流")
            self.log("使用说明:")
            self.log("1. 点击操作的红色输出端口开始创建连接")
            self.log("2. 拖拽到目标操作的绿色输入端口完成连接")
            self.log("3. 拖动操作可以调整位置")
            self.log("4. 选中操作或连接后按Delete键删除")

    def create_widgets(self):
        # 主框架
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)

        # 菜单栏
        menu_frame = ttk.Frame(main_frame)
        menu_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 5))

        ttk.Button(menu_frame, text="新建流程", command=self.new_workflow).grid(row=0, column=0, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="保存流程", command=self.save_workflow).grid(row=0, column=1, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="加载流程", command=self.load_workflow).grid(row=0, column=2, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="执行流程", command=self.execute_workflow).grid(row=0, column=3, padx=2,
                                                                                    sticky=tk.W)
        # 注意：添加文件按钮现在主要作为快捷方式，主要操作在左侧列表区，但保留此处方便使用
        ttk.Button(menu_frame, text="添加文件", command=self.add_files).grid(row=0, column=4, padx=2, sticky=tk.W)

        ttk.Label(menu_frame, text="输出目录:").grid(row=0, column=5, padx=(20, 2), sticky=tk.W)
        self.output_var = tk.StringVar(value=self.output_dir)
        output_entry = ttk.Entry(menu_frame, textvariable=self.output_var, width=30)
        output_entry.grid(row=0, column=6, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="浏览", command=self.select_output_dir).grid(row=0, column=7, padx=2, sticky=tk.W)

        # === 重构左侧面板：包含文件列表和操作库 ===
        left_main_panel = ttk.Frame(main_frame)
        left_main_panel.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        left_main_panel.columnconfigure(0, weight=1)
        # 文件列表占固定高度或较小权重，操作库占剩余空间
        left_main_panel.rowconfigure(0, weight=0)
        left_main_panel.rowconfigure(1, weight=1)

        # 1. 文件列表区域
        file_frame = ttk.LabelFrame(left_main_panel, text="待处理文件列表", padding="5")
        file_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        file_frame.columnconfigure(0, weight=1)

        # 文件操作按钮行
        f_btn_frame = ttk.Frame(file_frame)
        f_btn_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 2))
        ttk.Button(f_btn_frame, text="添加", command=self.add_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(f_btn_frame, text="移除选中", command=self.remove_selected_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(f_btn_frame, text="清空", command=self.clear_file_list).pack(side=tk.LEFT, padx=2)

        self.file_count_label = ttk.Label(f_btn_frame, text="共 0 个文件")
        self.file_count_label.pack(side=tk.RIGHT)

        # 文件列表框
        self.file_listbox = tk.Listbox(file_frame, height=6, selectmode=tk.EXTENDED)
        f_scroll = ttk.Scrollbar(file_frame, orient=tk.VERTICAL, command=self.file_listbox.yview)
        self.file_listbox.configure(yscrollcommand=f_scroll.set)
        self.file_listbox.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        f_scroll.grid(row=1, column=1, sticky=(tk.N, tk.S))

        # 2. 原子操作库区域 (原 left_panel 内容)
        op_panel = ttk.LabelFrame(left_main_panel, text="原子操作库 (4 种)", padding="5")
        op_panel.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        op_panel.columnconfigure(0, weight=1)
        op_panel.rowconfigure(0, weight=1)

        operation_list_frame = ttk.Frame(op_panel)
        operation_list_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        operation_list_frame.columnconfigure(0, weight=1)
        operation_list_frame.rowconfigure(0, weight=1)

        self.operation_listbox = tk.Listbox(operation_list_frame, height=10)
        op_scrollbar = ttk.Scrollbar(operation_list_frame, orient=tk.VERTICAL, command=self.operation_listbox.yview)
        self.operation_listbox.configure(yscrollcommand=op_scrollbar.set)
        self.operation_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        op_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        templates = OperationRegistry.get_operation_templates()
        for template in templates:
            self.operation_listbox.insert(tk.END, template.display_name)
        self.operation_listbox.bind("<Double-Button-1>", self.on_operation_double_click)

        btn_frame = ttk.Frame(op_panel)
        btn_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        btn_frame.columnconfigure(0, weight=1)
        ttk.Button(btn_frame, text="添加选中操作", command=self.add_selected_operation).grid(row=0, column=0, pady=2,
                                                                                             sticky=tk.W + tk.E)
        ttk.Button(btn_frame, text="删除选中操作", command=self.delete_selected_operation).grid(row=1, column=0, pady=2,
                                                                                                sticky=tk.W + tk.E)
        ttk.Button(btn_frame, text="编辑选中操作", command=self.edit_selected_operation).grid(row=2, column=0, pady=2,
                                                                                              sticky=tk.W + tk.E)

        # 中间画布区域 (Row 1, Col 1)
        canvas_frame = ttk.LabelFrame(main_frame, text="流水线编排画布", padding="5")
        canvas_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.canvas = EnhancedPipelineCanvas(canvas_frame, bg="white")
        self.canvas.parent = self
        self.canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        canvas_scrollbar_x = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        canvas_scrollbar_y = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=canvas_scrollbar_x.set, yscrollcommand=canvas_scrollbar_y.set)
        canvas_scrollbar_x.grid(row=1, column=0, sticky=(tk.W, tk.E))
        canvas_scrollbar_y.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # 右侧属性面板 (Row 1, Col 2)
        right_panel = ResizablePanel(main_frame)
        right_panel.grid(row=1, column=2, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(0, weight=1)

        property_label_frame = ttk.LabelFrame(right_panel, text="属性与执行", padding="10")
        property_label_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        property_label_frame.columnconfigure(0, weight=1)
        property_label_frame.rowconfigure(0, weight=1)

        property_canvas = tk.Canvas(property_label_frame, highlightthickness=0)
        prop_scrollbar = ttk.Scrollbar(property_label_frame, orient=tk.VERTICAL, command=property_canvas.yview)
        self.property_frame = ttk.Frame(property_canvas)
        property_canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        prop_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        property_canvas.configure(yscrollcommand=prop_scrollbar.set)
        property_canvas.create_window((0, 0), window=self.property_frame, anchor=tk.NW)
        self.property_frame.bind("<Configure>",
                                 lambda e: property_canvas.configure(scrollregion=property_canvas.bbox("all")))

        self.show_property_hint()

        # 底部日志区域 (Row 2)
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="5")
        log_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.S), pady=(5, 0))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        log_button_frame = ttk.Frame(log_frame)
        log_button_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 2))
        ttk.Button(log_button_frame, text="清空日志", command=self.clear_logs, width=10).pack(side=tk.LEFT, padx=2)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, wrap=tk.NONE)
        self.log_text.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.rowconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)

        # 进度条 (Row 3)
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))

        # 设置主框架行权重，确保中间区域可伸缩
        main_frame.rowconfigure(1, weight=1)

    def clear_logs(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
        self.log("日志已清空")

    def show_property_hint(self):
        """显示属性面板提示"""
        for widget in self.property_frame.winfo_children():
            widget.destroy()

        ttk.Label(self.property_frame, text="选择一个操作或连接",
                  font=("Arial", 10)).pack(pady=20)
        ttk.Label(self.property_frame, text="以查看和编辑属性",
                  font=("Arial", 10)).pack(pady=5)

    def on_operation_double_click(self, event):
        """双击操作列表"""
        selection = self.operation_listbox.curselection()
        if selection:
            self.add_selected_operation()

    def add_selected_operation(self):
        """添加选中的操作"""
        selection = self.operation_listbox.curselection()
        if selection:
            index = selection[0]
            templates = OperationRegistry.get_operation_templates()
            if index < len(templates):
                template = templates[index]
                operation = OperationRegistry.create_operation_instance(template.op_type)

                if self.current_workflow is None:
                    self.new_workflow()

                self.current_workflow.operations.append(operation)
                self.canvas.add_operation(operation)
                self.log(f"添加操作: {operation.display_name}")

    def delete_selected_operation(self):
        """删除选中的操作"""
        if self.canvas.selected_operation and self.current_workflow:
            op_id = self.canvas.selected_operation
            op_name = ""
            for op in self.current_workflow.operations:
                if op.op_id == op_id:
                    op_name = op.display_name
                    break

            if messagebox.askyesno("确认删除", f"确定要删除操作 '{op_name}' 吗？"):
                # 从工作流中移除
                self.current_workflow.operations = [
                    op for op in self.current_workflow.operations if op.op_id != op_id
                ]
                # 从连接中移除
                self.current_workflow.connections = [
                    conn for conn in self.current_workflow.connections
                    if conn.source_op_id != op_id and conn.target_op_id != op_id
                ]
                # 从画布中移除
                self.canvas.remove_operation(op_id)
                self.log(f"删除操作: {op_name}")
                self.show_property_hint()

    def delete_selected_connection(self):
        """删除选中的连接"""
        if self.canvas.selected_connection and self.current_workflow:
            connection_id = self.canvas.selected_connection
            if messagebox.askyesno("确认删除", "确定要删除这个连接吗？"):
                # 从工作流中移除
                self.current_workflow.connections = [
                    conn for conn in self.current_workflow.connections
                    if conn.connection_id != connection_id
                ]
                # 从画布中移除
                self.canvas.remove_connection(connection_id)
                self.log(f"删除连接")
                self.show_property_hint()

    def edit_selected_operation(self):
        """编辑选中的操作"""
        if self.canvas.selected_operation and self.current_workflow:
            op_id = self.canvas.selected_operation
            self.edit_operation(op_id)

    def on_operation_selected(self, op_id):
        """操作被选中"""
        self.edit_operation(op_id)

    def on_connection_selected(self, connection_id):
        """连接被选中"""
        self.edit_connection(connection_id)

    def clear_selection(self):
        """清除选择"""
        self.show_property_hint()

    def add_connection_to_workflow(self, connection: PipelineConnection):
        """添加连接到工作流"""
        if self.current_workflow:
            # 检查是否已存在
            for conn in self.current_workflow.connections:
                if (conn.source_op_id == connection.source_op_id and
                        conn.target_op_id == connection.target_op_id):
                    return

            self.current_workflow.connections.append(connection)

            # 查找操作名称用于日志
            source_name = "未知"
            target_name = "未知"
            for op in self.current_workflow.operations:
                if op.op_id == connection.source_op_id:
                    source_name = op.display_name
                if op.op_id == connection.target_op_id:
                    target_name = op.display_name

            self.log(f"创建连接: {source_name} -> {target_name}")

    def edit_operation(self, op_id: str):
        """编辑操作 - 支持显示名称和备注"""
        if not self.current_workflow:
            return

        # 查找操作
        operation = None
        for op in self.current_workflow.operations:
            if op.op_id == op_id:
                operation = op
                break

        if operation:
            # 清除属性面板
            for widget in self.property_frame.winfo_children():
                widget.destroy()

            # 创建编辑表单
            row = 0

            # 操作标题
            ttk.Label(self.property_frame, text=f"编辑操作",
                      font=("Arial", 12, "bold")).grid(row=row, column=0, columnspan=2, pady=(0, 10))
            row += 1

            # 显示名称
            ttk.Label(self.property_frame, text="显示名称:").grid(
                row=row, column=0, sticky=tk.W, padx=5, pady=2)
            display_name_var = tk.StringVar(value=operation.display_name)
            display_name_entry = ttk.Entry(self.property_frame, textvariable=display_name_var, width=20)
            display_name_entry.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 备注
            ttk.Label(self.property_frame, text="备注:").grid(
                row=row, column=0, sticky=tk.W, padx=5, pady=2)
            note_var = tk.StringVar(value=operation.note)
            note_entry = ttk.Entry(self.property_frame, textvariable=note_var, width=20)
            note_entry.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 分隔线
            ttk.Separator(self.property_frame, orient='horizontal').grid(
                row=row, column=0, columnspan=2, sticky=tk.W + tk.E, pady=10)
            row += 1

            # 操作类型
            ttk.Label(self.property_frame, text=f"类型: {operation.op_type.value}").grid(
                row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 描述
            ttk.Label(self.property_frame, text=f"描述: {operation.description}",
                      wraplength=250, justify=tk.LEFT).grid(
                row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 分隔线
            ttk.Separator(self.property_frame, orient='horizontal').grid(
                row=row, column=0, columnspan=2, sticky=tk.W + tk.E, pady=10)
            row += 1

            # 参数标题
            ttk.Label(self.property_frame, text="参数配置:",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=5)
            row += 1

            # 创建参数输入控件
            entry_widgets = {}
            for param in operation.params:
                # 参数标签
                param_label = param.display_name
                if param.description:
                    param_label = f"{param.display_name} ({param.description})"

                ttk.Label(self.property_frame, text=param_label + ":").grid(
                    row=row, column=0, sticky=tk.W, padx=5, pady=2)

                # 根据参数类型创建控件
                if param.param_type == "boolean":
                    var = tk.BooleanVar(value=param.value)
                    widget = ttk.Checkbutton(self.property_frame, variable=var)
                    widget.var = var
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
                elif param.param_type == "list":
                    # 获取参数选项
                    param_options = OperationRegistry.get_param_options(param.name)

                    widget = ttk.Combobox(self.property_frame, values=param_options, width=12)
                    widget.set(param.value)
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
                elif param.param_type == "multiline_text":
                    # 创建多行文本框框架
                    text_frame = ttk.Frame(self.property_frame)
                    text_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)

                    # 多行文本框
                    text_widget = tk.Text(text_frame, height=5, width=14)
                    scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
                    text_widget.configure(yscrollcommand=scrollbar.set)

                    text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
                    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

                    text_widget.insert(1.0, str(param.value))
                    widget = text_widget
                else:
                    # 普通文本框
                    widget = ttk.Entry(self.property_frame, width=14)
                    widget.insert(0, str(param.value))
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)

                entry_widgets[param.name] = widget
                row += 1

            # 连接信息标题
            ttk.Separator(self.property_frame, orient='horizontal').grid(
                row=row, column=0, columnspan=2, sticky=tk.W + tk.E, pady=10)
            row += 1

            ttk.Label(self.property_frame, text="连接信息:",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=5)
            row += 1

            # 查找输入连接
            input_connections = []
            output_connections = []
            for conn in self.current_workflow.connections:
                if conn.target_op_id == op_id:
                    input_connections.append(conn)
                if conn.source_op_id == op_id:
                    output_connections.append(conn)

            if input_connections:
                ttk.Label(self.property_frame, text="输入连接:").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1
                for conn in input_connections:
                    # 查找源操作名称
                    source_op = None
                    for op in self.current_workflow.operations:
                        if op.op_id == conn.source_op_id:
                            source_op = op
                            break
                    if source_op:
                        ttk.Label(self.property_frame, text=f" ← {source_op.display_name}").grid(
                            row=row, column=0, columnspan=2, sticky=tk.W, padx=15, pady=1)
                        row += 1

            if output_connections:
                ttk.Label(self.property_frame, text="输出连接:").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1
                for conn in output_connections:
                    # 查找目标操作名称
                    target_op = None
                    for op in self.current_workflow.operations:
                        if op.op_id == conn.target_op_id:
                            target_op = op
                            break
                    if target_op:
                        ttk.Label(self.property_frame, text=f" → {target_op.display_name}").grid(
                            row=row, column=0, columnspan=2, sticky=tk.W, padx=15, pady=1)
                        row += 1

            if not input_connections and not output_connections:
                ttk.Label(self.property_frame, text="暂无连接").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1

            # 位置信息
            ttk.Separator(self.property_frame, orient='horizontal').grid(
                row=row, column=0, columnspan=2, sticky=tk.W + tk.E, pady=10)
            row += 1

            ttk.Label(self.property_frame, text=f"位置: ({operation.x}, {operation.y})").grid(
                row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 保存按钮
            def save_parameters():
                # 更新显示名称
                operation.display_name = display_name_var.get()
                operation.note = note_var.get()

                # 更新参数
                for param_name, widget in entry_widgets.items():
                    for param in operation.params:
                        if param.name == param_name:
                            if param.param_type == "boolean":
                                param.value = widget.var.get()
                            elif param.param_type == "multiline_text":
                                param.value = widget.get(1.0, tk.END).strip()
                            elif hasattr(widget, 'get'):
                                param.value = widget.get()
                            break

                # 更新画布显示
                if op_id in self.canvas.operations:
                    self.canvas.itemconfig(self.canvas.operations[op_id][2],
                                           text=operation.display_name)

                self.log(f"更新操作: {operation.display_name}")
                self.edit_operation(op_id)  # 重新加载界面

            ttk.Button(self.property_frame, text="保存", command=save_parameters).grid(
                row=row, column=0, columnspan=2, pady=10)

    def edit_connection(self, connection_id: str):
        """编辑连接"""
        if not self.current_workflow:
            return

        # 查找连接
        connection = None
        for conn in self.current_workflow.connections:
            if conn.connection_id == connection_id:
                connection = conn
                break

        if connection:
            # 清除属性面板
            for widget in self.property_frame.winfo_children():
                widget.destroy()

            # 查找操作名称
            source_op = None
            target_op = None
            for op in self.current_workflow.operations:
                if op.op_id == connection.source_op_id:
                    source_op = op
                if op.op_id == connection.target_op_id:
                    target_op = op

            # 创建编辑表单
            row = 0
            ttk.Label(self.property_frame, text="编辑连接",
                      font=("Arial", 12, "bold")).grid(row=row, column=0, columnspan=2, pady=5)
            row += 1

            if source_op and target_op:
                ttk.Label(self.property_frame, text=f"从: {source_op.display_name}").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1
                ttk.Label(self.property_frame, text=f"到: {target_op.display_name}").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1

                if source_op.note:
                    ttk.Label(self.property_frame, text=f"源备注: {source_op.note}",
                              wraplength=250, justify=tk.LEFT, foreground="gray").grid(
                        row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                    row += 1

                if target_op.note:
                    ttk.Label(self.property_frame, text=f"目标备注: {target_op.note}",
                              wraplength=250, justify=tk.LEFT, foreground="gray").grid(
                        row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                    row += 1

                ttk.Label(self.property_frame, text=f"连接ID: {connection_id[:8]}...").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1

            # 删除按钮
            def delete_connection():
                self.delete_selected_connection()

            ttk.Button(self.property_frame, text="删除连接", command=delete_connection).grid(
                row=row, column=0, columnspan=2, pady=10)

    def new_workflow(self):
        """新建工作流"""
        workflow_id = str(uuid_module.uuid4())[:8]
        self.current_workflow = PipelineWorkflow(
            workflow_id=workflow_id,
            name=f"工作流_{workflow_id}",
            description="新建的工作流程",
            operations=[],
            connections=[]
        )
        self.canvas.clear()
        self.log(f"新建工作流: {self.current_workflow.name}")
        self.show_property_hint()

    def save_workflow(self):
        """保存工作流"""
        if not self.current_workflow:
            messagebox.showwarning("警告", "没有可保存的工作流!")
            return

        # 更新操作位置
        for op_id, (operation, _, _, _, _, _, _) in self.canvas.operations.items():
            for i, op in enumerate(self.current_workflow.operations):
                if op.op_id == op_id:
                    self.current_workflow.operations[i] = operation
                    break

        file_path = filedialog.asksaveasfilename(
            title="保存工作流",
            defaultextension=".json",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )

        if file_path:
            data = self.current_workflow.to_dict()
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self.log(f"工作流已保存: {file_path}")
                messagebox.showinfo("成功", "工作流保存成功!")
            except Exception as e:
                messagebox.showerror("错误", f"保存失败: {str(e)}")
                self.log(f"保存失败: {str(e)}")

    def load_workflow(self):
        """加载工作流"""
        file_path = filedialog.askopenfilename(
            title="加载工作流",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                self.current_workflow = PipelineWorkflow.from_dict(data)
                self.canvas.clear()

                # 添加操作到画布
                for operation in self.current_workflow.operations:
                    self.canvas.add_operation(operation)

                # 添加连接
                for connection in self.current_workflow.connections:
                    self.canvas.add_connection(connection.source_op_id, connection.target_op_id)

                self.log(f"工作流已加载: {file_path}")
                self.show_property_hint()

            except Exception as e:
                messagebox.showerror("错误", f"加载工作流失败: {str(e)}")
                self.log(f"加载失败: {str(e)}")

    def add_files(self):
        """添加文件并更新列表"""
        files = filedialog.askopenfilenames(
            title="选择文本文件",
            filetypes=[("文本文件", "*.txt;*.sql;*.sh;*.yml;*.yaml;*.ini;*.csv;*.log;*.json;*.xml;*.conf;*.md;*.html;*.htm;*.cfg;*.py;*.java;"), ("所有文件", "*.*")]
        )
        if files:
            added_count = 0
            for f in files:
                if f not in self.selected_files:
                    self.selected_files.append(f)
                    # 列表显示：文件名 (完整路径)
                    display_name = f"{os.path.basename(f)} ({f})"
                    self.file_listbox.insert(tk.END, display_name)
                    added_count += 1
            self._update_file_count()
            self.log(f"成功添加 {added_count} 个文件，当前共 {len(self.selected_files)} 个文件")

    def remove_selected_files(self):
        """移除选中的文件"""
        selection = self.file_listbox.curselection()
        if not selection:
            messagebox.showwarning("提示", "请先在列表中选择一个或多个要移除的文件")
            return

        if messagebox.askyesno("确认移除", f"确定要移除选中的 {len(selection)} 个文件吗？"):
            # 逆序删除以保持索引正确
            for index in reversed(selection):
                if 0 <= index < len(self.selected_files):
                    self.file_listbox.delete(index)
                    del self.selected_files[index]

            self._update_file_count()
            self.log("已移除选中的文件")

    def clear_file_list(self):
        """清空文件列表"""
        if not self.selected_files:
            return
        if messagebox.askyesno("确认清空", "确定要清空所有已选文件吗？"):
            self.file_listbox.delete(0, tk.END)
            self.selected_files.clear()
            self._update_file_count()
            self.log("文件列表已清空")

    def _update_file_count(self):
        """更新文件计数标签"""
        count = len(self.selected_files)
        self.file_count_label.config(text=f"共 {count} 个文件")

    def select_output_dir(self):
        """选择输出目录"""
        dir_path = filedialog.askdirectory(title="选择输出目录")
        if dir_path:
            self.output_dir = dir_path
            self.output_var.set(dir_path)
            self.log(f"输出目录设置为: {dir_path}")

    def execute_workflow(self):
        """执行工作流"""
        if not self.current_workflow:
            messagebox.showwarning("警告", "没有可执行的工作流!")
            return

        if not self.selected_files:
            messagebox.showwarning("警告", "请先选择要处理的文件!")
            return

        # 检查是否有连接
        if not self.current_workflow.connections:
            if not messagebox.askyesno("确认", "工作流中没有定义连接，是否继续执行？"):
                return

        # 启动后台线程执行
        self.is_running = True
        self.progress_var.set(0)
        worker_thread = threading.Thread(target=self.execute_workflow_async)
        worker_thread.daemon = True
        worker_thread.start()

    def execute_workflow_async(self):
        """异步执行工作流"""
        try:
            executor = OperationExecutor(log_callback=self.log)

            # 获取执行顺序
            execution_order = self.get_execution_order()
            if not execution_order:
                self.log("错误：无法确定执行顺序")
                return

            self.log(f"开始执行工作流: {self.current_workflow.name}")
            self.log(f"执行顺序: {' -> '.join(execution_order)}")

            total_files = len(self.selected_files)
            processed_count = 0

            for file_path in self.selected_files:
                if not self.is_running:
                    break

                self.log(f"处理文件: {os.path.basename(file_path)}")

                try:
                    with open(file_path, 'rb') as f:
                        content = f.read()

                    file_data = {
                        "filename": os.path.basename(file_path),
                        "content": content,
                        "file_path": file_path
                    }

                    context = {}

                    # 按顺序执行操作
                    for op_id in execution_order:
                        if not self.is_running:
                            break

                        # 查找操作
                        operation = None
                        for op in self.current_workflow.operations:
                            if op.op_id == op_id:
                                operation = op
                                break

                        if operation:
                            self.log(f" 执行: {operation.display_name}")
                            file_data = executor.execute_operation(operation, file_data, context)

                    # 保存结果
                    if self.is_running:
                        output_filename = file_data.get("filename", f"processed_{os.path.basename(file_path)}")
                        output_path = os.path.join(self.output_dir, output_filename)

                        content = file_data.get("content", b"")
                        if isinstance(content, str):
                            content = content.encode('utf-8')

                        with open(output_path, 'wb') as f:
                            f.write(content)

                        self.log(f" 保存: {output_path}")

                except Exception as e:
                    self.log(f"处理文件失败 {os.path.basename(file_path)}: {str(e)}")

                # 更新进度
                processed_count += 1
                progress = processed_count / total_files * 100
                self.update_progress(progress, f"已处理 {processed_count}/{total_files}")

            if self.is_running:
                self.log("工作流执行完成!")
                messagebox.showinfo("完成", "工作流执行完成!")

        except Exception as e:
            self.log(f"工作流执行失败: {str(e)}")
            messagebox.showerror("错误", f"工作流执行失败: {str(e)}")
        finally:
            self.is_running = False
            self.progress_var.set(100)

    def get_execution_order(self) -> List[str]:
        """获取操作执行顺序（拓扑排序）"""
        if not self.current_workflow:
            return []

        if not self.current_workflow.connections:
            # 没有连接，按任意顺序执行
            return [op.op_id for op in self.current_workflow.operations]

        # 构建图
        graph = {}
        in_degree = {}

        for op in self.current_workflow.operations:
            graph[op.op_id] = []
            in_degree[op.op_id] = 0

        for conn in self.current_workflow.connections:
            if conn.source_op_id in graph and conn.target_op_id in graph:
                graph[conn.source_op_id].append(conn.target_op_id)
                in_degree[conn.target_op_id] += 1

        # 拓扑排序
        queue = [op_id for op_id, deg in in_degree.items() if deg == 0]
        result = []

        while queue:
            current = queue.pop(0)
            result.append(current)

            for neighbor in graph[current]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # 检查是否有环
        if len(result) != len(self.current_workflow.operations):
            self.log("警告：工作流中存在循环依赖")

        return result

    def on_delete_key(self, event):
        """删除键事件"""
        self.canvas.on_delete_key(event)

    def log(self, message: str):
        """记录日志 - 每条日志占一行"""
        timestamp = time.strftime("%H:%M:%S", time.localtime())
        log_message = f"[{timestamp}] {message}"

        def append_log():
            self.log_text.insert(tk.END, log_message + " \n")
            self.log_text.see(tk.END)

        self.root.after(0, append_log)

    def update_progress(self, value: float, message: str = ""):
        """更新进度条"""

        def update():
            self.progress_var.set(value)
            if message:
                self.log(message)

        self.root.after(0, update)


def main():
    """主函数"""
    root = tk.Tk()
    app = PipelineOrchestrator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
