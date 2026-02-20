#!/usr/bin/env python3
import re

# 原始正则表达式
pattern = r'^\s*(\w+)\s*:\s*(.+?)\s*$'

# 测试数据
test_cases = [
    'user: 为什么天空是蓝色的？',
    'assistant: 因为光的散射现象。',
    'user: "你好世界"',
    'assistant: "这是一个测试"',
    'system: "系统消息内容"',
    'user: "带引号的"内容"',
    'user: "包含:冒号的内容"',
]

print("测试原始正则表达式:")
for test_case in test_cases:
    match = re.match(pattern, test_case)
    if match:
        print(f"输入: {test_case}")
        print(f"  匹配成功: 角色='{match.group(1)}', 内容='{match.group(2)}'")
    else:
        print(f"输入: {test_case}")
        print(f"  匹配失败")
    print()