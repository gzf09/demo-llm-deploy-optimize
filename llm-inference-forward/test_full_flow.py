#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scripts.excel_to_openai_format import ExcelToOpenAIConverter
import tempfile
import pandas as pd

# 创建一个测试用的Excel文件内容
test_excel_content = '''序号,Model,Prompt,代理Token,Cached,Completion,Total,TTFT(ms),TPOT(ms),TPS,到达时间,完成时间,处理时间(ms),消息数量,消息内容
1,GPT-4,测试提示,100,0,50,150,100,200,3,2023-01-01 10:00:00,2023-01-01 10:00:01,1000,2,"user: ""你好世界""
assistant: ""这是测试内容"""'''

# 将测试内容写入临时文件
with tempfile.NamedTemporaryFile(mode='w', suffix='.xlsx', delete=False) as f:
    temp_file = f.name
    
# 创建测试Excel文件
df = pd.DataFrame({
    '序号': [1],
    'Model': ['GPT-4'],
    'Prompt': ['测试提示'],
    '代理Token': [100],
    'Cached': [0],
    'Completion': [50],
    'Total': [150],
    'TTFT(ms)': [100],
    'TPOT(ms)': [200],
    'TPS': [3],
    '到达时间': ['2023-01-01 10:00:00'],
    '完成时间': ['2023-01-01 10:00:01'],
    '处理时间(ms)': [1000],
    '消息数量': [2],
    '消息内容': ['user: "你好世界"\nassistant: "这是测试内容"']
})

# 保存为Excel文件
df.to_excel(temp_file, index=False)

try:
    # 创建转换器实例
    converter = ExcelToOpenAIConverter(temp_file)
    
    # 加载数据
    if converter.load_excel():
        # 获取第一行的数据
        row = converter.df.iloc[0]
        
        # 转换为OpenAI格式
        result = converter.convert_to_openai_format(0)
        
        if result:
            print("转换结果:")
            print(f"Messages: {result.get('messages', [])}")
            
            # 特别检查消息内容
            messages = result.get('messages', [])
            for msg in messages:
                print(f"角色: {msg['role']}, 内容: '{msg['content']}'")
        else:
            print("转换失败")
    else:
        print("加载Excel失败")
        
finally:
    # 清理临时文件
    os.unlink(temp_file)