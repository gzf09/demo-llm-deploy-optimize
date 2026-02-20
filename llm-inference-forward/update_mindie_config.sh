#!/bin/bash

# MindIE配置更新脚本
# 用法: ./update_mindie_config.sh [参数选项]

set -e

# 默认配置
CONFIG_FILE="config.json"
OUTPUT_FILE="config_updated.json"
TARGET_DIR="/usr/local/Ascend/mindie/latest/mindie-service/conf"
SERVICE_DIR="/usr/local/Ascend/mindie/latest/mindie-service/bin"
SERVICE_NAME="mindieservice_daemon"

# 帮助函数
show_help() {
    cat << EOF
用法: $0 [选项]

选项:
    -h, --help              显示帮助信息
    
    服务器配置:
    --ip IP                 设置服务器IP地址 (默认: 0.0.0.0)
    --port PORT             设置服务器端口 (默认: 10001)
    
    后端配置:
    --model-name NAME       设置模型名称 (默认: Qwen2.5-72B)
    --model-path PATH       设置模型权重路径 (默认: /dev/shm/Qwen2.5-72B-Instruct_main/)
    --max-seq-len LEN       设置最大序列长度 (默认: 32768)
    --max-input-tokens LEN  设置最大输入token长度 (默认: 32768)
    --max-batch-size SIZE   设置最大批处理大小 (默认: 200)
    --max-prefill-batch SIZE 设置最大预填充批处理大小 (默认: 50)
    --max-prefill-tokens LEN 设置最大预填充token长度 (默认: 32768)
    --npu-devices IDS       设置NPU设备ID (默认: [0,1,2,3])
    
    其他:
    --output FILE           指定输出文件名 (默认: config_updated.json)
    --no-start              不自动启动服务
    
示例:
    $0 --ip 192.168.1.100 --port 8080
    $0 --model-name "MyModel" --model-path "/path/to/model"
    $0 --max-batch-size 100
EOF
}

# 检查jq是否安装
check_jq() {
    if ! command -v jq &> /dev/null; then
        echo "错误: jq未安装，请先安装jq工具"
        echo "安装命令: apt-get install jq 或 yum install jq"
        exit 1
    fi
}

# 解析命令行参数
parse_args() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_help
                exit 0
                ;;
            --ip)
                SERVER_IP="$2"
                shift 2
                ;;
            --port)
                SERVER_PORT="$2"
                shift 2
                ;;
            --model-name)
                MODEL_NAME="$2"
                shift 2
                ;;
            --model-path)
                MODEL_PATH="$2"
                shift 2
                ;;
            --max-seq-len)
                MAX_SEQ_LEN="$2"
                shift 2
                ;;
            --max-input-tokens)
                MAX_INPUT_TOKENS="$2"
                shift 2
                ;;
            --max-batch-size)
                MAX_BATCH_SIZE="$2"
                shift 2
                ;;
            --max-prefill-batch)
                MAX_PREFILL_BATCH="$2"
                shift 2
                ;;
            --max-prefill-tokens)
                MAX_PREFILL_TOKENS="$2"
                shift 2
                ;;
            --npu-devices)
                NPU_DEVICES="$2"
                shift 2
                ;;
            --output)
                OUTPUT_FILE="$2"
                shift 2
                ;;
            --no-start)
                NO_START="true"
                shift
                ;;
            *)
                echo "未知参数: $1"
                show_help
                exit 1
                ;;
        esac
    done
}

# 更新JSON配置
update_config() {
    local config="$1"
    local output="$2"
    
    echo "正在更新配置文件..."
    
    # 复制原始配置
    cp "$config" "$output"
    
    # 更新服务器配置
    if [[ -n "$SERVER_IP" ]]; then
        jq --arg ip "$SERVER_IP" '.ServerConfig.ipAddress = $ip' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新服务器IP: $SERVER_IP"
    fi
    
    if [[ -n "$SERVER_PORT" ]]; then
        jq --argjson port "$SERVER_PORT" '.ServerConfig.port = $port' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新服务器端口: $SERVER_PORT"
    fi
    
    
    # 更新后端配置
    if [[ -n "$MODEL_NAME" ]]; then
        jq --arg name "$MODEL_NAME" '.BackendConfig.ModelDeployConfig.ModelConfig[0].modelName = $name' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新模型名称: $MODEL_NAME"
    fi
    
    if [[ -n "$MODEL_PATH" ]]; then
        jq --arg path "$MODEL_PATH" '.BackendConfig.ModelDeployConfig.ModelConfig[0].modelWeightPath = $path' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新模型路径: $MODEL_PATH"
    fi
    
    if [[ -n "$MAX_SEQ_LEN" ]]; then
        jq --argjson len "$MAX_SEQ_LEN" '.BackendConfig.ModelDeployConfig.maxSeqLen = $len' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        jq --argjson len "$MAX_SEQ_LEN" '.BackendConfig.ModelDeployConfig.maxInputTokenLen = $len' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新最大序列长度: $MAX_SEQ_LEN"
    fi
    
    if [[ -n "$MAX_INPUT_TOKENS" ]]; then
        jq --argjson len "$MAX_INPUT_TOKENS" '.BackendConfig.ModelDeployConfig.maxInputTokenLen = $len' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新最大输入token长度: $MAX_INPUT_TOKENS"
    fi
    
    if [[ -n "$MAX_BATCH_SIZE" ]]; then
        jq --argjson size "$MAX_BATCH_SIZE" '.BackendConfig.ScheduleConfig.maxBatchSize = $size' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新最大批处理大小: $MAX_BATCH_SIZE"
    fi
    
    if [[ -n "$MAX_PREFILL_BATCH" ]]; then
        jq --argjson size "$MAX_PREFILL_BATCH" '.BackendConfig.ScheduleConfig.maxPrefillBatchSize = $size' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新最大预填充批处理大小: $MAX_PREFILL_BATCH"
    fi
    
    if [[ -n "$MAX_PREFILL_TOKENS" ]]; then
        jq --argjson tokens "$MAX_PREFILL_TOKENS" '.BackendConfig.ScheduleConfig.maxPrefillTokens = $tokens' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新最大预填充token长度: $MAX_PREFILL_TOKENS"
    fi
    
    if [[ -n "$NPU_DEVICES" ]]; then
        # 将逗号分隔的字符串转换为JSON数组
        local npu_array=$(echo "$NPU_DEVICES" | jq -R 'split(",") | map(tonumber)')
        jq --argjson devices "$npu_array" '.BackendConfig.npuDeviceIds = [$devices]' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 更新NPU设备ID: $NPU_DEVICES"
        
        # 计算worldSize（设备数量）并同步更新
        local world_size=$(echo "$NPU_DEVICES" | jq -R 'split(",") | length')
        jq --argjson size "$world_size" '.BackendConfig.ModelDeployConfig.ModelConfig[0].worldSize = $size' "$output" > "${output}.tmp" && mv "${output}.tmp" "$output"
        echo "✓ 同步更新worldSize: $world_size"
    fi
    
    echo "配置文件更新完成: $output"
}

