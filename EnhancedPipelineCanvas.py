# -*- coding: utf-8 -*-

import tkinter as tk
import uuid as uuid_module

from operation import AtomicOperation
from pipeline import PipelineConnection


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

