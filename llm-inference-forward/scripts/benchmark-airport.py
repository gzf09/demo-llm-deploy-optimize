#!/usr/bin/env python3
"""
Excel转API请求格式脚本

该脚本用于读取Excel文件，提取消息内容并重新格式化为新的API请求格式。
Excel列头：序号	Model	Prompt	代理Token	Cached	Completion	Total	TTFT(ms)	TPOT(ms)	TPS	到达时间	完成时间	处理时间(ms)	消息数量	消息内容
"""

import pandas as pd
import json
import argparse
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
import numpy as np
import logging
from datetime import datetime
import re
import requests
import time
import asyncio
import aiohttp
from tqdm import tqdm


class ExcelToOpenAIConverter:
    """Excel转API请求格式转换器"""
    
    def __init__(self, excel_path: str, log_level: str = 'INFO'):
        """
        初始化转换器
        
        Args:
            excel_path: Excel文件路径
            log_level: 日志级别
        """
        self.excel_path = Path(excel_path)
        self.df = None
        self.expected_columns = [
            '序号', 'Model', 'Prompt', '代理Token', 'Cached', 'Completion',
            'Total', 'TTFT(ms)', 'TPOT(ms)', 'TPS', '到达时间', '完成时间',
            '处理时间(ms)', '消息数量', '消息内容'
        ]
        
        # 设置日志
        self._setup_logging(log_level)
    
    def _setup_logging(self, log_level: str):
        """设置日志配置"""
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler('excel_conversion.log', encoding='utf-8')
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"初始化Excel转OpenAI转换器，文件路径: {self.excel_path}")
    
    def load_excel(self, sheet_name: Optional[Union[str, int]] = None) -> bool:
        """
        加载Excel文件
        
        Args:
            sheet_name: 要读取的sheet名称或索引，如果为None则读取第一个sheet
        
        Returns:
            bool: 是否成功加载
        """
        try:
            if not self.excel_path.exists():
                error_msg = f"Excel文件不存在: {self.excel_path}"
                self.logger.error(error_msg)
                print(f"错误: {error_msg}")
                return False
            
            # 读取Excel文件
            if sheet_name is not None:
                self.df = pd.read_excel(self.excel_path, sheet_name=sheet_name)
                self.logger.info(f"成功读取Excel文件的sheet '{sheet_name}'，行数: {len(self.df)}")
            else:
                self.df = pd.read_excel(self.excel_path)
                self.logger.info(f"成功读取Excel文件，行数: {len(self.df)}")
            
            # 检查必要的列是否存在
            missing_columns = [col for col in self.expected_columns if col not in self.df.columns]
            if missing_columns:
                error_msg = f"Excel文件缺少必要的列: {missing_columns}"
                self.logger.error(error_msg)
                self.logger.error(f"期望的列: {self.expected_columns}")
                self.logger.error(f"实际的列: {list(self.df.columns)}")
                print(f"错误: {error_msg}")
                print(f"期望的列: {self.expected_columns}")
                print(f"实际的列: {list(self.df.columns)}")
                return False
            
            success_msg = f"成功加载Excel文件: {self.excel_path}，数据行数: {len(self.df)}"
            self.logger.info(success_msg)
            print(success_msg)
            return True
            
        except pd.errors.EmptyDataError:
            error_msg = "Excel文件为空"
            self.logger.error(error_msg)
            print(f"错误: {error_msg}")
            return False
        except pd.errors.ParserError:
            error_msg = "Excel文件格式错误，无法解析"
            self.logger.error(error_msg)
            print(f"错误: {error_msg}")
            return False
        except Exception as e:
            error_msg = f"加载Excel文件时发生错误: {e}"
            self.logger.error(error_msg, exc_info=True)
            print(f"错误: {error_msg}")
            return False
    
    def parse_message_content(self, message_content: str) -> List[Dict[str, str]]:
        """
        解析消息内容，将字符串格式转换为OpenAI API消息格式
        
        Args:
            message_content: 消息内容字符串，格式如 "system：xxxxx  user:xxx system：xxxxx  user:xxx "
            
        Returns:
            List[Dict[str, str]]: OpenAI API消息格式列表
        """
        messages = []
        
        if pd.isna(message_content) or not message_content.strip():
            self.logger.warning("消息内容为空")
            return messages
        
        # 使用正则表达式匹配所有的 "role: content" 或 "role：content" 格式
        # 只匹配 user, assistant, system 三种角色，支持中英文冒号
        pattern = r'(user|assistant|system)[：:]\s*(.+?)(?=\s*(?:user|assistant|system)[：:]|$)'
        
        # 查找所有匹配的消息
        matches = re.findall(pattern, message_content.strip())
        
        if not matches:
            # 如果没有找到匹配，尝试按空格分割并重新匹配
            parts = message_content.strip().split()
            current_role = None
            current_content = []
            
            for part in parts:
                # 检查是否是角色标识
                if ':' in part or '：' in part:
                    # 如果之前有角色，保存之前的消息
                    if current_role and current_content:
                        messages.append({
                            'role': current_role,
                            'content': ' '.join(current_content).strip()
                        })
                    
                    # 开始新的角色
                    role_part = part.replace('：', ':').split(':')
                    current_role = role_part[0].lower()
                    if len(role_part) > 1:
                        current_content = [role_part[1]]
                    else:
                        current_content = []
                else:
                    # 继续当前角色的内容
                    if current_role:
                        current_content.append(part)
            
            # 保存最后一个消息
            if current_role and current_content:
                messages.append({
                    'role': current_role,
                    'content': ' '.join(current_content).strip()
                })
        else:
            # 处理找到的匹配
            for role, content in matches:
                role = role.lower()
                content = content.strip()
                
                # 验证role是否有效
                if role not in ['user', 'assistant', 'system']:
                    warning_msg = f"未知的消息角色 '{role}'，跳过该消息"
                    self.logger.warning(warning_msg)
                    continue
                
                # 处理内容中的双引号：如果内容被双引号包围，则去除外层引号
                if content.startswith('"') and content.endswith('"'):
                    content = content[1:-1]
                
                messages.append({
                    'role': role,
                    'content': content
                })
                
                self.logger.debug(f"成功解析消息: {role}: {content[:50]}...")
        
        # 简化的日志输出，避免干扰进度条显示
        if len(messages) > 0:
            self.logger.debug(f"解析到 {len(messages)} 条消息")
        return messages
    
    def convert_to_openai_format(self, row_index: int) -> Optional[Dict[str, Any]]:
        """
        将单行数据转换为新的API请求格式
        
        Args:
            row_index: 行索引
            
        Returns:
            Dict[str, Any]: 新的API请求格式字典，包含inputs、query、response_mode等字段
        """
        if self.df is None:
            print("错误: 请先加载Excel文件")
            return None
            
        row = self.df.iloc[row_index]
        
        # # 解析消息内容
        # messages = self.parse_message_content(row['消息内容'])
        
        # if not messages:
        #     print(f"警告: 第{row_index + 1}行没有有效的消息内容")
        #     return None
        
        # # 提取用户查询内容
        # query = ""
        # for message in messages:
        #     if message['role'] == 'user':
        #         query = message['content']
        #         break
        
        # 构建新的API请求格式
        new_request = {
            'inputs': {},
            'query': row['消息内容'],
            # 'response_mode': 'streaming',
            'response_mode': 'blocking',
            'conversation_id': '',
            'user': 'abc-123',
            'files': []
        }
        
        return new_request
    
    def convert_all(self) -> List[Dict[str, Any]]:
        """
        转换所有行数据
        
        Returns:
            List[Dict[str, Any]]: 新的API请求格式列表
        """
        if self.df is None:
            print("错误: 请先加载Excel文件")
            return []
        
        openai_requests = []
        valid_count = 0
        
        # 创建进度条
        pbar = tqdm(total=len(self.df), desc="转换Excel数据", unit="行")
        
        for i in range(len(self.df)):
            try:
                request = self.convert_to_openai_format(i)
                if request:
                    openai_requests.append(request)
                    valid_count += 1
                else:
                    pbar.set_postfix({"状态": f"跳过第{i + 1}行"})
            except Exception as e:
                pbar.set_postfix({"状态": f"错误: {str(e)[:30]}..."})
                continue
            finally:
                pbar.update(1)
        
        pbar.close()
        print(f"成功转换 {valid_count}/{len(self.df)} 行数据")
        return openai_requests
    
    def _convert_numpy_types(self, obj):
        """
        递归转换numpy类型为Python原生类型，以便JSON序列化
        
        Args:
            obj: 要转换的对象
            
        Returns:
            转换后的对象
        """
        if isinstance(obj, dict):
            return {key: self._convert_numpy_types(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self._convert_numpy_types(item) for item in obj]
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.bool_):
            return bool(obj)
        elif pd.isna(obj):
            return None
        else:
            return obj
    
    def save_to_json(self, output_path: str, requests: List[Dict[str, Any]]) -> bool:
        """
        将转换结果保存为JSON文件
        
        Args:
            output_path: 输出文件路径
            requests: 新的API请求格式列表
            
        Returns:
            bool: 是否成功保存
        """
        try:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # 转换numpy类型为Python原生类型
            converted_requests = self._convert_numpy_types(requests)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(converted_requests, f, ensure_ascii=False, indent=2)
            
            print(f"成功保存转换结果到: {output_file}")
            return True
            
        except Exception as e:
            print(f"保存JSON文件时发生错误: {e}")
            return False
    
    def save_request_details_to_excel(self, output_path: str, request_details: List[Dict[str, Any]]) -> bool:
        """
        将请求详细信息保存为Excel文件
        
        Args:
            output_path: 输出文件路径
            request_details: 请求详细信息列表
            
        Returns:
            bool: 是否成功保存
        """
        try:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # 创建DataFrame
            df = pd.DataFrame(request_details)
            
            # 重命名列
            column_mapping = {
                'index': '序号',
                'query': '查询内容',
                'start_time': '发出时间',
                'end_time': '处理结束时间',
                'total_time': '总用时(ms)',
                'success': '是否成功',
                'error': '错误信息',
                'content': '返回值'
            }
            
            # 只保留存在的列
            available_columns = {k: v for k, v in column_mapping.items() if k in df.columns}
            
            # 重命名列
            df = df.rename(columns=available_columns)
            
            # 调整列顺序
            ordered_columns = ['序号', '查询内容', '发出时间', '处理结束时间', '总用时(ms)', '是否成功', '错误信息', '返回值']
            df = df[[col for col in ordered_columns if col in df.columns]]
            
            # 保存到Excel
            df.to_excel(output_file, index=False, engine='openpyxl')
            
            print(f"成功保存请求详细信息到: {output_file}")
            return True
            
        except Exception as e:
            print(f"保存请求详细信息到Excel文件时发生错误: {e}")
            self.logger.error(f"保存请求详细信息到Excel文件时发生错误: {e}", exc_info=True)
            return False
    
    async def _send_single_request(self, session: aiohttp.ClientSession, request: Dict[str, Any],
                                 server_url: str, headers: Dict[str, str], timeout: int,
                                 request_index: int, total_requests: int, print_response: bool = False) -> Dict[str, Any]:
        """
        异步发送单个请求的辅助函数
        
        Args:
            session: aiohttp会话
            request: 请求内容
            server_url: 服务器地址
            headers: 请求头
            timeout: 超时时间
            request_index: 请求索引
            total_requests: 总请求数
            print_response: 是否打印响应内容
            
        Returns:
            Dict[str, Any]: 单个请求的结果
        """
        # 记录请求开始时间
        start_time = time.time()
        start_time_str = datetime.fromtimestamp(start_time).strftime('%Y-%m-%d %H:%M:%S.%f')
        
        result = {
            'index': request_index,
            'success': False,
            'error': None,
            'content': None,
            'query': None,
            'start_time': start_time_str,
            'end_time': None,
            'total_time': None
        }
        
        try:
            # 转换numpy类型为Python原生类型
            converted_request = self._convert_numpy_types(request)
            
            # 确保converted_request是字典类型
            if not isinstance(converted_request, dict):
                result['error'] = f"第 {request_index + 1} 个请求格式错误，不是字典类型"
                self.logger.error(result['error'])
                return result
            
            # 记录查询内容
            result['query'] = converted_request.get('query', '')
            
            # 发送请求
            stream_value = converted_request.get('response_mode', 'blocking')
            
            async with session.post(
                server_url,
                json=converted_request,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                if response.status == 200:
                    result['success'] = True
                    self.logger.info(f"第 {request_index + 1}/{total_requests} 个请求发送成功")
                    
                    # 收集响应内容
                    content_to_print = None
                    if stream_value != 'blocking':
                        # 如果是流式响应，读取并解析content内容
                        content_buffer = ""
                        async for chunk in response.content.iter_chunked(1024):
                            if chunk:
                                chunk_text = chunk.decode('utf-8', errors='replace')
                                content_buffer += chunk_text
                        
                        # 尝试从Dify流式响应中提取content
                        try:
                            stream_content = []
                            for line in content_buffer.split('\n'):
                                if line.startswith('data: ') and line != 'data: [DONE]':
                                    json_str = line[6:]  # 去掉 'data: ' 前缀
                                    if json_str.strip():
                                        try:
                                            chunk_data = json.loads(json_str)
                                            stream_content.append(chunk_data)
                                        except:
                                            pass
                            content_to_print = stream_content
                        except:
                            pass
                    else:
                        # 如果是非流式响应，提取并打印content内容（Dify接口格式）
                        try:
                            response_json = await response.json()
                            content_to_print = (response_json)
                        except:
                            assert(0)
                    
                    # 打印响应内容（根据参数控制）
                    if content_to_print and print_response:
                        print(content_to_print, end='', flush=True)
                    
                    result['content'] = content_to_print
                else:
                    response_text = await response.text()
                    result['error'] = f"第 {request_index + 1} 个请求失败，状态码: {response.status}, 响应: {response_text[:200]}"
                    self.logger.error(result['error'])
                    
        except asyncio.TimeoutError:
            result['error'] = f"第 {request_index + 1} 个请求超时"
            self.logger.error(result['error'])
        except aiohttp.ClientError as e:
            result['error'] = f"第 {request_index + 1} 个请求连接错误: {str(e)}"
            self.logger.error(result['error'])
        except Exception as e:
            result['error'] = f"第 {request_index + 1} 个请求发生异常: {str(e)}"
            self.logger.error(result['error'], exc_info=True)
        finally:
            # 记录请求结束时间和总用时
            end_time = time.time()
            end_time_str = datetime.fromtimestamp(end_time).strftime('%Y-%m-%d %H:%M:%S.%f')
            total_time = (end_time - start_time) * 1000  # 转换为毫秒
            
            result['end_time'] = end_time_str
            result['total_time'] = total_time
        
        return result

    async def send_requests_to_server(self, request_list: List[Dict[str, Any]], server_url: str,
                                   api_key: Optional[str] = None, timeout: int = 30, delay: float = 0.1,
                                   print_response: bool = False) -> Dict[str, Any]:
        """
        将新的API请求发送到指定的服务器（异步版本）
        
        Args:
            requests: 新的API请求格式列表
            server_url: 服务器地址
            api_key: API密钥
            timeout: 请求超时时间（秒）
            delay: 请求间隔时间（秒）
            print_response: 是否打印响应内容
            
        Returns:
            Dict[str, Any]: 发送结果统计
        """
        if not server_url:
            error_msg = "服务器地址未配置"
            self.logger.error(error_msg)
            return {'success': False, 'error': error_msg}
        
        # 确保服务器URL以/v1/chat/completions结尾
        if not server_url.endswith('/v1/chat-messages'):
            if server_url.endswith('/'):
                server_url = server_url + 'v1/chat-messages'
            else:
                server_url = server_url + '/v1/chat-messages'
        
        results = {
            'total': len(request_list),
            'success': 0,
            'failed': 0,
            'errors': [],
            'request_details': []  # 添加用于存储每个请求详细信息的列表
        }
        
        headers = {
            'Content-Type': 'application/json',
        }
        
        if api_key:
            headers['Authorization'] = f'Bearer {api_key}'
        
        self.logger.info(f"开始发送 {len(request_list)} 个请求到服务器: {server_url}")
        
        # 创建异步任务列表
        tasks = []
        base_time = time.time()
        
        # 创建aiohttp会话
        async with aiohttp.ClientSession() as session:
            # 为每个请求创建异步任务
            for i, request in enumerate(request_list):
                # 计算计划开始时间
                scheduled_time = base_time + i * delay
                
                # 创建延迟任务
                async def delayed_request(request_data, scheduled_time, index):
                    # 等待到计划的时间点
                    current_time = time.time()
                    if current_time < scheduled_time:
                        sleep_time = scheduled_time - current_time
                        await asyncio.sleep(sleep_time)
                    
                    actual_start_time = time.time()
                    time_diff = actual_start_time - scheduled_time
                    
                    # 记录时间差异，如果差异过大发出警告
                    if abs(time_diff) > 0.1:  # 超过100ms差异
                        self.logger.warning(f"时间差异较大！第 {index + 1}/{len(request_list)} 个请求 (计划时间: {datetime.fromtimestamp(scheduled_time).strftime('%Y-%m-%d %H:%M:%S.%f')}, 实际时间: {datetime.fromtimestamp(actual_start_time).strftime('%Y-%m-%d %H:%M:%S.%f')}, 差异: {time_diff*1000:.2f}ms)")
                    else:
                        self.logger.info(f"发送第 {index + 1}/{len(request_list)} 个请求 (计划时间: {datetime.fromtimestamp(scheduled_time).strftime('%Y-%m-%d %H:%M:%S.%f')}, 实际时间: {datetime.fromtimestamp(actual_start_time).strftime('%Y-%m-%d %H:%M:%S.%f')}, 差异: {time_diff*1000:.2f}ms)")
                    
                    # 发送请求
                    return await self._send_single_request(
                        session, request_data, server_url, headers, timeout, index, len(request_list), print_response
                    )
                
                task = delayed_request(request, scheduled_time, i)
                tasks.append(task)
            
            # 并发执行所有任务
            task_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            for result in task_results:
                if isinstance(result, Exception):
                    results['failed'] += 1
                    error_msg = f"请求发生异常: {str(result)}"
                    results['errors'].append(error_msg)
                    self.logger.error(error_msg)
                    
                    # 为异常情况创建一个记录
                    exception_record = {
                        'index': len(results['request_details']),
                        'success': False,
                        'error': error_msg,
                        'query': '',
                        'start_time': '',
                        'end_time': '',
                        'total_time': 0,
                        'content': None
                    }
                    results['request_details'].append(exception_record)
                elif result and isinstance(result, dict):
                    if result.get('success'):
                        results['success'] += 1
                    else:
                        results['failed'] += 1
                        if result.get('error'):
                            results['errors'].append(result['error'])
                    
                    # 添加请求详细信息到结果中
                    results['request_details'].append(result)
        
        success_msg = f"请求发送完成！成功: {results['success']}, 失败: {results['failed']}"
        self.logger.info(success_msg)
        print(success_msg)
        
        if results['errors']:
            print(f"\n错误详情（前5个）:")
            for error in results['errors'][:5]:
                print(f"- {error}")
            if len(results['errors']) > 5:
                print(f"... 还有 {len(results['errors']) - 5} 个错误")
        
        return results



async def main():
    """主函数（异步版本）"""
    parser = argparse.ArgumentParser(
        description='Excel转API请求格式工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python scripts/benchmark-airport.py data.xlsx
  python scripts/benchmark-airport.py data.xlsx -o output.json
  python scripts/benchmark-airport.py data.xlsx -s Sheet1
  python scripts/benchmark-airport.py data.xlsx -v --log-level DEBUG
  python scripts/benchmark-airport.py data.xlsx --server-url http://10.72.1.61
  python scripts/benchmark-airport.py data.xlsx --server-url http://10.72.1.61 --api-key app-SfsP9i6hPrL4LcQZ6eaCQ44c
        """
    )
    parser.add_argument('excel_file', help='Excel文件路径')
    parser.add_argument('-o', '--output', help='输出JSON文件路径', default='openai_requests.json')
    parser.add_argument('-s', '--sheet', help='要读取的sheet名称或索引', default=None)
    parser.add_argument('-v', '--verbose', help='详细输出', action='store_true')
    parser.add_argument('--log-level', help='日志级别 (DEBUG, INFO, WARNING, ERROR)',
                       default='INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'])
    parser.add_argument('--server-url', help='API服务器地址', default=None)
    parser.add_argument('--api-key', help='API密钥', default=None)
    parser.add_argument('--timeout', help='请求超时时间（秒）', type=int, default=6000)
    parser.add_argument('--delay', help='请求间隔时间（秒）', type=float, default=0.1)
    parser.add_argument('--print-response', help='是否打印响应内容', action='store_true')
    parser.add_argument('--benchmark-output', help='请求详细信息表格输出路径', default='benchmark_results.xlsx')
    
    args = parser.parse_args()
    
    try:
        # 创建转换器
        converter = ExcelToOpenAIConverter(args.excel_file, args.log_level)
        
        # 加载Excel文件
        if not converter.load_excel(sheet_name=args.sheet):
            converter.logger.error("Excel文件加载失败")
            sys.exit(1)
        # 转换数据
        requests = converter.convert_all()
        
        if not requests:
            error_msg = "没有有效的数据可以转换"
            converter.logger.error(error_msg)
            print(f"错误: {error_msg}")
            sys.exit(1)
        
        # 保存结果
        if converter.save_to_json(args.output, requests):
            success_msg = f"转换完成！共转换 {len(requests)} 条请求"
            converter.logger.info(success_msg)
            print(success_msg)
            
            if args.verbose:
                print("\n前3条转换结果预览:")
                for i, request in enumerate(requests[:3]):
                    print(f"\n请求 {i + 1}:")
                    # 在预览时也应用类型转换
                    converted_request = converter._convert_numpy_types(request)
                    print(json.dumps(converted_request, ensure_ascii=False, indent=2))
        else:
            converter.logger.error("保存JSON文件失败")
            sys.exit(1)
        
        # 把上面生成的请求通过API接口，发送到指定的server
        if args.server_url:
            converter.logger.info("开始发送请求到配置的服务器")
            send_result = await converter.send_requests_to_server(
                request_list=requests,
                server_url=args.server_url,
                api_key=args.api_key,
                timeout=args.timeout,
                delay=args.delay,
                print_response=args.print_response
            )
            
            # 保存请求详细信息到表格
            if 'request_details' in send_result and send_result['request_details']:
                converter.save_request_details_to_excel(args.benchmark_output, send_result['request_details'])
            
            if send_result['failed'] > 0:
                converter.logger.warning(f"有 {send_result['failed']} 个请求发送失败")
                if send_result['failed'] == send_result['total']:
                    converter.logger.error("所有请求都发送失败")
                    sys.exit(1)
        else:
            converter.logger.info("未配置服务器地址，跳过发送请求步骤")
            
    except KeyboardInterrupt:
        print("\n用户中断操作")
        sys.exit(1)
    except Exception as e:
        print(f"程序执行过程中发生未预期的错误: {e}")
        sys.exit(1)


def run_main():
    """运行主函数的包装器"""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n用户中断操作")
        sys.exit(1)
    except Exception as e:
        print(f"程序执行过程中发生未预期的错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    run_main()
