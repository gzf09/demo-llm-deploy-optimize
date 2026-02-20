import csv
import json
import random
import string
import argparse
from datetime import datetime
from transformers import AutoTokenizer, logging

logging.set_verbosity_error()


class DatasetGenerator:
    def __init__(self, tokenizer_path):
        print(f"正在加载Tokenizer: {tokenizer_path}...")
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(tokenizer_path)
            print("Tokenizer加载成功。")
        except Exception as e:
            print(f"错误: 无法加载Tokenizer '{tokenizer_path}'. 请检查模型名称或路径是否正确。")
            print(f"详细错误: {e}")
            exit()
        
        # 生成更丰富的词汇表
        print("正在生成随机Token ID池用于内容填充...")
        random_text = ''.join(random.choices(
            string.ascii_letters + string.digits + string.punctuation + " \n\t",
            k=50000
        ))
        self.vocab_token_ids = self.tokenizer.encode(random_text)
        self.len_vocab = len(self.vocab_token_ids)
        print(f"Token ID池生成完毕，包含 {self.len_vocab} 个Token。")

    
    def generate_tokens(self, num_tokens):
        """从词汇池中生成指定数量的Token ID列表"""
        if not self.vocab_token_ids:
            return []
        seq = random.choices(self.vocab_token_ids, k=int(num_tokens*1.1))
        prompt = self.tokenizer.decode(seq)
        return self.tokenizer.encode(prompt)[:num_tokens]
    
    def generate_prompt_with_cache(self, target_len, cached_len, replay_dataset):
        """生成考虑缓存命中的prompt"""
        if cached_len == 0 or not replay_dataset:
            return self.tokenizer.decode(self.generate_tokens(target_len))
        
        cached_tokens = []
        for data in reversed(replay_dataset):
            if data["input_len"] >= cached_len:
                cached_tokens = self.tokenizer.encode(data["prompt"])[:cached_len]
                break;
        new_tokens = self.generate_tokens(target_len - len(cached_tokens))
        return self.tokenizer.decode(cached_tokens + new_tokens)
    
    def generate_dataset(self, input_csv, output_json):
        """生成完整的数据集
        
        csv数据格式：
        序号,Model,Prompt,代理Token,Cached,Completion,Total,TTFT(ms),TPOT(ms),TPS,到达时间,完成时间,处理时间(ms)
        1,Qwen2.5-7B,143,124,128,1024,1167,1219.6217,6.8569,145.84,2025-09-04 06:45:09.785,2025-09-04 06:45:18.040,8254.7891
        2,Qwen2.5-7B,11761,11748,11760,720,12481,152.8034,8.1294,123.01,2025-09-04 06:45:18.063,2025-09-04 06:45:24.077,6014.1022
        
        """
        print(f"开始从 {input_csv} 读取线上特征数据...")
        
        try:
            with open(input_csv, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                header = next(reader)
                requests_data = []
                for row in reader:
                    requests_data.append({
                        "timestamp": datetime.strptime(row[10], "%Y-%m-%d %H:%M:%S.%f"),
                        "input_len": int(row[2]),
                        "output_len": int(row[5]),
                        "cached_len": int(row[4])
                    })
                
                # 按时间排序
                requests_data.sort(key=lambda x: x["timestamp"])

                print(f"成功读取并排序了 {len(requests_data)} 条请求数据。")
                
        except FileNotFoundError:
            print(f"错误: 输入文件 {input_csv} 未找到。")
            return False
        except Exception as e:
            print(f"读取CSV文件时出错: {e}")
            return False
        
        print("开始生成回放数据集...")
        replay_dataset = []
        last_timestamp = None
        
        for i, req in enumerate(requests_data):
            input_len = req["input_len"]
            output_len = req["output_len"]
            cached_len = req["cached_len"]
            
            # 计算到达间隔时间
            interval = 0
            if last_timestamp:
                delta = req["timestamp"] - last_timestamp
                interval = max(0, delta.total_seconds())
            last_timestamp = req["timestamp"]

            # 生成prompt tokens
            prompt = self.generate_prompt_with_cache(input_len, cached_len, replay_dataset)

            replay_dataset.append({
                "request_id": f"req_{i:06d}",
                "prompt": prompt,
                "input_len": input_len,
                "output_len": output_len,
                "cached_len": cached_len,
                "interval": interval,
                "timestamp": req["timestamp"].isoformat()
            })

        # 保存数据集
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(replay_dataset, f, ensure_ascii=False, indent=2)
        
        
        return True

def main():
    parser = argparse.ArgumentParser(description="大模型请求数据集生成工具")
    parser.add_argument("--input", "-i", default="sample_online_requests.csv", 
                       help="输入CSV文件路径 (默认: sample_online_requests.csv)")
    parser.add_argument("--output", "-o", default="replay_dataset.json", 
                        help="输出JSON文件路径 (默认: replay_dataset.json)")
    parser.add_argument("--tokenizer", "-t", help=f"Tokenizer的路径")
    
    args = parser.parse_args()
    
    # 初始化数据集生成器
    generator = DatasetGenerator(args.tokenizer)
    
    # 生成数据集
    success = generator.generate_dataset(args.input, args.output)
    
    if success:
        print(f"\n数据集生成完成！输出文件: {args.output}")
    else:
        print("数据集生成失败。")

if __name__ == "__main__":
    main()
