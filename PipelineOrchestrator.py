# -*- coding: utf-8 -*-

import os
import json
import threading
import time
import tkinter as tk
import uuid as uuid_module

from typing import List
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pipeline import PipelineWorkflow, PipelineConnection
from OperationRegistry import OperationRegistry
from EnhancedPipelineCanvas import EnhancedPipelineCanvas
from ResizablePanel import ResizablePanel
from OperationExecutor import OperationExecutor


class PipelineOrchestrator:
    """流水线编排器主界面 - 优化版"""

    def __init__(self, root):
        self.progress_bar = None
        self.progress_var = None
        self.log_text = None
        self.property_frame = None
        self.canvas = None
        self.operation_listbox = None
        self.file_listbox = None
        self.file_count_label = None
        self.output_var = None
        self.root = root
        self.root.title("文档处理流水线编排系统 v4.0")
        # 1. 先设置初始大小
        window_width = 1400
        window_height = 900
        self.root.geometry(f"{window_width}x{window_height}")

        # 2. 强制更新窗口信息，以便获取屏幕尺寸
        self.root.update_idletasks()

        # 3. 计算居中坐标
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2

        # 4. 设置窗口位置
        self.root.geometry(f'{window_width}x{window_height}+{x}+{y}')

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
        main_frame.grid(row=0, column=0, sticky="wens")

        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)

        # 菜单栏
        menu_frame = ttk.Frame(main_frame)
        menu_frame.grid(row=0, column=0, columnspan=3, sticky="we", pady=(0, 5))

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
        left_main_panel.grid(row=1, column=0, sticky="wens", padx=(0, 5))
        left_main_panel.columnconfigure(0, weight=1)
        # 文件列表占固定高度或较小权重，操作库占剩余空间
        left_main_panel.rowconfigure(0, weight=0)
        left_main_panel.rowconfigure(1, weight=1)

        # 1. 文件列表区域
        file_frame = ttk.LabelFrame(left_main_panel, text="待处理文件列表", padding="5")
        file_frame.grid(row=0, column=0, sticky="we", pady=(0, 5))
        file_frame.columnconfigure(0, weight=1)

        # 文件操作按钮行
        f_btn_frame = ttk.Frame(file_frame)
        f_btn_frame.grid(row=0, column=0, sticky="we", pady=(0, 2))
        ttk.Button(f_btn_frame, text="添加", command=self.add_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(f_btn_frame, text="移除选中", command=self.remove_selected_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(f_btn_frame, text="清空", command=self.clear_file_list).pack(side=tk.LEFT, padx=2)

        self.file_count_label = ttk.Label(f_btn_frame, text="共 0 个文件")
        self.file_count_label.pack(side=tk.RIGHT)

        # 文件列表框
        self.file_listbox = tk.Listbox(file_frame, height=6, selectmode=tk.EXTENDED)
        f_scroll = ttk.Scrollbar(file_frame, orient=tk.VERTICAL, command=self.file_listbox.yview)
        self.file_listbox.configure(yscrollcommand=f_scroll.set)
        self.file_listbox.grid(row=1, column=0, sticky="wens")
        f_scroll.grid(row=1, column=1, sticky="ns")

        # 2. 原子操作库区域 (原 left_panel 内容)
        op_panel = ttk.LabelFrame(left_main_panel, text="原子操作库 (4 种)", padding="5")
        op_panel.grid(row=1, column=0, sticky="wens")
        op_panel.columnconfigure(0, weight=1)
        op_panel.rowconfigure(0, weight=1)

        operation_list_frame = ttk.Frame(op_panel)
        operation_list_frame.grid(row=0, column=0, sticky="wens")
        operation_list_frame.columnconfigure(0, weight=1)
        operation_list_frame.rowconfigure(0, weight=1)

        self.operation_listbox = tk.Listbox(operation_list_frame, height=10)
        op_scrollbar = ttk.Scrollbar(operation_list_frame, orient=tk.VERTICAL, command=self.operation_listbox.yview)
        self.operation_listbox.configure(yscrollcommand=op_scrollbar.set)
        self.operation_listbox.grid(row=0, column=0, sticky="wens")
        op_scrollbar.grid(row=0, column=1, sticky="ns")

        templates = OperationRegistry.get_operation_templates()
        for template in templates:
            self.operation_listbox.insert(tk.END, template.display_name)
        self.operation_listbox.bind("<Double-Button-1>", self.on_operation_double_click)

        btn_frame = ttk.Frame(op_panel)
        btn_frame.grid(row=1, column=0, sticky="we", pady=(5, 0))
        btn_frame.columnconfigure(0, weight=1)
        ttk.Button(btn_frame, text="添加选中操作", command=self.add_selected_operation).grid(row=0, column=0, pady=2,
                                                                                       sticky=tk.W + tk.E)
        ttk.Button(btn_frame, text="删除选中操作", command=self.delete_selected_operation).grid(row=1, column=0, pady=2,
                                                                                          sticky=tk.W + tk.E)
        ttk.Button(btn_frame, text="编辑选中操作", command=self.edit_selected_operation).grid(row=2, column=0, pady=2,
                                                                                        sticky=tk.W + tk.E)

        # 中间画布区域 (Row 1, Col 1)
        canvas_frame = ttk.LabelFrame(main_frame, text="流水线编排画布", padding="5")
        canvas_frame.grid(row=1, column=1, sticky="wens")
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.canvas = EnhancedPipelineCanvas(canvas_frame, bg="white")
        self.canvas.parent = self
        self.canvas.grid(row=0, column=0, sticky="wens")

        canvas_scrollbar_x = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        canvas_scrollbar_y = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=canvas_scrollbar_x.set, yscrollcommand=canvas_scrollbar_y.set)
        canvas_scrollbar_x.grid(row=1, column=0, sticky="we")
        canvas_scrollbar_y.grid(row=0, column=1, sticky="ns")

        # 右侧属性面板 (Row 1, Col 2)
        right_panel = ResizablePanel(main_frame)
        right_panel.grid(row=1, column=2, sticky="wens", padx=(5, 0))
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(0, weight=1)

        property_label_frame = ttk.LabelFrame(right_panel, text="属性与执行", padding="10")
        property_label_frame.grid(row=0, column=0, sticky="wens")
        property_label_frame.columnconfigure(0, weight=1)
        property_label_frame.rowconfigure(0, weight=1)

        property_canvas = tk.Canvas(property_label_frame, highlightthickness=0)
        prop_scrollbar = ttk.Scrollbar(property_label_frame, orient=tk.VERTICAL, command=property_canvas.yview)
        self.property_frame = ttk.Frame(property_canvas)
        property_canvas.grid(row=0, column=0, sticky="wens")
        prop_scrollbar.grid(row=0, column=1, sticky="ns")
        property_canvas.configure(yscrollcommand=prop_scrollbar.set)
        property_canvas.create_window((0, 0), window=self.property_frame, anchor=tk.NW)
        self.property_frame.bind("<Configure>",
                                 lambda e: property_canvas.configure(scrollregion=property_canvas.bbox("all")))

        self.show_property_hint()

        # 底部日志区域 (Row 2)
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="5")
        log_frame.grid(row=2, column=0, columnspan=3, sticky="wes", pady=(5, 0))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        log_button_frame = ttk.Frame(log_frame)
        log_button_frame.grid(row=0, column=0, sticky="we", pady=(0, 2))
        ttk.Button(log_button_frame, text="清空日志", command=self.clear_logs, width=10).pack(side=tk.LEFT, padx=2)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, wrap=tk.NONE)
        self.log_text.grid(row=1, column=0, sticky="wens")
        log_frame.rowconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)

        # 进度条 (Row 3)
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.grid(row=3, column=0, columnspan=3, sticky="we", pady=(5, 0))

        # 版权信息 (Row 4)
        copyright_frame = ttk.Frame(main_frame)
        copyright_frame.grid(row=4, column=0, columnspan=3, sticky="we", pady=(5, 0))

        copyright_label = ttk.Label(
            copyright_frame,
            text="© 2026-2026 文档处理流水线编排系统 v4.0 | 作者: Xu Zhenkang | 联系: xuzhenkang@hotmail.com",
            font=("Arial", 9),
            foreground="#666666"  # 灰色字体，显得不那么突兀
        )
        copyright_label.pack(side=tk.LEFT, padx=10)

        about_btn = ttk.Button(copyright_frame, text="关于", command=self.show_about)
        about_btn.pack(side=tk.RIGHT, padx=10)

        # 设置主框架行权重，确保中间区域可伸缩
        main_frame.rowconfigure(1, weight=1)
        main_frame.rowconfigure(4, weight=0)  # 版权行不伸缩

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
        print(event)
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
                for param_name, widget_inter in entry_widgets.items():
                    for opr_param in operation.params:
                        if opr_param.name == param_name:
                            if opr_param.param_type == "boolean":
                                opr_param.value = widget_inter.var.get()
                            elif opr_param.param_type == "multiline_text":
                                opr_param.value = widget_inter.get(1.0, tk.END).strip()
                            elif hasattr(widget_inter, 'get'):
                                opr_param.value = widget_inter.get()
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
            filetypes=[("文本文件",
                        "*.txt;*.sql;*.sh;*.yml;*.yaml;*.ini;*.csv;*.log;*.json;"
                        "*.xml;*.conf;*.md;*.html;*.htm;*.cfg;*.py;*.java;"),
                       ("所有文件", "*.*")]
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

    def show_about(self):
        """显示关于对话框"""
        about_window = tk.Toplevel(self.root)
        about_window.title("关于")

        # 1. 设置窗口大小
        win_width = 400
        win_height = 250  # 稍微增加高度以容纳更多内容
        about_window.geometry(f"{win_width}x{win_height}")
        about_window.resizable(False, False)

        # 2. 关键步骤：强制更新窗口信息，以便获取准确的尺寸
        about_window.update_idletasks()

        # 3. 计算居中坐标
        screen_width = about_window.winfo_screenwidth()
        screen_height = about_window.winfo_screenheight()
        x = (screen_width - win_width) // 2
        y = (screen_height - win_height) // 2

        # 4. 设置窗口位置为屏幕中心
        about_window.geometry(f'+{x}+{y}')

        # 设置模态窗口
        about_window.transient(self.root)
        about_window.grab_set()

        # 内容布局
        content_frame = ttk.Frame(about_window, padding="20")
        content_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(content_frame, text="文档处理流水线编排系统", font=("Arial", 14, "bold")).pack(pady=5)
        ttk.Label(content_frame, text="版本 v4.0", font=("Arial", 10)).pack(pady=2)
        ttk.Label(content_frame, text="© 2026-2026 All Rights Reserved.", font=("Arial", 9), foreground="#666").pack(
            pady=10)

        ttk.Separator(content_frame, orient='horizontal').pack(fill='x', pady=10)

        ttk.Label(content_frame, text="作者: Xu Zhenkang", font=("Arial", 10)).pack(pady=2)
        ttk.Label(content_frame, text="邮箱: xuzhenkang@hotmail.com", font=("Arial", 10)).pack(pady=2)

        ttk.Button(content_frame, text="关闭", command=about_window.destroy).pack(pady=20)
