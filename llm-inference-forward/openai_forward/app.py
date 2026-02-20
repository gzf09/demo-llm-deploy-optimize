from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from . import __version__
from .config.settings import (
    BENCHMARK_MODE,
    RATE_LIMIT_BACKEND,
    RATE_LIMIT_STRATEGY,
    dynamic_request_rate_limit,
    get_limiter_key,
    show_startup,
)
from .forward import ForwardManager
from .helper import normalize_route as normalize_route_path

from functools import wraps
import asyncio
from collections import defaultdict
import json
import time
import uuid
from datetime import datetime
import os
import csv
from transformers import AutoTokenizer
import pandas as pd
from fastapi.responses import JSONResponse

forward_manager = ForwardManager()

limiter = Limiter(
    key_func=get_remote_address,  # 使用更合适的key函数
    strategy=RATE_LIMIT_STRATEGY,
    storage_uri=RATE_LIMIT_BACKEND,
)

# 添加请求队列和后台任务控制
# request_queue = asyncio.LifoQueue() # 先进后出队列
request_queue = asyncio.Queue()
shutdown_event = asyncio.Event()
from .config.settings import TOKENIZER_CONFIG

# 全局变量，保存所有正在处理的请求ID
active_requests = set()
# 保护 active_requests 的锁
active_requests_lock = asyncio.Lock()
# 记录上次打印统计信息后是否有新的请求到来
new_requests_since_last_print = False
# 记录上次请求处理时间，用于60秒超时检查
last_request_time = time.time()

def remove_prefix(s, prefix):
    # python3.9 才有removeprefix方法
    if s.startswith(prefix):
        return s[len(prefix):]
    return s


def format_time_to_ymdhmsms(timestamp):
    """将时间戳转换为年月日时分秒毫秒格式"""
    if timestamp == 0:
        return "0"
    
    # 将时间戳转换为datetime对象
    dt = datetime.fromtimestamp(timestamp)
    
    # 格式化为年月日时分秒毫秒
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]  # 去掉微秒的最后3位，保留毫秒