# 拷贝文件到目标目录
copy_config() {
    local source="$1"
    
    echo "正在拷贝配置文件到目标目录..."
    
    # 检查目标目录是否存在
    if [[ ! -d "$TARGET_DIR" ]]; then
        echo "错误: 目标目录不存在: $TARGET_DIR"
        echo "请确认MindIE服务已正确安装"
        exit 1
    fi
    
    # 备份原始配置
    if [[ -f "$TARGET_DIR/config.json" ]]; then
        cp "$TARGET_DIR/config.json" "$TARGET_DIR/config.json.backup.$(date +%Y%m%d_%H%M%S)"
        echo "✓ 已备份原始配置文件"
    fi
    
    # 拷贝新配置
    cp "$source" "$TARGET_DIR/config.json"
    echo "✓ 配置文件已拷贝到: $TARGET_DIR/config.json"
    
    # 修改文件权限为640
    chmod 640 "$TARGET_DIR/config.json"
    echo "✓ 配置文件权限已设置为640"
}

# 启动服务
start_service() {
    echo "正在启动MindIE服务..."
    
    # 删除输出文件
    if [[ -f "$OUTPUT_FILE" ]]; then
        rm -f "$OUTPUT_FILE"
        echo "✓ 已删除临时输出文件: $OUTPUT_FILE"
    fi
    
    # 检查服务目录是否存在
    if [[ ! -d "$SERVICE_DIR" ]]; then
        echo "错误: 服务目录不存在: $SERVICE_DIR"
        echo "请确认MindIE服务已正确安装"
        exit 1
    fi
    
    # 检查服务程序是否存在
    if [[ ! -f "$SERVICE_DIR/$SERVICE_NAME" ]]; then
        echo "错误: 服务程序不存在: $SERVICE_DIR/$SERVICE_NAME"
        echo "请确认MindIE服务已正确安装"
        exit 1
    fi
    
    # 切换到服务目录并启动
    cd "$SERVICE_DIR"
    echo "正在执行: ./$SERVICE_NAME"
    
    ./"$SERVICE_NAME"
    # # 后台启动服务
    # nohup ./"$SERVICE_NAME" > mindie_service.log 2>&1 &
    # local pid=$!
    
    # echo "✓ MindIE服务已启动，PID: $pid"
    # echo "✓ 日志文件: $SERVICE_DIR/mindie_service.log"
    
    # # 等待几秒检查服务状态
    # sleep 3
    # if kill -0 "$pid" 2>/dev/null; then
    #     echo "✓ 服务运行正常"
    # else
    #     echo "✗ 服务启动失败，请检查日志文件"
    #     exit 1
    # fi
}

# 主函数
main() {
    echo "=== MindIE配置更新工具 ==="
    echo
    
    # 检查依赖
    check_jq
    
    # 检查配置文件
    if [[ ! -f "$CONFIG_FILE" ]]; then
        echo "错误: 配置文件不存在: $CONFIG_FILE"
        exit 1
    fi
    
    # 解析参数
    parse_args "$@"
    
    # 更新配置
    update_config "$CONFIG_FILE" "$OUTPUT_FILE"
    echo
    
    # 拷贝配置
    copy_config "$OUTPUT_FILE"
    echo
    
    # 启动服务（除非指定了--no-start）
    if [[ "$NO_START" != "true" ]]; then
        start_service
    else
        echo "✓ 已跳过服务启动（使用了--no-start参数）"
    fi
    
    echo
    echo "=== 配置更新完成 ==="
    echo "新配置文件: $OUTPUT_FILE"
    echo "目标配置文件: $TARGET_DIR/config.json"
}

# 脚本入口
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi