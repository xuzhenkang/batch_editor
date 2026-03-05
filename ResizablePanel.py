# -*- coding: utf-8 -*-

from tkinter import ttk


class ResizablePanel(ttk.Frame):
    """可调整大小的面板"""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.bind("<Configure>", self.on_configure)

    def on_configure(self, event):
        """配置变化事件"""
        self.update_idletasks()