# 性能监控数据结构
class PerformanceMonitor:
    def __init__(self):
        self.request_stats = []
        self.lock = asyncio.Lock()
        self.requests_per_second = 0
        self.last_second_requests = []
        self.last_update_time = time.time()
        
        # 文件管理相关属性
        self.max_records_per_file = 1000
        self.current_file_index = 0
        self.current_file_record_count = 0
        self.base_filename = ""
        self.results_dir = "results"
        
        # 跟踪上次打印时的统计信息
        self.last_print_stats_count = 0
        
        # 确保results目录存在
        if not os.path.exists(self.results_dir):
            os.makedirs(self.results_dir)
    
    async def add_request_stat(self, stat):
        async with self.lock:
            self.request_stats.append(stat)
            # 更新每秒请求数
            self._update_requests_per_second()
            
            # 检查是否需要导出并清空数据
            if len(self.request_stats) >= self.max_records_per_file:
                print(f"已达到 {self.max_records_per_file} 条记录，准备导出数据...")
                await self.export_to_csv(increment_count=True)
                # 清空内存中的数据，避免内存占用过多
                self.request_stats = []
    
    def _update_requests_per_second(self):
        """更新每秒处理的请求数"""
        current_time = time.time()
        
        # 如果已经过去了一秒，重置计数
        if current_time - self.last_update_time >= 1.0:
            self.requests_per_second = len(self.last_second_requests)
            self.last_second_requests = []
            self.last_update_time = current_time
        
        # 添加当前请求到这一秒的请求列表
        self.last_second_requests.append(current_time)
    
    def _get_current_filenames(self):
        """获取当前文件名"""
        if not self.base_filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.base_filename = f"performance_data_{timestamp}"
            self.current_file_index = 0
            self.current_file_record_count = 0
        
        file_suffix = f"_{self.current_file_index}" if self.current_file_index > 0 else ""
        
        csv_filename = os.path.join(self.results_dir, f"{self.base_filename}{file_suffix}.csv")
        
        return csv_filename
    
    def _check_and_rotate_file(self):
        """检查是否需要轮转文件"""
        if self.current_file_record_count >= self.max_records_per_file:
            self.current_file_index += 1
            self.current_file_record_count = 0
            print(f"已达到最大记录数限制，创建新文件: 索引 {self.current_file_index}")
    
    def _increment_record_count(self, count=1):
        """增加记录计数"""
        self.current_file_record_count += count
    
    def print_stats(self):
        if not self.request_stats:
            print("暂无性能统计数据")
            return
        
        print("\n=== 性能监控统计 ===")
        print(f"总请求数: {len(self.request_stats)}")
        print(f"当前每秒请求数: {self.requests_per_second}")
        
        total_ttft = sum(stat['ttft'] for stat in self.request_stats)
        avg_ttft = total_ttft / len(self.request_stats)
        print(f"平均TTFT时间: {avg_ttft:.4f}秒")
        
        total_tpot = sum(stat['tpot'] for stat in self.request_stats if stat['tpot'] > 0)
        valid_tpot_count = len([stat for stat in self.request_stats if stat['tpot'] > 0])
        avg_tpot = total_tpot / valid_tpot_count if valid_tpot_count > 0 else 0
        print(f"平均TPOT时间: {avg_tpot:.4f}秒")
        
        total_tps = sum(stat['tps'] for stat in self.request_stats if stat['tps'] > 0)
        valid_tps_count = len([stat for stat in self.request_stats if stat['tps'] > 0])
        avg_tps = total_tps / valid_tps_count if valid_tps_count > 0 else 0
        print(f"平均TPS: {avg_tps:.2f}")
        
        total_processing_time = sum(stat['processing_time'] for stat in self.request_stats)
        avg_processing_time = total_processing_time / len(self.request_stats)
        print(f"平均处理时间: {avg_processing_time:.4f}秒")
        
        print("\n最近50个请求的详细信息:")
        # 表头
        header = "| 序号 | Model          | Prompt   | 代理Token  | Cached  | Completion   | Total  | TTFT(ms)  | TPOT(ms)  | TPS     | 到达时间               | 完成时间             | 处理时间(ms)  |"
        separator = "|------|---------------|----------|------------|---------|--------------|---------|-----------|-----------|---------|-----------------------|-----------------------|--------------|"
        print(header)
        print(separator)
        
        # 数据行
        for i, stat in enumerate(self.request_stats[-50:]):
            row = f"| {i+1:>4} | {stat['model'] or 'N/A':<14} | {stat['prompt_tokens']:>8} | {stat['forward_cal_token_count']:>10} | {stat['num_cached_tokens']:>7} | {stat['completion_tokens']:>11} | {stat['total_tokens']:>7} | {stat['ttft']:>9.4f} | {stat['tpot']:>9.4f} | {stat['tps']:>7.2f} | {stat['arrival_time']:<21} | {stat['completion_time']:<21} | {stat['processing_time']:>12.4f} |"
            print(row)
        print("==================\n")
        
        # 更新上次打印时的统计数量
        self.last_print_stats_count = len(self.request_stats)
        
        # 导出到Excel（超时触发时不增加计数）
        asyncio.create_task(self.export_to_csv(increment_count=False))

    async def export_to_csv(self, increment_count=True):
        """将性能统计数据导出到CSV、Excel和JSON文件
        
        Args:
            increment_count: 是否增加记录计数
        """
        if not self.request_stats:
            print("暂无性能统计数据可导出")
            return
        
        # 检查是否需要轮转文件
        self._check_and_rotate_file()
        
        try:
            # 获取当前文件名
            csv_filename = self._get_current_filenames()
            
            # 计算统计数据
            total_requests = len(self.request_stats)
            current_rps = self.requests_per_second
            
            total_ttft = sum(stat['ttft'] for stat in self.request_stats)
            avg_ttft = total_ttft / total_requests if total_requests > 0 else 0
            
            total_tpot = sum(stat['tpot'] for stat in self.request_stats if stat['tpot'] > 0)
            valid_tpot_count = len([stat for stat in self.request_stats if stat['tpot'] > 0])
            avg_tpot = total_tpot / valid_tpot_count if valid_tpot_count > 0 else 0
            
            total_tps = sum(stat['tps'] for stat in self.request_stats if stat['tps'] > 0)
            valid_tps_count = len([stat for stat in self.request_stats if stat['tps'] > 0])
            avg_tps = total_tps / valid_tps_count if valid_tps_count > 0 else 0
            
            total_processing_time = sum(stat['processing_time'] for stat in self.request_stats)
            avg_processing_time = total_processing_time / total_requests if total_requests > 0 else 0
            
            # 写入统计摘要到CSV
            summary_data = [
                ["总请求数", total_requests],
                ["当前每秒请求数", current_rps],
                ["平均TTFT时间(秒)", f"{avg_ttft:.4f}"],
                ["平均TPOT时间(秒)", f"{avg_tpot:.4f}"],
                ["平均TPS", f"{avg_tps:.2f}"],
                ["平均处理时间(秒)", f"{avg_processing_time:.4f}"],
                ["导出时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
            ]
            
            # 写入详细数据到CSV（包含messages信息和response内容）
            headers = [
                "序号", "Model", "Prompt", "代理Token", "Cached",
                "Completion", "Total", "TTFT(ms)", "TPOT(ms)", "TPS",
                "到达时间", "完成时间", "处理时间(ms)", "消息数量", "消息内容", "响应内容"
            ]
            
            detailed_data = []
                
            for i, stat in enumerate(self.request_stats):
                # 获取messages信息
                messages = stat.get('messages', [])
                messages_count = len(messages)
                
                # 直接将messages数组转换为JSON字符串，保持原始格式
                try:
                    messages_content = json.dumps(messages, ensure_ascii=False)
                except Exception as e:
                    print(f"转换messages为JSON时出错: {e}")
                    messages_content = str(messages)
                
                # 获取响应内容并格式化
                response_content = stat.get('response_content', '')
                formatted_response_content = response_content.replace('\n', ' ').replace('\r', ' ').replace('"', '""')
                
                row = [
                    i + 1,
                    stat.get('model', 'N/A'),
                    float(stat.get('prompt_tokens', 0)),
                    float(stat.get('forward_cal_token_count', 0)),
                    float(stat.get('num_cached_tokens', 0)),
                    float(stat.get('completion_tokens', 0)),
                    float(stat.get('total_tokens', 0)),
                    float(stat.get('ttft', 0)),
                    float(stat.get('tpot', 0)),
                    float(stat.get('tps', 0)),
                    stat.get('arrival_time', ''),
                    stat.get('completion_time', ''),
                    float(stat.get('processing_time', 0)),
                    messages_count,
                    messages_content,  # 用引号包裹，避免CSV中的逗号问题
                    formatted_response_content # 用引号包裹响应内容，避免CSV中的逗号问题
                ]
                detailed_data.append(row)
            
            # 计算平均值
            if detailed_data:
                # 计算平均TTFT
                avg_ttft = sum(float(row[7]) for row in detailed_data) / len(detailed_data)
                # 计算平均TPOT
                avg_tpot = sum(float(row[8]) for row in detailed_data) / len(detailed_data)
                # 计算平均TPS
                avg_tps = sum(float(row[9]) for row in detailed_data) / len(detailed_data)
                # 计算平均处理时间
                avg_processing_time = sum(float(row[12]) for row in detailed_data) / len(detailed_data)
                # 计算平均prompt_tokens
                avg_prompt_tokens = sum(float(row[2]) for row in detailed_data) / len(detailed_data)
                # 计算平均forward_cal_token_count
                avg_forward_cal_token_count = sum(float(row[3]) for row in detailed_data) / len(detailed_data)
                # 计算平均num_cached_tokens
                avg_num_cached_tokens = sum(float(row[4]) for row in detailed_data) / len(detailed_data)
                # 计算平均completion_tokens
                avg_completion_tokens = sum(float(row[5]) for row in detailed_data) / len(detailed_data)
                # 计算平均total_tokens
                avg_total_tokens = sum(float(row[6]) for row in detailed_data) / len(detailed_data)
                
                # 添加平均值行到详细数据
                avg_row = [
                    "平均值",
                    "",
                    float(avg_prompt_tokens),
                    float(avg_forward_cal_token_count),
                    float(avg_num_cached_tokens),
                    float(avg_completion_tokens),
                    float(avg_total_tokens),
                    float(avg_ttft),
                    float(avg_tpot),
                    float(avg_tps),
                    "",
                    "",
                    float(avg_processing_time),
                    "",
                    "",
                    ""  # 响应内容列的平均值为空
                ]
                detailed_data.append(avg_row)
            
            try:
                # 写入统计摘要到CSV
                summary_df = pd.DataFrame(summary_data, columns=["统计项目", "数值"])
                summary_csv_filename = csv_filename.replace('.csv', '_summary.csv')
                # summary_df.to_csv(summary_csv_filename, index=False, encoding='utf-8-sig')
                
                # 写入详细数据到CSV
                details_df = pd.DataFrame(detailed_data, columns=headers)
                details_df.to_csv(csv_filename, index=False, encoding='utf-8-sig')
                
                # 导出Excel文件
                excel_filename = csv_filename.replace('.csv', '.xlsx')
                # summary_excel_filename = summary_csv_filename.replace('.csv', '.xlsx')
                
                # 创建Excel写入器
                with pd.ExcelWriter(excel_filename, engine='openpyxl') as writer:
                    # 写入详细数据到Excel的第一个工作表
                    details_df.to_excel(writer, sheet_name='详细数据', index=False)
                    
                    # 写入统计摘要到Excel的第二个工作表
                    summary_df.to_excel(writer, sheet_name='统计摘要', index=False)
                
                # 导出JSON文件
                json_filename = csv_filename.replace('.csv', '.json')
                summary_json_filename = summary_csv_filename.replace('.csv', '.json')
                
                # 准备JSON数据
                json_data = {
                    "summary": dict(summary_data),  # 将统计摘要转换为字典
                    "details": []  # 详细数据列表
                }
                
                # 将详细数据转换为字典列表
                for i, row in enumerate(detailed_data):
                    if i < len(detailed_data) - 1:  # 排除平均值行
                        row_dict = {}
                        for j, header in enumerate(headers):
                            row_dict[header] = row[j]
                        json_data["details"].append(row_dict)
                
                # 写入JSON文件
                with open(json_filename, 'w', encoding='utf-8') as f:
                    json.dump(json_data, f, ensure_ascii=False, indent=2)
                
                # 单独写入统计摘要JSON文件
                summary_json_data = dict(summary_data)
                with open(summary_json_filename, 'w', encoding='utf-8') as f:
                    json.dump(summary_json_data, f, ensure_ascii=False, indent=2)
                
                print(f"性能数据已导出到CSV文件: {csv_filename}")
                print(f"统计摘要已导出到CSV文件: {summary_csv_filename}")
                print(f"性能数据和统计摘要已导出到Excel文件: {excel_filename}")
                print(f"性能数据已导出到JSON文件: {json_filename}")
                print(f"统计摘要已导出到JSON文件: {summary_json_filename}")
            except Exception as csv_error:
                print(f"导出CSV、Excel和JSON文件时发生错误: {csv_error}")
            
            # 根据参数决定是否更新记录计数
            if increment_count:
                self._increment_record_count(len(self.request_stats))
            
        except Exception as e:
            print(f"导出文件时发生错误: {e}")

    def print_current_request(self, stat):
        """打印当前请求的详细信息（使用表格格式）"""
        # print("\n=== 当前请求信息 ===")
        # 表头
        header = "| 序号 | Model          | Prompt   | 代理Token  | Cached  | Completion   | Total  | TTFT(ms)  | TPOT(ms)  | TPS     | 到达时间               | 完成时间             | 处理时间(ms)  |"
        separator = "|------|---------------|----------|------------|---------|--------------|---------|-----------|-----------|---------|-----------------------|-----------------------|--------------|"
        print(header)
        print(separator)
        
        # 数据行
        row = f"| {1:>4} | {stat['model'] or 'N/A':<14} | {stat['prompt_tokens']:>8} | {stat['forward_cal_token_count']:>10} | {stat['num_cached_tokens']:>7} | {stat['completion_tokens']:>11} | {stat['total_tokens']:>7} | {stat['ttft']:>9.4f} | {stat['tpot']:>9.4f} | {stat['tps']:>7.2f} | {stat['arrival_time']:<21} | {stat['completion_time']:<21} | {stat['processing_time']:>12.4f} |"
        print(row)
        print("==================\n")

performance_monitor = PerformanceMonitor()
    

class TokenCounter:
    def __init__(self):
        self.tokenizer = None
        
    async def initialize(self):
        if self.tokenizer is None:
            self.tokenizer = AutoTokenizer.from_pretrained(
                TOKENIZER_CONFIG["model_path"],
                trust_remote_code=TOKENIZER_CONFIG["trust_remote_code"]
            )
            
    async def get_tokens_count(self, request: Request) -> tuple[int, list]:
        try:
            # 先解析请求体，确保即使tokenizer初始化失败也能返回messages
            body = json.loads(await request.body())
            messages = body.get('messages', [])
            
            # 尝试初始化tokenizer
            try:
                await self.initialize()
                # 确保 tokenizer 已初始化
                assert self.tokenizer is not None, "Tokenizer not initialized"
                
                token_count = 0
                # /v1/completion接口
                # token_count = len(self.tokenizer.encode(body['prompt']))
                # token_count = len(self.tokenizer.encode(body['messages'][0]['content']))
                # /v1/chat/completion接口
                for message in messages:
                    content = message['content']
                    if isinstance(content, list):
                        for text in content:
                            token_count += len(self.tokenizer.encode(text['text']))
                    else:
                        token_count += len(self.tokenizer.encode(message['content']))
                
                return token_count, messages
            except Exception as tokenizer_error:
                print(f'Tokenizer initialization error: {tokenizer_error}')
                # 如果tokenizer初始化失败，返回0 token_count但仍然返回messages
                return 0, messages
        except Exception as e:
            print(f'Request parsing error: {e}')
            return 0, []

token_counter = TokenCounter()

class RequestProcessor:
    def __init__(self):
        from openai_forward.config.settings import MAX_CONTENT_LENGTH
        self.MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH  # 最大允许内容长度
        self.window_total = 0
        self.window_lock = asyncio.Lock()
        
    async def process_single_request(self, request, original_proxy, future, request_arrival_time, request_id):
        """处理单个请求"""
        
        token_count, messages = await token_counter.get_tokens_count(request)
        try:
            # 等待窗口空间
            await self.wait_for_window_space(token_count)
            
            async with self.window_lock:
                self.window_total += token_count
                
            return await self.handle_streaming_response(request, original_proxy, future, token_count, request_arrival_time, request_id, messages)
            
        except Exception as e:
            if not future.done():
                future.set_exception(e)
            async with self.window_lock:
                self.window_total -= token_count
            stat = {
                    'request_id': request_id,
                    'model': None,
                    'arrival_time': format_time_to_ymdhmsms(request_arrival_time),
                    'completion_time': 0,
                    'ttft': 0,
                    'tpot': 0,
                    'tps': 0,
                    'processing_time': 0,
                    'forward_cal_token_count': 0,
                    'chunk_count': 0,
                    'prompt_tokens': 0,
                    'total_tokens': 0,
                    'num_cached_tokens': 0,
                    'completion_tokens': 0,
                    'messages': messages  # 添加 messages 信息
                }
            await performance_monitor.add_request_stat(stat)
            # 请求完成，从正在处理的请求集合中移除
            async with active_requests_lock:
                active_requests.discard(request_id)
            raise
            
    async def wait_for_window_space(self, token_count):
        """等待直到窗口有足够空间"""
        # 如果 MAX_CONTENT_LENGTH 为正无穷，则不进行限制
        if self.MAX_CONTENT_LENGTH == float('inf'):
            return True
        
        # 大于最大token长度，只能单独执行
        if token_count > self.MAX_CONTENT_LENGTH:
            while (not shutdown_event.is_set()) and (self.window_total != 0):
                await asyncio.sleep(0)
        else:
            while (not shutdown_event.is_set()) and (self.window_total + token_count > self.MAX_CONTENT_LENGTH):
                await asyncio.sleep(0)
        return True
    
    async def handle_streaming_response(self, request, original_proxy, future, token_count, request_arrival_time, request_id, messages):
        """处理流式响应"""
        try:
            payload = await request.body()
            
            # 解析payload并添加stream_options
            try:
                payload_dict = json.loads(payload)
                
                # 检查stream参数，记录原始值
                original_stream = payload_dict.get('stream', False)
                force_stream_conversion = False
                
                if original_stream is False:
                    # 将stream改为true发送给转发服务器
                    payload_dict['stream'] = True
                    force_stream_conversion = True
                
                # 检查stream_options并记录原始的include_usage设置
                if 'stream_options' not in payload_dict or not isinstance(payload_dict['stream_options'], dict):
                    payload_dict['stream_options'] = {}
                    original_include_usage = False
                else:
                    original_include_usage = payload_dict['stream_options'].get('include_usage', False)
                
                # 为了获取usage信息，我们仍然需要设置include_usage为True
                payload_dict['stream_options']['include_usage'] = True
                
                # 修改request的body
                modified_payload = json.dumps(payload_dict).encode('utf-8')
                request._body = modified_payload
                # 更新content-length header
                if hasattr(request, 'headers'):
                    request.headers.__dict__['_list'] = [
                        (k.encode('utf-8'), v.encode('utf-8'))
                        for k, v in request.headers.items()
                        if k.lower() != 'content-length'
                    ] + [('content-length'.encode('utf-8'), str(len(modified_payload)).encode('utf-8'))]
                    
                # 将原始stream值、转换标志和include_usage设置存储到request对象中，供后续使用
                request._original_stream = original_stream
                request._force_stream_conversion = force_stream_conversion
                request._original_include_usage = original_include_usage
            except json.JSONDecodeError:
                # 如果JSON解析失败，保持原始payload不变
                request._original_stream = True
                request._force_stream_conversion = False
            response = await original_proxy(request)
            future.set_result(response)
            
            # 检查是否需要将流式响应转换为非流式响应
            if hasattr(request, '_force_stream_conversion') and request._force_stream_conversion:
                # 需要转换：收集所有流式数据并组合成完整响应
                original_iterator = response.body_iterator
                response.body_iterator = self.create_non_streaming_response_iterator(original_iterator, token_count, request_arrival_time, request_id, request._original_include_usage, messages)
            else:
                # 不需要转换：使用原有的流式处理逻辑
                original_iterator = response.body_iterator
                response.body_iterator = self.create_response_iterator(original_iterator, token_count, request_arrival_time, request_id, request._original_include_usage, messages)
            return response
            
        except Exception as e:
            if not future.done():
                future.set_exception(e)
            raise
            
    async def create_response_iterator(self, original_iterator, token_count, request_arrival_time, request_id, original_include_usage, messages):
        """创建响应迭代器并管理窗口计数"""
        first_token_time = None
        model = None
        chunk_count = 0
        prompt_tokens = 0
        total_tokens = 0
        num_cached_tokens = 0
        completion_tokens = 0
        response_content = []  # 用于收集响应内容
        try:
            async for chunk_bytes in original_iterator:
                chunk = remove_prefix(chunk_bytes.decode('utf-8'), "data:").strip()
                if chunk == '':
                    continue
                if chunk != "[DONE]":
                    data = json.loads(chunk)
                    # response error?
                    choices = data.get("choices", [])
                    if data.get("usage"):
                        prompt_tokens = data["usage"].get("prompt_tokens", 0)
                        completion_tokens = data["usage"].get("completion_tokens", 0)
                        total_tokens = data["usage"].get("total_tokens", 0)
                        # 适配sglang
                        prompt_tokens_details = data.get("usage").get("prompt_tokens_details", {}) or {}
                        num_cached_tokens = prompt_tokens_details.get("cached_tokens", data.get("usage").get("num_cached_tokens", 0))
                        model  = data['model']
                        # 如果原始请求中没有设置include_usage，则不返回usage信息块
                        if not original_include_usage:
                            # chunk_count += 1
                            continue
                    if choices:
                        delta = choices[0].get("delta", {})
                        if "content" in delta and delta['content']:
                            # 收集响应内容
                            response_content.append(delta['content'])
                            if first_token_time is None:
                                first_token_time = time.time()
                                self.window_total -= token_count
                            else:
                                # output.itl.append(timestamp - most_recent_timestamp)
                                pass
                # chunk_count += 1
                chunk_count = completion_tokens
                yield chunk_bytes
        except Exception as e:
            print(f"处理chunk时发生未知错误: {e}")

        # 在流式响应完成后记录性能数据
        completion_time = time.time()
        
        # 计算性能指标
        ttft = first_token_time - request_arrival_time if first_token_time else 0
        processing_time = completion_time - request_arrival_time
        tpot = (completion_time - first_token_time) / (chunk_count - 1) if chunk_count > 1 and first_token_time else 0
        tps = (chunk_count - 1) / (completion_time - first_token_time) if chunk_count > 1 and first_token_time and completion_time > first_token_time else 0
        
        # 将收集的响应内容合并为字符串
        full_response_content = ''.join(response_content) if response_content else ""
        
        # 创建性能统计对象
        stat = {
            'request_id': request_id,
            'model': model,
            'arrival_time': format_time_to_ymdhmsms(request_arrival_time),
            'completion_time': format_time_to_ymdhmsms(completion_time),
            'ttft': float(ttft * 1000),
            'tpot': float(tpot * 1000),
            'tps': float(tps),
            'processing_time': float(processing_time * 1000),
            'forward_cal_token_count': token_count,
            'chunk_count': chunk_count,
            'prompt_tokens': prompt_tokens,
            'total_tokens': total_tokens,
            'num_cached_tokens': num_cached_tokens,
            'completion_tokens': completion_tokens,
            'messages': messages,  # 添加 messages 信息
            'response_content': full_response_content  # 添加响应内容
        }
        # 打印当前请求信息
        performance_monitor.print_current_request(stat)

        # 添加到性能监控器
        await performance_monitor.add_request_stat(stat)
        
        # 请求完成，从正在处理的请求集合中移除
        async with active_requests_lock:
            active_requests.discard(request_id)

    async def create_non_streaming_response_iterator(self, original_iterator, token_count, request_arrival_time, request_id, original_include_usage, messages):
        """创建非流式响应迭代器，将流式响应转换为单个完整响应"""
        first_token_time = None
        model = None
        chunk_count = 0
        prompt_tokens = 0
        total_tokens = 0
        num_cached_tokens = 0
        completion_tokens = 0
        
        # 收集所有流式数据
        all_chunks = []
        content_parts = []
        reasoning_content_parts = []
        usage_data = None
        finish_reason = "stop"
        matched_stop = None
        
        async for chunk_bytes in original_iterator:
            try:
                chunk = remove_prefix(chunk_bytes.decode('utf-8'), "data:").strip()
                if chunk != "[DONE]":
                    try:
                        data = json.loads(chunk)
                        # response error?
                        choices = data.get("choices", [])
                        if data.get("usage"):
                            # 这是usage信息
                            usage_data = data.get("usage")
                            prompt_tokens = usage_data.get("prompt_tokens", 0)
                            completion_tokens = usage_data.get("completion_tokens", 0)
                            total_tokens = usage_data.get("total_tokens", 0)
                            prompt_tokens_details = usage_data.get("prompt_tokens_details", {}) or {}
                            num_cached_tokens = prompt_tokens_details.get("cached_tokens", usage_data.get("num_cached_tokens", 0))
                            model = data.get('model', '')
                        if choices:
                            # 这是内容chunk
                            choice = choices[0]
                            delta = choice.get("delta", {})
                            
                            # 处理content字段
                            if "content" in delta:
                                content_parts.append(delta["content"])
                                if first_token_time is None:
                                    first_token_time = time.time()
                                    self.window_total -= token_count
                            
                            # 处理reasoning_content字段
                            if "reasoning_content" in delta:
                                reasoning_content_parts.append(delta["reasoning_content"])
                                if first_token_time is None:
                                    first_token_time = time.time()
                                    self.window_total -= token_count
                            
                            # 处理finish_reason和matched_stop
                            if "finish_reason" in choice:
                                finish_reason = choice["finish_reason"]
                            if "matched_stop" in choice:
                                matched_stop = choice["matched_stop"]
                    except Exception as e:
                        print(f"非流式响应处理JSON数据时发生错误: {e}, chunk内容: {chunk}")
                        # 其他错误也跳过这个chunk
                        raise
                # chunk_count += 1
                chunk_count = completion_tokens
                all_chunks.append(chunk_bytes)
            except UnicodeDecodeError as e:
                print(f"非流式响应UTF-8解码错误: {e}, chunk内容: {chunk_bytes}")
                continue
            except Exception as e:
                print(f"非流式响应处理chunk时发生未知错误: {e}, chunk内容: {chunk_bytes}")
                continue
        
        # 组合成完整的非流式响应
        complete_content = "".join([part for part in content_parts if part is not None])
        # 适配sglang
        complete_reasoning_content = "".join([part for part in reasoning_content_parts if part is not None]) if reasoning_content_parts else None
        
        # 创建非流式响应格式
        message_data = {
            "role": "assistant",
            "content": complete_content if complete_content else None
        }
        
        # 如果有reasoning_content，添加到message中
        if complete_reasoning_content:
            message_data["reasoning_content"] = complete_reasoning_content
        
        choice_data = {
            "index": 0,
            "message": message_data,
            "finish_reason": finish_reason
        }
        
        # 如果有matched_stop，添加到choice中
        if matched_stop is not None:
            choice_data["matched_stop"] = matched_stop
        
        non_streaming_response = {
            "id": request_id,
            "object": "chat.completion",
            "created": int(request_arrival_time),
            "model": model or "unknown",
            "choices": [choice_data]
        }
        
        # 添加usage信息（如果存在且原始请求中设置了include_usage）
        if usage_data and original_include_usage:
            non_streaming_response["usage"] = usage_data
        
        # 将完整响应作为单个chunk返回
        response_json = json.dumps(non_streaming_response, ensure_ascii=False)
        yield f"{response_json}\n\n".encode('utf-8')
        # yield f"data: {response_json}\n\n".encode('utf-8')
        # yield b"data: [DONE]\n\n"
        
        # 在流式响应完成后记录性能数据
        completion_time = time.time()
        
        # 计算性能指标
        ttft = first_token_time - request_arrival_time if first_token_time else 0
        processing_time = completion_time - request_arrival_time
        tpot = (completion_time - first_token_time) / (chunk_count - 1) if chunk_count > 1 and first_token_time else 0
        tps = (chunk_count - 1) / (completion_time - first_token_time) if chunk_count > 1 and first_token_time and completion_time > first_token_time else 0
        
        # 创建性能统计对象
        stat = {
            'request_id': request_id,
            'model': model,
            'arrival_time': format_time_to_ymdhmsms(request_arrival_time),
            'completion_time': format_time_to_ymdhmsms(completion_time),
            'ttft': float(ttft * 1000),
            'tpot': float(tpot * 1000),
            'tps': float(tps),
            'processing_time': float(processing_time * 1000),
            'forward_cal_token_count': token_count,
            'chunk_count': chunk_count,
            'prompt_tokens': prompt_tokens,
            'total_tokens': total_tokens,
            'num_cached_tokens': num_cached_tokens,
            'completion_tokens': completion_tokens,
            'messages': messages,  # 添加 messages 信息
            'response_content': complete_content  # 添加响应内容
        }
        # 打印当前请求信息
        performance_monitor.print_current_request(stat)

        # 添加到性能监控器
        await performance_monitor.add_request_stat(stat)
        
        # 请求完成，从正在处理的请求集合中移除
        async with active_requests_lock:
            active_requests.discard(request_id)

async def process_queue():
    """处理请求队列的主循环"""
    processor = RequestProcessor()
    global active_requests, new_requests_since_last_print, last_request_time, performance_monitor
    
    # 预创建 shutdown_event 任务，可以重用
    shutdown_task = asyncio.create_task(shutdown_event.wait())
    
    try:
        # 创建60秒超时任务
        timeout_task = asyncio.create_task(asyncio.sleep(60))
        
        while not shutdown_event.is_set():
            try:
                # 只创建队列获取任务
                get_task = asyncio.create_task(request_queue.get())
                wait_tasks = [get_task, shutdown_task, timeout_task]
                
                done, pending = await asyncio.wait(
                    wait_tasks,
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # 只取消队列获取任务和超时任务（如果未完成）
                for task in pending:
                    if task != shutdown_task:  # 不要取消 shutdown_task
                        task.cancel()
                
                # 如果关闭事件被触发，退出循环
                if shutdown_event.is_set():
                    break
                
                # 检查是否是超时任务完成
                if timeout_task in done:
                    # 检查是否超过60秒没有新请求
                    current_time = time.time()
                    if current_time - last_request_time >= 60:
                        # 检查是否需要打印统计信息
                        async with active_requests_lock:
                            is_empty = len(active_requests) == 0
                        if is_empty and request_queue.empty():
                            # 如果从上次打印后有新的请求到来或有新完成的请求，则打印统计信息
                            if new_requests_since_last_print or len(performance_monitor.request_stats) > performance_monitor.last_print_stats_count:
                                print("\n=== 60秒无新请求 - 性能统计 ===")
                                performance_monitor.print_stats()
                                new_requests_since_last_print = False
                    
                    # 重新创建超时任务，用于下一轮检查
                    timeout_task = asyncio.create_task(asyncio.sleep(60))
                # bug这里不能直接在timeout任务中continue，会导致timeout后的get_task请求无法转发
                if get_task in done:
                    # 否则获取队列中的请求
                    request, proxy, future, request_arrival_time = get_task.result()

                    # 标记有新的请求到来
                    new_requests_since_last_print = True
                    # 更新上次请求处理时间
                    last_request_time = time.time()

                    # 生成请求ID并添加到正在处理的请求集合中
                    request_id = str(uuid.uuid4())
                    async with active_requests_lock:
                        active_requests.add(request_id)

                    try:
                        # 处理请求
                        await processor.process_single_request(request, proxy, future, request_arrival_time, request_id)
                    finally:
                        # 无论成功还是失败，都要从正在处理的请求集合中移除
                        # discard() 方法多次调用同一个 id 不会报错
                        async with active_requests_lock:
                            active_requests.discard(request_id)

                    # # 检查是否需要打印统计信息
                    # async with active_requests_lock:
                    #     is_empty = len(active_requests) == 0
                    # if is_empty and request_queue.empty():
                    #     # 如果从上次打印后有新的请求到来，则打印统计信息
                    #     if new_requests_since_last_print:
                    #         print("\n=== 所有请求处理完成 - 性能统计 ===")
                    #         performance_monitor.print_stats()
                    #         new_requests_since_last_print = False
                        
            except Exception as e:
                print(f"处理队列请求时发生错误: {e}")
                
    finally:
        # 最后取消 shutdown_task
        shutdown_task.cancel()

def create_staggered_delay_proxy(original_proxy):
    @wraps(original_proxy)
    async def delayed_proxy(request):
        # 创建一个Future对象来跟踪请求的响应
        future = asyncio.Future()
        # 记录请求到达时间
        request_arrival_time = time.time()
        # 将请求、原始代理方法、Future对象和请求到达时间放入队列
        await request_queue.put((request, original_proxy, future, request_arrival_time))
        try:
            # 等待Future完成，并返回结果
            response = await asyncio.wait_for(future, timeout=None)
            # 请求完成后自动腾出窗口空间
            return response
        except asyncio.CancelledError:
            # 如果Future被取消，返回一个错误响应
            print('Request was cancelled')
            return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"error": "Request was cancelled"})
    

    return delayed_proxy

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup logic
    await forward_manager.start_up()
    
    # 启动后台任务来处理队列中的请求
    process_task = asyncio.create_task(process_queue())
    
    yield
    
    # 设置关闭事件，通知后台任务停止
    shutdown_event.set()
    # 等待后台任务完成
    try:
        await process_task
    except asyncio.CancelledError:
        pass
    
    # 在所有请求处理完成后打印统计信息
    if new_requests_since_last_print or len(performance_monitor.request_stats) > performance_monitor.last_print_stats_count:
        print("\n=== 程序关闭 - 最终性能统计 ===")
        performance_monitor.print_stats()
    
    await forward_manager.shutdown()

