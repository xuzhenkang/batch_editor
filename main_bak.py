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
    """原子操作类型枚举"""
    ENCODING_CONVERT = "编码转换"
    REGEX_REPLACE = "正则替换"
    TEXT_REPLACE = "文本替换"
    MERGE_FILES = "文件合并"
    FORMAT_CONVERT = "格式转换"
    CLEAN_DATA = "数据清洗"
    REMOVE_EMPTY_LINES = "删除空行"
    UNCOMMENT = "取消注释"
    REMOVE_LINES = "删除行"
    REMOVE_CHARS = "删除字符"
    EXTRACT_CONTENT = "提取内容"


@dataclass
class OperationParam:
    """操作参数定义"""
    name: str
    value: Any
    param_type: str  # text, number, boolean, list, regex
    required: bool = True


@dataclass
class AtomicOperation:
    """原子操作定义"""
    op_id: str
    op_type: OperationType
    name: str
    description: str
    params: List[OperationParam]
    x: int = 0
    y: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "op_id": self.op_id,
            "op_type": self.op_type.value,
            "name": self.name,
            "description": self.description,
            "params": [{"name": p.name, "value": p.value, "param_type": p.param_type} for p in self.params],
            "x": self.x,
            "y": self.y
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AtomicOperation':
        return cls(
            op_id=data["op_id"],
            op_type=OperationType(data["op_type"]),
            name=data["name"],
            description=data["description"],
            params=[OperationParam(name=p["name"], value=p["value"], param_type=p["param_type"])
                    for p in data["params"]],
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


class PipelineCanvas(tk.Canvas):
    """流水线画布 - 修复连接线拖拽功能"""

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.parent = parent
        self.operations = {}  # op_id -> (operation, rect_id, text_id, input_circle, output_circle)
        self.connections = {}  # connection_id -> (connection, line_id)
        self.selected_operation = None
        self.selected_connection = None
        self.dragging = False
        self.dragging_connection = False
        self.connection_source = None
        self.connection_target = None
        self.temp_line = None
        self.drag_start_x = 0
        self.drag_start_y = 0

        # 画布尺寸
        self.operation_width = 120
        self.operation_height = 60
        self.circle_radius = 8

        # 绑定事件
        self.bind("<ButtonPress-1>", self.on_canvas_click)
        self.bind("<B1-Motion>", self.on_canvas_drag)
        self.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.bind("<Double-Button-1>", self.on_canvas_double_click)
        self.bind("<Delete>", self.on_delete_key)

    def add_operation(self, operation: AtomicOperation):
        """添加操作到画布"""
        x, y = operation.x, operation.y
        if x == 0 and y == 0:
            x = 50 + len(self.operations) * 20
            y = 50 + len(self.operations) * 20

        # 创建操作矩形
        rect_id = self.create_rectangle(
            x, y, x + self.operation_width, y + self.operation_height,
            fill="lightblue", outline="blue", width=2,
            tags=("operation", f"op_{operation.op_id}")
        )

        # 添加操作名称
        text_id = self.create_text(
            x + self.operation_width / 2, y + self.operation_height / 2,
            text=operation.name, width=self.operation_width - 10,
            font=("Arial", 9), tags=("operation_text", f"op_{operation.op_id}")
        )

        # 添加入口点（左侧）
        input_circle = self.create_oval(
            x - self.circle_radius, y + self.operation_height / 2 - self.circle_radius,
            x + self.circle_radius, y + self.operation_height / 2 + self.circle_radius,
            fill="green", outline="darkgreen", width=2,
            tags=("input_port", f"op_{operation.op_id}", "port")
        )

        # 添加出口点（右侧）
        output_circle = self.create_oval(
            x + self.operation_width - self.circle_radius, y + self.operation_height / 2 - self.circle_radius,
            x + self.operation_width + self.circle_radius, y + self.operation_height / 2 + self.circle_radius,
            fill="red", outline="darkred", width=2,
            tags=("output_port", f"op_{operation.op_id}", "port")
        )

        self.operations[operation.op_id] = (operation, rect_id, text_id, input_circle, output_circle)

        # 绑定操作拖动事件
        self.tag_bind(rect_id, "<ButtonPress-1>", lambda e, op_id=operation.op_id: self.on_operation_click(e, op_id))
        self.tag_bind(text_id, "<ButtonPress-1>", lambda e, op_id=operation.op_id: self.on_operation_click(e, op_id))

        # 绑定端口点击事件（用于创建连接）- 修复：添加更具体的绑定
        self.tag_bind(output_circle, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_port_click(e, op_id, "output"))
        self.tag_bind(input_circle, "<ButtonPress-1>",
                      lambda e, op_id=operation.op_id: self.on_port_click(e, op_id, "input"))

        # 保存操作位置
        operation.x = x
        operation.y = y

    def on_port_click(self, event, op_id, port_type):
        """点击端口处理"""
        if port_type == "output":
            # 点击输出端口，开始创建连接
            self.start_connection_drag(op_id, event.x, event.y)
        elif port_type == "input" and self.dragging_connection and self.connection_source:
            # 点击输入端口，完成连接创建
            self.finish_connection_drag(op_id, event.x, event.y)

        # 阻止事件冒泡
        return "break"

    def start_connection_drag(self, source_op_id, x, y):
        """开始拖拽连接"""
        self.connection_source = source_op_id
        self.dragging_connection = True
        self.selected_operation = None
        self.selected_connection = None

        # 创建临时连接线
        source_x, source_y = self.get_port_position(source_op_id, "output")
        self.temp_line = self.create_line(
            source_x, source_y, x, y,
            arrow=tk.LAST, fill="blue", width=2, dash=(4, 2),
            tags=("temp_connection")
        )

        self.log(f"开始从操作 {source_op_id} 创建连接")

    def finish_connection_drag(self, target_op_id, x, y):
        """完成拖拽连接"""
        if not self.dragging_connection or not self.connection_source:
            return

        if self.connection_source == target_op_id:
            # 不能连接到自身
            self.log("错误：不能将操作连接到自身")
            self.cleanup_connection_drag()
            return

        # 检查是否已存在相同连接
        existing_connection = False
        for conn_id, (conn, _) in self.connections.items():
            if conn.source_op_id == self.connection_source and conn.target_op_id == target_op_id:
                existing_connection = True
                break

        if existing_connection:
            self.log("错误：连接已存在")
            self.cleanup_connection_drag()
            return

        # 创建永久连接
        connection_id = str(uuid_module.uuid4())[:8]
        connection = PipelineConnection(
            connection_id=connection_id,
            source_op_id=self.connection_source,
            target_op_id=target_op_id
        )

        # 绘制连接线
        source_x, source_y = self.get_port_position(self.connection_source, "output")
        target_x, target_y = self.get_port_position(target_op_id, "input")

        line_id = self.create_line(
            source_x, source_y, target_x, target_y,
            arrow=tk.LAST, fill="black", width=2,
            tags=("connection", f"conn_{connection_id}")
        )

        # 绑定连接线点击事件
        self.tag_bind(line_id, "<ButtonPress-1>",
                      lambda e, conn_id=connection_id: self.on_connection_click(e, conn_id))

        self.connections[connection_id] = (connection, line_id)

        # 通知父组件更新工作流
        if hasattr(self.parent, 'add_connection_to_workflow'):
            self.parent.add_connection_to_workflow(connection)

        self.log(f"创建连接: {self.connection_source} -> {target_op_id}")

        # 清理临时状态
        self.cleanup_connection_drag()

    def get_port_position(self, op_id, port_type):
        """获取端口位置"""
        if op_id not in self.operations:
            return (0, 0)

        operation, rect_id, text_id, input_circle, output_circle = self.operations[op_id]

        if port_type == "input":
            coords = self.coords(input_circle)
        else:  # output
            coords = self.coords(output_circle)

        # 计算圆心坐标
        x = (coords[0] + coords[2]) / 2
        y = (coords[1] + coords[3]) / 2
        return (x, y)

    def on_connection_click(self, event, connection_id):
        """点击连接线"""
        self.selected_connection = connection_id
        self.selected_operation = None
        self.cleanup_connection_drag()

        # 高亮显示选中的连接
        self.highlight_selected_connection(connection_id)

        # 通知父组件
        if hasattr(self.parent, 'on_connection_selected'):
            self.parent.on_connection_selected(connection_id)

    def highlight_selected_connection(self, connection_id):
        """高亮显示选中的连接"""
        # 重置所有连接的高亮
        for conn_id, (_, line_id) in self.connections.items():
            if conn_id == connection_id:
                self.itemconfig(line_id, fill="red", width=3)
            else:
                self.itemconfig(line_id, fill="black", width=2)

    def on_operation_click(self, event, op_id):
        """点击操作"""
        self.selected_operation = op_id
        self.selected_connection = None
        self.cleanup_connection_drag()
        self.dragging = True
        self.drag_start_x = event.x
        self.drag_start_y = event.y

        # 高亮显示选中的操作
        self.highlight_selected_operation(op_id)

        # 通知父组件更新属性面板
        if hasattr(self.parent, 'on_operation_selected'):
            self.parent.on_operation_selected(op_id)

    def highlight_selected_operation(self, op_id):
        """高亮显示选中的操作"""
        # 重置所有操作的高亮
        for other_op_id, (_, rect_id, _, _, _) in self.operations.items():
            if other_op_id == op_id:
                self.itemconfig(rect_id, outline="red", width=3)
            else:
                self.itemconfig(rect_id, outline="blue", width=2)

    def on_canvas_click(self, event):
        """点击画布空白区域"""
        # 检查是否点击了连接线
        clicked_items = self.find_overlapping(event.x - 2, event.y - 2, event.x + 2, event.y + 2)
        connection_clicked = False

        for item in clicked_items:
            tags = self.gettags(item)
            for tag in tags:
                if tag.startswith("conn_"):
                    connection_id = tag[5:]
                    self.on_connection_click(event, connection_id)
                    connection_clicked = True
                    break
            if connection_clicked:
                break

        if not connection_clicked:
            # 点击了空白区域，清除选择
            self.selected_operation = None
            self.selected_connection = None
            self.cleanup_connection_drag()

            # 重置所有高亮
            for _, (_, rect_id, _, _, _) in self.operations.items():
                self.itemconfig(rect_id, outline="blue", width=2)
            for _, (_, line_id) in self.connections.items():
                self.itemconfig(line_id, fill="black", width=2)

            # 通知父组件清除选择
            if hasattr(self.parent, 'clear_selection'):
                self.parent.clear_selection()

    def on_canvas_drag(self, event):
        """拖动画布"""
        if self.dragging and self.selected_operation:
            # 拖动操作
            dx = event.x - self.drag_start_x
            dy = event.y - self.drag_start_y
            self.drag_start_x = event.x
            self.drag_start_y = event.y

            # 移动操作及其所有图形元素
            if self.selected_operation in self.operations:
                operation, rect_id, text_id, input_circle, output_circle = self.operations[self.selected_operation]

                # 移动所有图形元素
                self.move(rect_id, dx, dy)
                self.move(text_id, dx, dy)
                self.move(input_circle, dx, dy)
                self.move(output_circle, dx, dy)

                # 更新操作位置
                operation.x += dx
                operation.y += dy

                # 更新所有相关连接线
                self.update_connections_for_operation(self.selected_operation)

        elif self.dragging_connection and self.temp_line:
            # 拖拽连接线
            source_x, source_y = self.get_port_position(self.connection_source, "output")
            self.coords(self.temp_line, source_x, source_y, event.x, event.y)

    def update_connections_for_operation(self, op_id):
        """更新与操作相关的所有连接线"""
        connections_to_update = []

        # 查找所有相关的连接
        for connection_id, (connection, line_id) in self.connections.items():
            if connection.source_op_id == op_id or connection.target_op_id == op_id:
                connections_to_update.append((connection, line_id))

        # 更新这些连接线
        for connection, line_id in connections_to_update:
            source_x, source_y = self.get_port_position(connection.source_op_id, "output")
            target_x, target_y = self.get_port_position(connection.target_op_id, "input")
            self.coords(line_id, source_x, source_y, target_x, target_y)

    def on_canvas_release(self, event):
        """释放鼠标"""
        if self.dragging_connection and self.temp_line and not self.connection_target:
            # 如果在空白区域释放，检查是否释放到了端口上
            clicked_items = self.find_overlapping(event.x - 5, event.y - 5, event.x + 5, event.y + 5)
            port_clicked = False

            for item in clicked_items:
                tags = self.gettags(item)
                for tag in tags:
                    if tag == "port":
                        # 找到端口，检查是哪个操作
                        for op_id, (_, _, _, input_circle, output_circle) in self.operations.items():
                            if item == input_circle:
                                # 释放到了输入端口
                                self.finish_connection_drag(op_id, event.x, event.y)
                                port_clicked = True
                                break
                        if port_clicked:
                            break
                if port_clicked:
                    break

            if not port_clicked:
                # 在空白区域释放，取消连接创建
                self.log("取消连接创建")
                self.cleanup_connection_drag()

        self.dragging = False

    def cleanup_connection_drag(self):
        """清理连接拖拽状态"""
        if self.temp_line:
            self.delete(self.temp_line)
            self.temp_line = None
        self.dragging_connection = False
        self.connection_source = None
        self.connection_target = None

    def on_canvas_double_click(self, event):
        """双击画布"""
        # 查找双击的操作
        clicked_items = self.find_closest(event.x, event.y)
        if clicked_items:
            item = clicked_items[0]
            tags = self.gettags(item)
            for tag in tags:
                if tag.startswith("op_"):
                    op_id = tag[3:]
                    # 触发操作编辑
                    if hasattr(self.parent, 'edit_operation'):
                        self.parent.edit_operation(op_id)
                    break
                elif tag.startswith("conn_"):
                    connection_id = tag[5:]
                    # 触发连接编辑
                    if hasattr(self.parent, 'edit_connection'):
                        self.parent.edit_connection(connection_id)
                    break

    def on_delete_key(self, event):
        """删除键事件"""
        if self.selected_operation:
            # 删除选中的操作
            if hasattr(self.parent, 'delete_selected_operation'):
                self.parent.delete_selected_operation()
        elif self.selected_connection:
            # 删除选中的连接
            if hasattr(self.parent, 'delete_selected_connection'):
                self.parent.delete_selected_connection()

    def remove_operation(self, op_id: str):
        """从画布移除操作"""
        if op_id in self.operations:
            # 删除所有相关的图形对象
            for i in range(1, 5):  # rect_id, text_id, input_circle, output_circle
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
                    return

            # 创建连接
            connection_id = str(uuid_module.uuid4())[:8]
            connection = PipelineConnection(
                connection_id=connection_id,
                source_op_id=source_op_id,
                target_op_id=target_op_id
            )

            # 绘制连接线
            source_x, source_y = self.get_port_position(source_op_id, "output")
            target_x, target_y = self.get_port_position(target_op_id, "input")

            line_id = self.create_line(
                source_x, source_y, target_x, target_y,
                arrow=tk.LAST, fill="black", width=2,
                tags=("connection", f"conn_{connection_id}")
            )

            # 绑定连接线点击事件
            self.tag_bind(line_id, "<ButtonPress-1>",
                          lambda e, conn_id=connection_id: self.on_connection_click(e, conn_id))

            self.connections[connection_id] = (connection, line_id)

            return connection_id
        return None

    def log(self, message: str):
        """记录日志"""
        if hasattr(self.parent, 'log'):
            self.parent.log(message)


class PipelineOrchestrator:
    """流水线编排器主界面 - 修复版本"""

    def __init__(self, root):
        self.root = root
        self.root.title("文档处理流水线编排系统 v2.1")
        self.root.geometry("1200x800")

        self.current_workflow = None
        self.is_running = False
        self.output_dir = os.path.expanduser("~")
        self.selected_files = []

        # 创建界面
        self.create_widgets()

        # 绑定键盘事件
        self.root.bind("<Delete>", self.on_delete_key)

        # 创建默认工作流
        self.create_sample_workflow()

    def create_sample_workflow(self):
        """创建示例工作流"""
        self.new_workflow()

        # 添加示例操作
        templates = OperationRegistry.get_operation_templates()
        if templates:
            # 添加编码转换操作
            encoding_op = OperationRegistry.create_operation_instance(OperationType.ENCODING_CONVERT)
            encoding_op.name = "UTF-8转GBK"
            encoding_op.x = 100
            encoding_op.y = 100

            # 添加正则替换操作
            regex_op = OperationRegistry.create_operation_instance(OperationType.REGEX_REPLACE)
            regex_op.name = "清理空格"
            regex_op.x = 300
            regex_op.y = 100

            # 添加文本替换操作
            text_op = OperationRegistry.create_operation_instance(OperationType.TEXT_REPLACE)
            text_op.name = "替换文本"
            text_op.x = 500
            text_op.y = 100

            self.current_workflow.operations = [encoding_op, regex_op, text_op]

            # 添加到画布
            for op in self.current_workflow.operations:
                self.canvas.add_operation(op)

            # 添加连接
            if len(self.current_workflow.operations) >= 3:
                # 编码转换 -> 正则替换
                conn1 = PipelineConnection(
                    connection_id=str(uuid_module.uuid4())[:8],
                    source_op_id=encoding_op.op_id,
                    target_op_id=regex_op.op_id
                )
                self.current_workflow.connections.append(conn1)
                self.canvas.add_connection(encoding_op.op_id, regex_op.op_id)

                # 正则替换 -> 文本替换
                conn2 = PipelineConnection(
                    connection_id=str(uuid_module.uuid4())[:8],
                    source_op_id=regex_op.op_id,
                    target_op_id=text_op.op_id
                )
                self.current_workflow.connections.append(conn2)
                self.canvas.add_connection(regex_op.op_id, text_op.op_id)

            self.log("已创建示例工作流")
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
        ttk.Button(menu_frame, text="执行流程", command=self.execute_workflow).grid(row=0, column=3, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="添加文件", command=self.add_files).grid(row=0, column=4, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="测试连接", command=self.test_connection).grid(row=0, column=5, padx=2, sticky=tk.W)

        ttk.Label(menu_frame, text="输出目录:").grid(row=0, column=6, padx=(20, 2), sticky=tk.W)
        self.output_var = tk.StringVar(value=self.output_dir)
        output_entry = ttk.Entry(menu_frame, textvariable=self.output_var, width=30)
        output_entry.grid(row=0, column=7, padx=2, sticky=tk.W)
        ttk.Button(menu_frame, text="浏览", command=self.select_output_dir).grid(row=0, column=8, padx=2, sticky=tk.W)

        # 左侧操作面板
        left_panel = ttk.LabelFrame(main_frame, text="原子操作库", padding="10")
        left_panel.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        left_panel.columnconfigure(0, weight=1)
        left_panel.rowconfigure(1, weight=1)

        # 操作列表
        operation_list_frame = ttk.Frame(left_panel)
        operation_list_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        operation_list_frame.columnconfigure(0, weight=1)
        operation_list_frame.rowconfigure(0, weight=1)

        self.operation_listbox = tk.Listbox(operation_list_frame, height=20, width=20)
        scrollbar = ttk.Scrollbar(operation_list_frame, orient=tk.VERTICAL, command=self.operation_listbox.yview)
        self.operation_listbox.configure(yscrollcommand=scrollbar.set)

        self.operation_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # 填充操作列表
        templates = OperationRegistry.get_operation_templates()
        for template in templates:
            self.operation_listbox.insert(tk.END, template.name)

        self.operation_listbox.bind("<Double-Button-1>", self.on_operation_double_click)

        # 操作按钮框架
        button_frame = ttk.Frame(left_panel)
        button_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        button_frame.columnconfigure(0, weight=1)

        ttk.Button(button_frame, text="添加选中操作", command=self.add_selected_operation).grid(row=0, column=0, pady=2,
                                                                                          sticky=tk.W + tk.E)
        ttk.Button(button_frame, text="删除选中操作", command=self.delete_selected_operation).grid(row=1, column=0, pady=2,
                                                                                             sticky=tk.W + tk.E)
        ttk.Button(button_frame, text="编辑选中操作", command=self.edit_selected_operation).grid(row=2, column=0, pady=2,
                                                                                           sticky=tk.W + tk.E)

        # 中间画布区域
        canvas_frame = ttk.LabelFrame(main_frame, text="流水线编排画布", padding="5")
        canvas_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.canvas = PipelineCanvas(canvas_frame, bg="white")
        self.canvas.parent = self
        self.canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        canvas_scrollbar_x = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        canvas_scrollbar_y = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=canvas_scrollbar_x.set, yscrollcommand=canvas_scrollbar_y.set)

        canvas_scrollbar_x.grid(row=1, column=0, sticky=(tk.W, tk.E))
        canvas_scrollbar_y.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # 右侧属性面板
        right_panel = ttk.LabelFrame(main_frame, text="属性设置", padding="10")
        right_panel.grid(row=1, column=2, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(0, weight=1)

        self.property_frame = ttk.Frame(right_panel)
        self.property_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 显示初始提示
        self.show_property_hint()

        # 底部日志区域
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="5")
        log_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.S), pady=(5, 0))
        log_frame.columnconfigure(0, weight=1)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 进度条
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))

    def test_connection(self):
        """测试连接功能"""
        if not self.current_workflow or len(self.current_workflow.operations) < 2:
            self.log("请先添加至少2个操作")
            return

        # 获取前两个操作
        op1 = self.current_workflow.operations[0]
        op2 = self.current_workflow.operations[1]

        # 添加连接
        connection_id = self.canvas.add_connection(op1.op_id, op2.op_id)
        if connection_id:
            # 添加到工作流
            connection = PipelineConnection(
                connection_id=connection_id,
                source_op_id=op1.op_id,
                target_op_id=op2.op_id
            )
            self.current_workflow.connections.append(connection)
            self.log(f"测试：已添加连接 {op1.name} -> {op2.name}")
        else:
            self.log("测试：连接已存在或添加失败")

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
                self.log(f"添加操作: {operation.name}")

    def delete_selected_operation(self):
        """删除选中的操作"""
        if self.canvas.selected_operation and self.current_workflow:
            op_id = self.canvas.selected_operation
            op_name = ""
            for op in self.current_workflow.operations:
                if op.op_id == op_id:
                    op_name = op.name
                    break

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
            self.log(f"添加连接")

    def edit_operation(self, op_id: str):
        """编辑操作"""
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
            ttk.Label(self.property_frame, text=f"编辑操作: {operation.name}",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=5)
            row += 1

            # 显示操作类型
            ttk.Label(self.property_frame, text=f"类型: {operation.op_type.value}").grid(
                row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
            row += 1

            # 创建参数输入控件
            entry_widgets = {}
            for param in operation.params:
                ttk.Label(self.property_frame, text=param.name + ":").grid(
                    row=row, column=0, sticky=tk.W, padx=5, pady=2)

                if param.param_type == "boolean":
                    var = tk.BooleanVar(value=param.value)
                    widget = ttk.Checkbutton(self.property_frame, variable=var)
                    widget.var = var
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
                elif param.param_type == "list":
                    widget = ttk.Combobox(self.property_frame, values=["none", "newline", "dash"])
                    widget.set(param.value)
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
                else:
                    widget = ttk.Entry(self.property_frame, width=20)
                    widget.insert(0, str(param.value))
                    widget.grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)

                entry_widgets[param.name] = widget
                row += 1

            # 位置信息
            ttk.Label(self.property_frame, text=f"位置: ({operation.x}, {operation.y})").grid(
                row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=10)
            row += 1

            # 保存按钮
            def save_parameters():
                for param_name, widget in entry_widgets.items():
                    for param in operation.params:
                        if param.name == param_name:
                            if param.param_type == "boolean":
                                param.value = widget.var.get()
                            elif hasattr(widget, 'get'):
                                param.value = widget.get()
                            break

                # 更新画布显示
                if op_id in self.canvas.operations:
                    self.canvas.itemconfig(self.canvas.operations[op_id][2], text=operation.name)

                self.log(f"更新操作参数: {operation.name}")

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
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=5)
            row += 1

            if source_op and target_op:
                ttk.Label(self.property_frame, text=f"从: {source_op.name}").grid(
                    row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=2)
                row += 1
                ttk.Label(self.property_frame, text=f"到: {target_op.name}").grid(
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
        for op_id, (operation, _, _, _, _) in self.canvas.operations.items():
            for i, op in enumerate(self.current_workflow.operations):
                if op.op_id == op_id:
                    self.current_workflow.operations[i] = operation
                    break

        file_path = filedialog.asksaveasfilename(
            title="保存工作流",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )

        if file_path:
            data = self.current_workflow.to_dict()
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.log(f"工作流已保存: {file_path}")

    def load_workflow(self):
        """加载工作流"""
        file_path = filedialog.askopenfilename(
            title="加载工作流",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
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

    def add_files(self):
        """添加文件"""
        files = filedialog.askopenfilenames(
            title="选择文本文件",
            filetypes=[("文本文件", "*.txt;*.csv;*.log"), ("所有文件", "*.*")]
        )
        self.selected_files = list(files)
        self.log(f"已选择 {len(self.selected_files)} 个文件")

    def select_output_dir(self):
        """选择输出目录"""
        dir_path = filedialog.askdirectory(title="选择输出目录")
        if dir_path:
            self.output_dir = dir_path
            self.output_var.set(dir_path)

    def execute_workflow(self):
        """执行工作流"""
        if not self.current_workflow:
            messagebox.showwarning("警告", "没有可执行的工作流!")
            return

        if not self.selected_files:
            messagebox.showwarning("警告", "请先选择要处理的文件!")
            return

        # 启动后台线程执行
        self.is_running = True
        worker_thread = threading.Thread(target=self.execute_workflow_async)
        worker_thread.daemon = True
        worker_thread.start()

    def execute_workflow_async(self):
        """异步执行工作流"""
        try:
            # 这里需要实现实际的执行逻辑
            self.log("开始执行工作流...")

            # 模拟执行
            total_files = len(self.selected_files)
            for i, file_path in enumerate(self.selected_files):
                if not self.is_running:
                    break

                self.log(f"处理文件: {os.path.basename(file_path)}")

                # 更新进度
                progress = (i + 1) / total_files * 100
                self.update_progress(progress, f"处理文件 {i + 1}/{total_files}")

                # 模拟处理时间
                time.sleep(0.5)

            if self.is_running:
                self.log("工作流执行完成!")
                messagebox.showinfo("完成", "工作流执行完成!")

        except Exception as e:
            self.log(f"工作流执行失败: {str(e)}")
            messagebox.showerror("错误", f"工作流执行失败: {str(e)}")
        finally:
            self.is_running = False

    def on_delete_key(self, event):
        """删除键事件"""
        self.canvas.on_delete_key(event)

    def log(self, message: str):
        """记录日志"""
        timestamp = time.strftime("%H:%M:%S", time.localtime())
        log_message = f"[{timestamp}] {message}"

        def append_log():
            self.log_text.insert(tk.END, log_message + " ")
            self.log_text.see(tk.END)

        self.root.after(0, append_log)

    def update_progress(self, value: float, message: str = ""):
        """更新进度条"""

        def update():
            self.progress_var.set(value)
            if message:
                self.log(message)

        self.root.after(0, update)


class OperationRegistry:
    """原子操作注册表"""

    @staticmethod
    def get_operation_templates() -> List[AtomicOperation]:
        """获取所有可用的原子操作模板"""
        templates = []

        # 编码转换操作
        templates.append(AtomicOperation(
            op_id="encoding_convert",
            op_type=OperationType.ENCODING_CONVERT,
            name="编码转换",
            description="将文件从一种字符编码转换为另一种编码",
            params=[
                OperationParam("src_encoding", "auto", "text"),
                OperationParam("dst_encoding", "utf-8", "text")
            ]
        ))

        # 正则替换操作
        templates.append(AtomicOperation(
            op_id="regex_replace",
            op_type=OperationType.REGEX_REPLACE,
            name="正则替换",
            description="使用正则表达式进行内容替换",
            params=[
                OperationParam("pattern", "", "regex"),
                OperationParam("replacement", "", "text"),
                OperationParam("ignore_case", False, "boolean"),
                OperationParam("multiline", False, "boolean"),
                OperationParam("dotall", False, "boolean")
            ]
        ))

        # 文本替换操作
        templates.append(AtomicOperation(
            op_id="text_replace",
            op_type=OperationType.TEXT_REPLACE,
            name="文本替换",
            description="替换文本中的特定字符串",
            params=[
                OperationParam("old_text", "", "text"),
                OperationParam("new_text", "", "text")
            ]
        ))

        return templates

    @staticmethod
    def create_operation_instance(op_type: OperationType) -> AtomicOperation:
        """创建指定类型的操作实例"""
        templates = OperationRegistry.get_operation_templates()
        for template in templates:
            if template.op_type == op_type:
                # 创建副本并生成新ID
                new_op = copy.deepcopy(template)
                new_op.op_id = str(uuid_module.uuid4())[:8]
                new_op.name = f"{template.name}_{new_op.op_id}"
                return new_op
        raise ValueError(f"未找到操作类型: {op_type}")


if __name__ == "__main__":
    root = tk.Tk()
    app = PipelineOrchestrator(root)
    root.mainloop()

