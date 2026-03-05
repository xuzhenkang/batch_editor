# -*- coding: utf-8 -*-

import tkinter as tk

from PipelineOrchestrator import PipelineOrchestrator


def main():
    """主函数"""
    root = tk.Tk()
    app = PipelineOrchestrator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
