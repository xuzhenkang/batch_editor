# -*- coding: utf-8 -*-

import re
import chardet
import copy

from typing import Dict, Any, Callable
from operation import OperationType, AtomicOperation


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
