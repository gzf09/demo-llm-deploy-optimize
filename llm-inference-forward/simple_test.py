#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scripts.excel_to_openai_format import ExcelToOpenAIConverter

# 测试parse_message_content函数
converter = ExcelToOpenAIConverter("test_data/sample_excel.xlsx")

# 测试包含双引号的内容
test_content = 'user: "你好世界"\nassistant: "这是测试内容"'

print("测试内容:", test_content)
messages = converter.parse_message_content(test_content)

print("\n解析结果:")
for i, msg in enumerate(messages):
    print(f"{i+1}. 角色: {msg['role']}, 内容: '{msg['content']}'")

# 测试更多包含引号的情况
test_content2 = 'system: "系统消息"\nuser: "带引号的内容: 你好"'

print("\n\n测试内容2:", test_content2)
messages2 = converter.parse_message_content(test_content2)

print("\n解析结果2:")
for i, msg in enumerate(messages2):
    print(f"{i+1}. 角色: {msg['role']}, 内容: '{msg['content']}'")