# 图纸参数提取与MSOP自动生成系统

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-green)](https://opencv.org/)
[![Tesseract](https://img.shields.io/badge/Tesseract-4.1%2B-orange)](https://github.com/tesseract-ocr/tesseract)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> 智能化的工程图纸参数提取与制造标准操作程序(MSOP)自动生成系统

## 📋 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [系统架构](#系统架构)
- [快速开始](#快速开始)
- [安装指南](#安装指南)
- [使用说明](#使用说明)
- [API文档](#api文档)
- [部署方案](#部署方案)
- [项目结构](#项目结构)
- [技术栈](#技术栈)
- [贡献指南](#贡献指南)
- [许可证](#许可证)

## 🎯 项目简介

本系统是一个面向制造业的智能化图纸处理解决方案，能够：

- 🔍 **自动识别**工程图纸中的文本和参数信息
- 📐 **智能提取**尺寸、公差、材料、表面粗糙度等关键数据
- 📝 **自动生成**标准化的MSOP（制造标准操作程序）文档
- ⚡ **批量处理**多张图纸，提高工作效率

适用于机械制造、汽车零部件、航空航天等需要处理大量工程图纸的行业。

## ✨ 功能特性

### 核心功能

| 功能模块 | 描述 | 状态 |
|---------|------|------|
| 图像预处理 | 自动旋转校正、去噪、增强、二值化 | ✅ |
| OCR文本识别 | 基于Tesseract的中英文混合识别 | ✅ |
| 参数解析 | 正则表达式、关键字、位置多策略提取 | ✅ |
| MSOP生成 | 自动生成Word格式标准操作程序文档 | ✅ |
| 批量处理 | 支持单文件、批量、并行处理 | ✅ |
| 进度跟踪 | 实时处理进度回调 | ✅ |
| Web界面 | 提供友好的Web操作界面 | ✅ |

### 支持的参数类型

- 📏 **尺寸参数**: 直径(Φ)、长度、角度、深度
- 🔧 **公差参数**: 正负公差、对称公差、公差等级(H7/g6等)
- 🧪 **材料参数**: 钢材牌号(45#、Q235等)、铝合金
- ✨ **表面粗糙度**: Ra值、粗糙度符号
- 🔩 **螺纹参数**: 公制螺纹(M8×1.25等)
- 💎 **硬度**: HRC、HB硬度值

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户交互层                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │   Web界面   │  │  Python API │  │   命令行工具        │ │
│  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      核心处理管道                            │
│                    DrawingProcessingPipeline                 │
└─────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   图像预处理     │  │   OCR文本识别    │  │   参数解析器    │
│  ImageProcessor │  │   OCREngine     │  │ ParameterParser │
│  - 旋转校正      │  │  - Tesseract    │  │  - 正则匹配     │
│  - 去噪增强      │  │  - 多语言支持   │  │  - 关键字提取   │
│  - 二值化        │  │  - 区域识别     │  │  - 位置匹配     │
└─────────────────┘  └─────────────────┘  └─────────────────┘
          │                   │                   │
          └───────────────────┼───────────────────┘
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     MSOP文档生成                             │
│                    MSOPGenerator                             │
│  - 参数表格生成  - 操作步骤编排  - 注意事项列表              │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 安装依赖

```bash
# 克隆项目
git clone <repository-url>
cd MSOP

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置Tesseract OCR

**Ubuntu/Debian:**
```bash
sudo apt-get install tesseract-ocr tesseract-ocr-chi-sim
```

**macOS:**
```bash
brew install tesseract tesseract-lang
```

**Windows:**
下载安装包：https://github.com/UB-Mannheim/tesseract/wiki

### 3. 运行示例

```python
from src.core.pipeline import create_pipeline

# 创建处理管道
pipeline = create_pipeline()

# 处理单张图纸
result = pipeline.process_single(
    image_path="drawing.png",
    custom_msop_data={
        "title": "零件加工MSOP",
        "product_name": "示例零件",
        "author": "工程师"
    }
)

if result.success:
    print(f"✅ 文档已生成: {result.output_path}")
    print(f"📊 提取参数: {len(result.extracted_parameters)} 个")
else:
    print(f"❌ 处理失败: {result.error_message}")
```

### 4. 启动Web服务

```bash
python app.py
```

访问 http://localhost:5000 使用Web界面

## 📦 安装指南

### 系统要求

- **操作系统**: Windows 10/11, Ubuntu 20.04+, macOS 12+
- **Python**: 3.8 - 3.11
- **内存**: 建议 4GB+
- **磁盘**: 至少 1GB 可用空间

### 详细安装步骤

详见 [部署指南](./docs/deployment_guide.md)

### Docker快速部署

```bash
# 构建镜像
docker build -t msop:latest .

# 运行容器
docker run -d -p 5000:5000 \
  -v $(pwd)/uploads:/app/uploads \
  -v $(pwd)/outputs:/app/outputs \
  msop:latest

# 或使用 Docker Compose
docker-compose up -d
```

## 📖 使用说明

### 单张图纸处理

```python
from src.core.pipeline import create_pipeline

pipeline = create_pipeline()

# 基础用法
result = pipeline.process_single("drawing.png")

# 带进度回调
def on_progress(info):
    print(f"进度: {info.percentage:.1f}% - {info.message}")

pipeline.set_progress_callback(on_progress)
result = pipeline.process_single("drawing.png")
```

### 批量处理

```python
from pathlib import Path

# 处理整个目录
results = pipeline.process_directory(
    directory="path/to/drawings",
    recursive=True,   # 递归处理子目录
    parallel=True     # 并行处理
)

# 获取统计信息
stats = pipeline.get_statistics(results)
print(f"成功率: {stats['success_rate']:.1%}")
```

### 自定义配置

```python
from src.core.pipeline import PipelineConfig
from src.core.image_processor import ProcessingConfig
from src.core.ocr_engine import OCREngineConfig

# 自定义配置
config = PipelineConfig(
    image_config=ProcessingConfig(max_dimension=2048),
    ocr_config=OCREngineConfig(min_confidence=50.0),
    output_dir="custom_output",
    enable_auto_rotate=True
)

pipeline = DrawingProcessingPipeline(config)
```

更多使用示例请查看 [用户手册](./docs/user_manual.md)

## 📚 API文档

详细的API文档请查看 [API文档](./docs/api_documentation.md)

### 核心类

- `DrawingProcessingPipeline`: 端到端处理管道
- `ImageProcessor`: 图像预处理
- `OCREngine`: OCR文本识别
- `ParameterParser`: 参数解析
- `MSOPGenerator`: MSOP文档生成

## 🚢 部署方案

支持多种部署方式：

| 部署方式 | 适用场景 | 文档 |
|---------|---------|------|
| 本地部署 | 开发测试 | [部署指南](./docs/deployment_guide.md) |
| Docker部署 | 单机生产环境 | [部署指南](./docs/deployment_guide.md) |
| Docker Compose | 多服务编排 | [部署指南](./docs/deployment_guide.md) |
| Kubernetes | 云原生大规模部署 | 待完善 |

## 📁 项目结构

```
MSOP/
├── app.py                      # Flask应用入口
├── requirements.txt            # Python依赖
├── Dockerfile                  # Docker构建文件
├── docker-compose.yml          # Docker Compose配置
├── README.md                   # 项目说明
├── LICENSE                     # 许可证
│
├── config/                     # 配置文件
│   ├── config.yaml            # 主配置文件
│   └── parsing_rules.yaml     # 解析规则配置
│
├── src/                        # 源代码
│   ├── core/                  # 核心模块
│   │   ├── image_processor.py # 图像预处理
│   │   ├── ocr_engine.py      # OCR引擎
│   │   ├── parameter_parser.py # 参数解析
│   │   ├── pipeline.py        # 处理管道
│   │   └── text_region.py     # 文本区域数据结构
│   │
│   ├── services/              # 服务模块
│   │   └── msop_generator.py  # MSOP文档生成
│   │
│   └── utils/                 # 工具模块
│       └── logger.py          # 日志系统
│
├── tests/                      # 测试代码
│   ├── test_image_processor.py
│   ├── test_ocr_engine.py
│   ├── test_parameter_parser.py
│   ├── test_msop_generator.py
│   └── test_integration.py    # 端到端测试
│
├── docs/                       # 文档
│   ├── user_manual.md         # 用户手册
│   ├── api_documentation.md   # API文档
│   └── deployment_guide.md    # 部署指南
│
├── static/                     # Web静态文件
│   ├── css/
│   └── js/
│
├── templates/                  # Web模板
│   ├── base.html
│   ├── index.html
│   └── ...
│
├── uploads/                    # 上传文件目录
├── outputs/                    # 输出文件目录
└── logs/                       # 日志目录
```

## 🛠️ 技术栈

### 核心依赖

| 技术 | 版本 | 用途 |
|------|------|------|
| Python | 3.8+ | 编程语言 |
| OpenCV | 4.8+ | 图像处理 |
| Tesseract | 4.1+ | OCR引擎 |
| pytesseract | 0.3+ | Tesseract Python封装 |
| python-docx | 0.8+ | Word文档生成 |
| Flask | 2.3+ | Web框架 |
| NumPy | 1.24+ | 数值计算 |
| Pillow | 10.0+ | 图像处理 |

### 开发工具

- **测试**: pytest, pytest-cov
- **代码质量**: flake8, black
- **类型检查**: mypy

## 🧪 测试

```bash
# 运行所有测试
pytest

# 运行特定测试文件
pytest tests/test_integration.py

# 生成覆盖率报告
pytest --cov=src --cov-report=html

# 运行性能测试
pytest tests/test_integration.py::TestPipelinePerformance -v
```

## 🤝 贡献指南

欢迎提交Issue和Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📄 许可证

本项目基于 [MIT](LICENSE) 许可证开源。

## 🙏 致谢

- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) - 开源OCR引擎
- [OpenCV](https://opencv.org/) - 计算机视觉库
- [Flask](https://flask.palletsprojects.com/) - Web框架
- [python-docx](https://python-docx.readthedocs.io/) - Word文档处理

## 📞 联系我们

- 项目主页: [GitHub Repository]
- 问题反馈: [Issues]
- 邮箱: support@example.com

---

<p align="center">
  Made with ❤️ by MSOP Team
</p>