app = FastAPI(title="openai-forward", version=__version__, lifespan=lifespan)

app.state.limiter = limiter
# 手动添加异常处理器
@app.exception_handler(RateLimitExceeded)
async def rate_limit_exception_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"message": "Rate limit exceeded"},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def normalize_route(request: Request, call_next):
    path = request.url.path
    request.scope["path"] = normalize_route_path(path)
    response = await call_next(request)
    return response


@app.get(
    "/healthz",
    summary="Perform a Health Check",
    response_description="Return HTTP Status Code 200 (OK)",
    status_code=status.HTTP_200_OK,
)
def healthz(request: Request):
    return "OK"


if BENCHMARK_MODE:
    from .cache.chat.chat_completions import chat_completions_benchmark

    app.add_route(
        "/benchmark/v1/chat/completions",
        route=limiter.limit(dynamic_request_rate_limit)(chat_completions_benchmark),
        methods=["POST"],
    )

from .config.settings import CHAT_COMPLETION_ROUTE

def create_route_handler(obj):
    """创建路由处理器，只有配置的 chat_completion_route 才进入处理逻辑转发，不配置的直接转发"""
    # from .forward.core import GenericForward
    
    async def route_handler(request: Request):
        # 获取请求路径
        route_path = request.url.path
        
        # 检查是否是配置的 chat_completion_route
        if route_path == CHAT_COMPLETION_ROUTE:
            # 配置的 chat_completion_route 进入处理逻辑转发
            delayed_proxy = create_staggered_delay_proxy(obj.reverse_proxy)
            return await delayed_proxy(request)
        else:
            # 不配置的直接转发
            return await obj.reverse_proxy(request)
    
    return route_handler

add_route = lambda obj: app.add_route(
    obj.ROUTE_PREFIX + "{api_path:path}",
    route=create_route_handler(obj),
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH", "TRACE"],
)
[add_route(obj) for obj in forward_manager.openai_objs]
[add_route(obj) for obj in forward_manager.generic_objs]
[add_route(obj) for obj in forward_manager.root_objs]

show_startup()

# yum install leveldb-devel
# python openai_forward/__main__.py run --port 8000