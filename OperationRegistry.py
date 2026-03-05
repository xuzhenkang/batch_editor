# -*- coding: utf-8 -*-

import copy
import uuid as uuid_module

from typing import List
from operation import OperationType, OperationParam, AtomicOperation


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
