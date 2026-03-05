# 文档处理流水线编排系统 (Document Processing Pipeline Orchestrator)

[![Python Version](https://img.shields.io/badge/python-3.6+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-GPL3-green.svg)](LICENSE)

## 📖 项目简介

**文档处理流水线编排系统** 是一款基于 Python 和 Tkinter 开发的可视化桌面应用。它允许用户通过拖拽式界面设计自定义的文档处理工作流（Pipeline），将多个原子操作（如编码转换、正则替换、文本添加等）串联起来，实现对批量文件的自动化处理。

本系统旨在降低非编程人员进行复杂文本处理的门槛，提供灵活、可视化的流程编排能力。

## ✨ 核心功能

- **可视化编排画布**
  - 支持拖拽添加原子操作节点。
  - 可视化连线定义执行顺序（支持拓扑排序）。
  - 支持画布缩放、平移（鼠标滚轮缩放、右键拖拽）。
  - 高灵敏度连接线绘制与编辑。

- **丰富的原子操作库**
  - **编码转换**：自动检测或指定源/目标编码，解决乱码问题。
  - **正则替换**：支持复杂的正则表达式匹配与替换（含忽略大小写、多行模式）。
  - **文本替换**：简单的字符串查找与替换。
  - **内容添加**：支持按行号、内容匹配或正则匹配，在指定位置插入文本。

- **文件批量管理**
  - 支持多选添加待处理文件列表。
  - 实时显示文件数量，支持移除单个或清空列表。
  - 独立设置输出目录，保护原文件不被覆盖。

- **流程持久化**
  - 支持将设计好的工作流保存为 JSON 文件。
  - 支持加载已有的 JSON 工作流配置，快速复用。

- **实时监控与日志**
  - 异步线程执行任务，界面不卡顿。
  - 实时进度条显示处理进度。
  - 详细的操作日志记录，便于排查错误。

## 🚀 快速开始

### 1. 环境要求

- Python 3.8 或更高版本
- 操作系统：Windows / macOS / Linux

### 2. 安装依赖

本项目主要依赖 Python 标准库 (`tkinter`, [json](file://D:\env\workspace\pycharmProject\batch_editor\test_flow4.json), `re` 等) 和第三方库 `chardet`。

```bash
pip install chardet
```

### 3. 运行程序

确保当前目录为项目根目录，运行主入口文件：

```bash
python main.py
```

## 📖 使用指南

1. **新建流程**：点击顶部菜单栏的“新建流程”。
2. **添加操作**：
   - 在左侧“原子操作库”中双击所需操作，或选中后点击“添加选中操作”。
   - 操作节点将出现在中间画布上。
3. **连接节点**：
   - 点击节点右侧的**红色圆点**（输出端口）。
   - 拖拽连线至下一个节点左侧的**绿色圆点**（输入端口）。
4. **配置参数**：
   - 单击选中画布上的节点，右侧“属性与执行”面板将显示该节点的详细参数。
   - 修改参数后点击“保存”。
   - *提示：将鼠标悬停在参数名称上可查看详细说明。*
5. **添加文件**：
   - 在左侧“待处理文件列表”区域点击“添加”，选择需要处理的文本文件。
6. **执行流程**：
   - 设置顶部的“输出目录”。
   - 点击“执行流程”按钮，观察底部日志和进度条。

## 📂 项目结构

```text
batch_editor/ 
├── main.py # 程序入口 
├── README.md # 项目说明文档 
├── PipelineOrchestrator.py # 主界面逻辑与布局 
├── EnhancedPipelineCanvas.py # 可视化画布组件（核心） 
├── OperationExecutor.py # 具体操作执行逻辑 
├── OperationRegistry.py # 原子操作模板注册表 
├── operation.py # 基础数据模型 (Operation, Param) 
├── pipeline.py # 工作流数据模型 (Workflow, Connection) 
├── ResizablePanel.py # 可调整大小的面板组件 
└── ...
```

## 🛠️ 技术栈

- **语言**: Python 3
- **GUI 框架**: Tkinter (ttk)
- **数据处理**: `chardet` (编码检测), `re` (正则表达式)
- **架构模式**: MVC (Model-View-Controller) 变体

## 📄 版权与联系

- **版本**: v4.0
- **版权**: © 2026-2026 All Rights Reserved.
- **作者**: Xu Zhenkang
- **联系方式**: [xuzhenkang@hotmail.com](mailto:xuzhenkang@hotmail.com)

---
*如有问题或建议，欢迎通过邮件联系作者。*
