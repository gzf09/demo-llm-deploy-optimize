#! /bin/bash
# 读取环境变量并修改 config.json
#
# 可配置的环境变量说明：
#
# 1. NPU_DEVICE_IDS
#    用途: 配置NPU设备ID
#    格式: 逗号分隔的设备ID列表（例如：0,1,2）
#    作用: 自动计算 worldSize（设备数量），修改 config.json 中的 npuDeviceIds 和 worldSize 配置项
#
# 2. CPU_MEM_SIZE
#    用途: 配置CPU内存大小
#    格式: 数值类型
#    作用: 修改 config.json 中的 cpuMemSize 配置项
#
# 3. NPU_MEM_SIZE
#    用途: 配置NPU内存大小
#    格式: 数值类型
#    作用: 修改 config.json 中的 npuMemSize 配置项
#
# 4. MODEL_NAME
#    用途: 配置模型名称
#    格式: 字符串类型
#    作用: 修改 config.json 中的 modelName 配置项
#
# 5. MODEL_WEIGHT_PATH
#    用途: 配置模型权重路径
#    格式: 字符串类型（文件路径）
#    作用: 修改 config.json 中的 modelWeightPath 配置项
#
# 使用说明：
# 这些环境变量会在脚本执行时被检测，如果设置了相应的环境变量，脚本会自动修改当前目录下的
# config.json 文件中的对应配置项。如果未设置某个环境变量，则使用配置文件中的默认值。
#
CONFIG_MODIFIED=false
# 函数：修改 config.json 中的配置项
# 参数：$1=字段名，$2=值，$3=是否为字符串类型（默认为数值类型）
modify_config() {
    local field="$1"
    local value="$2"
    local is_string="$3"
    
    if [ -f "config.json" ]; then
        echo "正在修改 config.json 中的 $field 为: $value"
        
        if [ "$is_string" = "string" ]; then
            # 字符串类型
            sed -i "s#\"$field\" : \".*\",#\"$field\" : \"$value\",#" config.json
        else
            # 数值类型
            sed -i "s/\"$field\"[[:space:]]*:[[:space:]]*-\{0,1\}[0-9][0-9]*[[:space:]]*,*/\"$field\": $value,/" config.json
        fi
        
        return 0
    else
        echo "警告: 当前目录下未找到 config.json 文件"
        return 1
    fi
}

