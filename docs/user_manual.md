# 图纸参数提取与MSOP自动生成系统 - 用户手册

## 目录
1. [系统概述](#系统概述)
2. [安装与配置](#安装与配置)
3. [快速开始](#快速开始)
4. [功能使用指南](#功能使用指南)
5. [批量处理](#批量处理)
6. [常见问题](#常见问题)
7. [故障排除](#故障排除)

---

## 系统概述

### 简介
图纸参数提取与MSOP自动生成系统是一个智能化的工程图纸处理工具，能够：
- 自动识别工程图纸中的参数信息
- 提取尺寸、公差、材料等关键数据
- 自动生成标准化的MSOP（制造标准操作程序）文档

### 主要功能
- **图像预处理**：自动旋转校正、去噪、增强
- **OCR文本识别**：支持中英文混合识别
- **参数智能解析**：基于规则的参数提取
- **MSOP文档生成**：自动生成Word格式文档
- **批量处理**：支持多张图纸批量处理

### 系统架构
```
┌─────────────────┐
│   输入图纸       │
└────────┬────────┘
         ▼
┌─────────────────┐
│  图像预处理      │
│  - 旋转校正      │
│  - 去噪增强      │
└────────┬────────┘
         ▼
┌─────────────────┐
│   OCR识别       │
│  - 文本提取      │
│  - 位置标注      │
└────────┬────────┘
         ▼
┌─────────────────┐
│  参数解析       │
│  - 正则匹配      │
│  - 关键字提取    │
└────────┬────────┘
         ▼
┌─────────────────┐
│ MSOP文档生成    │
│  - 参数表格      │
│  - 操作步骤      │
└────────┬────────┘
         ▼
┌─────────────────┐
│   输出文档       │
└─────────────────┘
```

---

## 安装与配置

### 系统要求
- **操作系统**: Windows 10/11, Linux, macOS
- **Python**: 3.8 或更高版本
- **内存**: 建议 4GB 以上
- **磁盘空间**: 至少 1GB 可用空间

### 安装步骤

#### 1. 安装Tesseract OCR
**Windows:**
1. 下载Tesseract安装包：https://github.com/UB-Mannheim/tesseract/wiki
2. 运行安装程序，记住安装路径
3. 将安装路径添加到系统环境变量PATH

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install tesseract-ocr tesseract-ocr-chi-sim
```

**macOS:**
```bash
brew install tesseract tesseract-lang
```

#### 2. 安装Python依赖
```bash
# 克隆或下载项目
cd MSOP

# 创建虚拟环境（推荐）
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

#### 3. 配置系统
编辑 `config/config.yaml` 文件：

```yaml
# Tesseract路径配置（Windows）
tesseract:
  path: "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
  lang: "chi_sim+eng"

# 输出配置
output:
  folder: "outputs"
  default_format: "docx"

# 日志配置
logging:
  level: "INFO"
  file: "logs/app.log"
```

---

## 快速开始

### 方式一：使用Python API

```python
from src.core.pipeline import create_pipeline

# 创建处理管道
pipeline = create_pipeline(output_dir="my_outputs")

# 处理单张图纸
result = pipeline.process_single(
    image_path="path/to/drawing.png",
    output_name="my_msop",
    custom_msop_data={
        "title": "零件加工MSOP",
        "product_name": "示例零件",
        "author": "工程师姓名"
    }
)

if result.success:
    print(f"文档已生成: {result.output_path}")
else:
    print(f"处理失败: {result.error_message}")
```

### 方式二：批量处理

```python
from src.core.pipeline import create_pipeline
from pathlib import Path

pipeline = create_pipeline()

# 批量处理目录中的所有图纸
results = pipeline.process_directory(
    directory="path/to/drawings",
    output_prefix="batch",
    recursive=True,  # 递归处理子目录
    parallel=True    # 并行处理
)

# 查看统计信息
stats = pipeline.get_statistics(results)
print(f"处理完成: {stats['successful']}/{stats['total_files']}")
```

### 方式三：使用Web界面

```bash
# 启动Web服务
python app.py

# 打开浏览器访问
# http://localhost:5000
```

---

## 功能使用指南

### 1. 单张图纸处理

#### 基本用法
```python
from src.core.pipeline import create_pipeline

pipeline = create_pipeline()

result = pipeline.process_single("drawing.png")
```

#### 自定义MSOP数据
```python
custom_data = {
    "title": "零件加工标准操作程序",
    "product_name": "轴类零件",
    "product_code": "PART-001",
    "version": "1.0",
    "author": "张三",
    "date": "2024-01-15",
    "precautions": [
        "加工前检查设备状态",
        "注意安全防护",
        "定期测量尺寸"
    ]
}

result = pipeline.process_single(
    "drawing.png",
    custom_msop_data=custom_data
)
```

#### 进度跟踪
```python
def on_progress(info):
    print(f"进度: {info.percentage:.1f}% - {info.message}")

pipeline.set_progress_callback(on_progress)
result = pipeline.process_single("drawing.png")
```

### 2. 图像预处理配置

```python
from src.core.pipeline import PipelineConfig
from src.core.image_processor import ProcessingConfig

# 自定义图像处理配置
image_config = ProcessingConfig(
    binary_block_size=11,      # 二值化块大小
    gaussian_kernel_size=(5, 5),  # 高斯模糊核大小
    angle_threshold=0.5,       # 旋转角度阈值
    max_dimension=4096         # 最大尺寸限制
)

config = PipelineConfig(
    image_config=image_config,
    enable_preprocessing=True,
    enable_auto_rotate=True
)

pipeline = DrawingProcessingPipeline(config)
```

### 3. OCR配置

```python
from src.core.pipeline import PipelineConfig
from src.core.ocr_engine import OCREngineConfig

# 自定义OCR配置
ocr_config = OCREngineConfig(
    lang="chi_sim+eng",        # 识别语言
    min_confidence=30.0,       # 最小置信度
    enable_preprocessing=True  # 启用预处理
)

config = PipelineConfig(ocr_config=ocr_config)
pipeline = DrawingProcessingPipeline(config)
```

### 4. 参数解析规则

参数解析支持以下类型：
- **尺寸参数**: 直径(Φ)、长度、角度、深度
- **公差参数**: 正负公差、对称公差、公差等级
- **材料参数**: 钢材牌号、铝合金牌号
- **表面粗糙度**: Ra值
- **螺纹参数**: 公制螺纹
- **硬度**: HRC、HB

自定义解析规则示例：
```python
from src.core.parameter_parser import ParsingRule, ParserType, ParameterType

# 创建自定义规则
rule = ParsingRule(
    name="custom_diameter",
    parser_type=ParserType.REGEX,
    parameter_type=ParameterType.DIAMETER,
    pattern=r"D(\d+\.?\d*)",
    description="自定义直径格式",
    group_names=["value"],
    value_transform="float"
)

# 添加到解析器
pipeline.parameter_parser.rule_manager.add_rule(rule)
```

---

## 批量处理

### 批量处理文件列表

```python
from src.core.pipeline import create_pipeline

pipeline = create_pipeline()

# 指定文件列表
image_files = [
    "drawing1.png",
    "drawing2.png",
    "drawing3.png"
]

results = pipeline.process_batch(
    image_paths=image_files,
    output_prefix="batch",  # 输出文件名前缀
    continue_on_error=True  # 遇到错误继续处理
)

# 检查结果
for result in results:
    status = "✓" if result.success else "✗"
    print(f"{status} {result.input_path}")
```

### 并行批量处理

```python
# 使用多线程并行处理
results = pipeline.process_batch_parallel(
    image_paths=image_files,
    output_prefix="parallel",
    max_workers=4  # 并行工作线程数
)
```

### 处理整个目录

```python
# 处理目录中的所有图纸
results = pipeline.process_directory(
    directory="path/to/drawings",
    output_prefix="dir",
    recursive=True,   # 递归处理子目录
    parallel=True     # 并行处理
)

# 获取统计信息
stats = pipeline.get_statistics(results)
print(f"""
处理统计:
- 总文件数: {stats['total_files']}
- 成功: {stats['successful']}
- 失败: {stats['failed']}
- 成功率: {stats['success_rate']:.1%}
- 平均处理时间: {stats['average_processing_time']:.2f}秒
""")
```

---

## 常见问题

### Q1: 系统支持哪些图像格式？
**A:** 系统支持以下格式：
- PNG (.png)
- JPEG (.jpg, .jpeg)
- BMP (.bmp)
- TIFF (.tiff, .tif)

### Q2: OCR识别准确率如何提升？
**A:** 可以尝试以下方法：
1. 确保图像清晰度足够（建议300 DPI以上）
2. 启用图像预处理功能
3. 调整OCR最小置信度阈值
4. 使用更高质量的扫描仪

### Q3: 如何处理倾斜的图纸？
**A:** 系统会自动检测并校正倾斜：
```python
config = PipelineConfig(enable_auto_rotate=True)
pipeline = DrawingProcessingPipeline(config)
```

### Q4: 支持哪些语言识别？
**A:** 系统默认支持中英文混合识别（chi_sim+eng）。
如需其他语言，请安装对应的Tesseract语言包。

### Q5: 生成的MSOP文档可以自定义吗？
**A:** 可以，通过custom_msop_data参数：
```python
custom_data = {
    "title": "自定义标题",
    "product_name": "产品名称",
    "operation_steps": [...],
    "precautions": [...]
}
```

---

## 故障排除

### 问题1: Tesseract未找到
**错误信息:** `OCREngineNotInitializedError: OCR引擎初始化失败`

**解决方案:**
1. 确认Tesseract已正确安装
2. 检查config.yaml中的路径配置
3. 将Tesseract路径添加到系统PATH

### 问题2: 图像加载失败
**错误信息:** `FileNotFoundError: 图像文件不存在`

**解决方案:**
1. 检查文件路径是否正确
2. 确认文件存在且有读取权限
3. 检查文件格式是否支持

### 问题3: 内存不足
**错误信息:** `MemoryError` 或处理速度极慢

**解决方案:**
1. 减小max_image_dimension配置
2. 分批处理大量图像
3. 关闭不必要的应用程序

### 问题4: 中文识别乱码
**错误信息:** 识别结果出现乱码或不识别中文

**解决方案:**
1. 安装中文语言包：
   - Windows: 下载chi_sim.traineddata放到tessdata目录
   - Linux: `sudo apt-get install tesseract-ocr-chi-sim`
2. 确认config.yaml中lang配置为"chi_sim+eng"

### 问题5: 输出文档格式错误
**错误信息:** 生成的Word文档无法打开

**解决方案:**
1. 确认python-docx库已正确安装
2. 检查输出目录是否有写入权限
3. 尝试使用空白模板生成

---

## 技术支持

如有问题或建议，请联系：
- 项目主页: [GitHub Repository]
- 问题反馈: [Issues]
- 邮箱: support@example.com

---

## 更新日志

### v1.0.0 (2024-01)
- 初始版本发布
- 实现图像预处理功能
- 集成Tesseract OCR
- 支持参数自动提取
- MSOP文档生成功能
- 批量处理支持
