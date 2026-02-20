#!/bin/bash

# 检查 jq 是否安装
if ! command -v jq &> /dev/null; then
    echo "错误: jq 未安装。请先安装 jq（例如：sudo apt-get install jq）"
    exit 1
fi

# 数据文件路径
DATA_FILE="data.txt"

# 检查数据文件是否存在
if [[ ! -f "$DATA_FILE" ]]; then
    echo "错误: 数据文件 $DATA_FILE 不存在"
    exit 1
fi

# 初始化消息数组
messages=()
request_count=0
total_time=0

# 读取数据文件的每一行
while IFS= read -r line; do
    # 跳过空行
    if [[ -z "$line" ]]; then
        continue
    fi

    # 解析行，提取所有 user: 或 system: 部分
    parts=$(echo "$line" | sed 's/\(user\|system\):/\n\1:/g' | grep -E '^(user|system):')
    
    # 如果当前行没有消息部分，跳过
    if [[ -z "$parts" ]]; then
        continue
    fi
    # echo $parts
    # 处理每个消息部分
    messages=()
    while IFS= read -r part; do
        if [[ -n "$part" ]]; then
            # 提取角色和内容
            role=$(echo "$part" | cut -d: -f1)
            
            # 安全提取内容（处理双引号）
            content=$(echo "$part" | cut -d: -f2- | sed 's/^ //')
            
            # 使用jq安全转义内容中的特殊字符
            escaped_content=$(jq -aRs <<< "$content" | sed 's/^"//;s/"$//')
            
            # 生成消息的JSON对象
            message_json=$(jq -n --arg role "$role" --arg content "$escaped_content" '{role: $role, content: $content}')
            messages+=("$message_json")
        fi
    done <<< "$parts"


    # 构建消息的JSON数组
    messages_json=$(printf '%s\n' "${messages[@]}" | jq -s .)
    
    # 构建完整的请求JSON数据
    json_data=$(jq -n --arg model "Qwen3-32B" --argjson messages "$messages_json" --argjson max_tokens 512 --argjson temperature 0 '{
        model: $model,
        max_tokens: $max_tokens,
        messages: $messages,
        temperature: $temperature
    }')
    # echo $json_data
    # continue
    # 记录开始时间
    start_time=$(date +%s.%N)
    
    # 发送curl请求
    echo "=================================================="
    echo "[请求 #$((++request_count))] 开始时间: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "消息数量: ${#messages[@]}"
    # continue
    # 执行请求并捕获响应
    response=$(curl -s -X POST http://10.57.0.176:8686/v1/chat/completions \
        -H "Content-Type: application/json" \
        -d "$json_data")
    
    # 记录结束时间
    end_time=$(date +%s.%N)
    
    # 计算耗时（秒）
    duration=$(echo "$end_time - $start_time" | bc)
    total_time=$(echo "$total_time + $duration" | bc)
    
    # 输出结果
    echo "结束时间: $(date '+%Y-%m-%d %H:%M:%S')"
    printf "请求耗时: %.3f 秒\n" $duration
    echo "响应内容: $(echo "$response" | jq '.choices[0].message.content')"
    
    # 等待1秒，避免速率限制
    # sleep 1

done < "$DATA_FILE"

# 输出总统计信息
echo "=================================================="
echo "请求完成!"
echo "总请求数: $request_count"
printf "总耗时: %.3f 秒\n" $total_time
printf "平均请求耗时: %.3f 秒\n" $(echo "scale=3; $total_time/$request_count" | bc)