# 函数：处理 NPU 设备配置
modify_npu_device_config() {
    if [ -n "$NPU_DEVICE_IDS" ]; then
        echo "检测到 NPU_DEVICE_IDS 环境变量: $NPU_DEVICE_IDS"
        
        # 将逗号分隔的设备ID转换为数组格式
        IFS=',' read -ra DEVICE_ARRAY <<< "$NPU_DEVICE_IDS"
        
        # 计算 worldSize（设备数量）
        WORLD_SIZE=${#DEVICE_ARRAY[@]}
        
        # 构建 JSON 格式的设备ID数组
        DEVICE_JSON="["
        for i in "${!DEVICE_ARRAY[@]}"; do
            if [ $i -gt 0 ]; then
                DEVICE_JSON="$DEVICE_JSON,"
            fi
            DEVICE_JSON="$DEVICE_JSON${DEVICE_ARRAY[$i]}"
        done
        DEVICE_JSON="$DEVICE_JSON]"
        
        # 修改 config.json 中的 npuDeviceIds 和 worldSize
        if modify_config "npuDeviceIds" "[[$DEVICE_JSON]]"; then
            # 特殊处理 npuDeviceIds 字段
            sed -i "s/\"npuDeviceIds\" : \\[\\[.*\\]\\],/\"npuDeviceIds\" : [[$DEVICE_JSON]],/" config.json
        fi
        modify_config "worldSize" "$WORLD_SIZE"
    else
        echo "未检测到 NPU_DEVICE_IDS 环境变量，使用默认配置"
    fi
}

# 函数：处理 CPU 内存配置
modify_cpu_mem_config() {
    if [ -n "$CPU_MEM_SIZE" ]; then
        echo "检测到 CPU_MEM_SIZE 环境变量: $CPU_MEM_SIZE"
        if modify_config "cpuMemSize" "$CPU_MEM_SIZE"; then
            CONFIG_MODIFIED=true
        fi
    else
        echo "未检测到 CPU_MEM_SIZE 环境变量，使用默认配置"
    fi
}

# 函数：处理 NPU 内存配置
modify_npu_mem_config() {
    if [ -n "$NPU_MEM_SIZE" ]; then
        echo "检测到 NPU_MEM_SIZE 环境变量: $NPU_MEM_SIZE"
        if modify_config "npuMemSize" "$NPU_MEM_SIZE"; then
            CONFIG_MODIFIED=true
        fi
    else
        echo "未检测到 NPU_MEM_SIZE 环境变量，使用默认配置"
    fi
}

# 函数：处理模型名称配置
modify_model_name_config() {
    if [ -n "$MODEL_NAME" ]; then
        echo "检测到 MODEL_NAME 环境变量: $MODEL_NAME"
        if modify_config "modelName" "$MODEL_NAME" "string"; then
            CONFIG_MODIFIED=true
        fi
    else
        echo "未检测到 MODEL_NAME 环境变量，使用默认配置"
    fi
}

# 函数：处理模型权重路径配置
modify_model_weight_path_config() {
    if [ -n "$MODEL_WEIGHT_PATH" ]; then
        echo "检测到 MODEL_WEIGHT_PATH 环境变量: $MODEL_WEIGHT_PATH"
        if modify_config "modelWeightPath" "$MODEL_WEIGHT_PATH" "string"; then
            CONFIG_MODIFIED=true
        fi
    else
        echo "未检测到 MODEL_WEIGHT_PATH 环境变量，使用默认配置"
    fi
}

# 函数：修改 openai-forward-config.yaml 中的 model_path 配置
modify_openai_config_model_path() {
    local app_dir="/home/llm-inference-forward"
     cd "$app_dir"
    echo "切换到应用目录: $app_dir"
    if [ -n "$MODEL_WEIGHT_PATH" ]; then
        echo "检测到 MODEL_WEIGHT_PATH 环境变量: $MODEL_WEIGHT_PATH"
        if [ -f "openai-forward-config.yaml" ]; then
            echo "正在修改 openai-forward-config.yaml 中的 model_path 为: $MODEL_WEIGHT_PATH"
            sed -i "s#model_path: \".*\"#model_path: \"$MODEL_WEIGHT_PATH\"#" openai-forward-config.yaml
            if [ $? -eq 0 ]; then
                echo "openai-forward-config.yaml 中的 model_path 修改成功"
                CONFIG_MODIFIED=true
            else
                echo "错误: openai-forward-config.yaml 中的 model_path 修改失败"
            fi
        else
            echo "警告: 当前目录下未找到 openai-forward-config.yaml 文件"
        fi
    else
        echo "未检测到 MODEL_WEIGHT_PATH 环境变量，使用默认配置"
    fi
}

# 函数：检查配置是否被修改并输出结果
check_config_modification_status() {
    if [ "$CONFIG_MODIFIED" = true ]; then
        echo "config.json 修改完成"
    fi
}

# 函数：复制配置文件到目标目录
copy_config_file() {
    local source_file="config.json"
    local target_dir="/usr/local/Ascend/mindie/latest/mindie-service/conf/"
    local target_file="$target_dir/config.json"
    
    echo "正在复制配置文件到: $target_file"
    if [ -f "$source_file" ]; then
        cp "$source_file" "$target_file"
        if [ $? -eq 0 ]; then
            echo "配置文件复制成功"
            return 0
        else
            echo "错误: 配置文件复制失败"
            return 1
        fi
    else
        echo "错误: 源文件 $source_file 不存在"
        return 1
    fi
}

# 函数：启动 MindIE 服务
start_mindie_service() {
    local service_dir="/usr/local/Ascend/mindie/latest/mindie-service/bin/"
    local app_dir="/home/llm-inference-forward"
    
    echo "正在启动 MindIE 服务..."
    if [ -d "$service_dir" ]; then
        cd "$service_dir"
        echo "切换到服务目录: $service_dir"
        ./mindieservice_daemon &
        echo "MindIE 服务已在后台启动"
        sleep 20
        echo "等待服务启动完成..."
    else
        echo "警告: 服务目录 $service_dir 不存在"
    fi
    
    if [ -d "$app_dir" ]; then
        cd "$app_dir"
        echo "切换到应用目录: $app_dir"
        aifd run
        echo "应用已启动"
    else
        echo "警告: 应用目录 $app_dir 不存在"
    fi
}

# # 调用函数执行操作
# 调用函数修改配置
modify_npu_device_config
modify_cpu_mem_config
modify_npu_mem_config
modify_model_name_config
modify_model_weight_path_config
modify_openai_config_model_path
check_config_modification_status
copy_config_file
start_mindie_service