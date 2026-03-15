# 图纸参数提取与MSOP自动生成系统 - API文档

## 目录
1. [核心模块](#核心模块)
2. [图像处理模块](#图像处理模块)
3. [OCR引擎模块](#ocr引擎模块)
4. [参数解析模块](#参数解析模块)
5. [MSOP生成模块](#msop生成模块)
6. [管道处理模块](#管道处理模块)
7. [工具模块](#工具模块)

---

## 核心模块

### DrawingProcessingPipeline

端到端图纸处理管道类，整合所有处理模块。

#### 构造函数

```python
DrawingProcessingPipeline(config: Optional[PipelineConfig] = None)
```

**参数:**
- `config`: 管道配置对象，为None时使用默认配置

**示例:**
```python
from src.core.pipeline import DrawingProcessingPipeline, PipelineConfig

# 使用默认配置
pipeline = DrawingProcessingPipeline()

# 使用自定义配置
config = PipelineConfig(output_dir="custom_output")
pipeline = DrawingProcessingPipeline(config)
```

#### 方法

##### process_single

处理单张图纸。

```python
def process_single(
    self,
    image_path: Union[str, Path],
    output_name: Optional[str] = None,
    custom_msop_data: Optional[Dict[str, Any]] = None
) -> ProcessingResult
```

**参数:**
- `image_path`: 图像文件路径
- `output_name`: 输出文件名（不含扩展名），默认使用原文件名
- `custom_msop_data`: 自定义MSOP数据字典

**返回:**
- `ProcessingResult`: 处理结果对象

**示例:**
```python
result = pipeline.process_single(
    image_path="drawing.png",
    output_name="output",
    custom_msop_data={
        "title": "零件加工MSOP",
        "product_name": "示例零件"
    }
)

if result.success:
    print(f"成功: {result.output_path}")
```

##### process_batch

批量处理图纸。

```python
def process_batch(
    self,
    image_paths: List[Union[str, Path]],
    output_prefix: Optional[str] = None,
    custom_msop_data: Optional[Dict[str, Any]] = None,
    continue_on_error: bool = True
) -> List[ProcessingResult]
```

**参数:**
- `image_paths`: 图像文件路径列表
- `output_prefix`: 输出文件名前缀
- `custom_msop_data`: 自定义MSOP数据
- `continue_on_error`: 遇到错误时是否继续处理

**返回:**
- `List[ProcessingResult]`: 处理结果列表

##### process_batch_parallel

并行批量处理图纸。

```python
def process_batch_parallel(
    self,
    image_paths: List[Union[str, Path]],
    output_prefix: Optional[str] = None,
    custom_msop_data: Optional[Dict[str, Any]] = None,
    max_workers: Optional[int] = None
) -> List[ProcessingResult]
```

**参数:**
- `max_workers`: 最大并行工作线程数，默认使用配置值

##### process_directory

处理目录中的所有图纸。

```python
def process_directory(
    self,
    directory: Union[str, Path],
    output_prefix: Optional[str] = None,
    recursive: bool = False,
    parallel: bool = False,
    custom_msop_data: Optional[Dict[str, Any]] = None
) -> List[ProcessingResult]
```

**参数:**
- `directory`: 输入目录路径
- `recursive`: 是否递归处理子目录
- `parallel`: 是否并行处理

##### set_progress_callback

设置进度回调函数。

```python
def set_progress_callback(self, callback: ProgressCallback) -> None
```

**参数:**
- `callback`: 进度回调函数，接收ProgressInfo参数

**示例:**
```python
def on_progress(info):
    print(f"{info.percentage:.1f}% - {info.message}")

pipeline.set_progress_callback(on_progress)
```

##### get_statistics

获取处理结果统计信息。

```python
def get_statistics(self, results: List[ProcessingResult]) -> Dict[str, Any]
```

**返回:**
```python
{
    "total_files": int,
    "successful": int,
    "failed": int,
    "success_rate": float,
    "total_processing_time": float,
    "average_processing_time": float,
    "stage_distribution": Dict[str, int],
    "total_parameters_extracted": int,
    "average_parameters_per_file": float
}
```

---

## 图像处理模块

### ImageProcessor

图像处理器类，提供图纸图像的加载、预处理和保存功能。

#### 构造函数

```python
ImageProcessor(config: Optional[ProcessingConfig] = None)
```

#### 方法

##### load_image

加载图像文件。

```python
def load_image(self, image_path: Union[str, Path]) -> np.ndarray
```

**参数:**
- `image_path`: 图像文件路径

**返回:**
- `np.ndarray`: 加载的图像数据 (BGR格式)

**异常:**
- `FileNotFoundError`: 文件不存在
- `ValueError`: 不支持的图像格式
- `RuntimeError`: 图像加载失败

##### save_image

保存图像到文件。

```python
def save_image(
    self,
    output_path: Union[str, Path],
    image: Optional[np.ndarray] = None,
    quality: int = 95
) -> bool
```

##### to_grayscale

将图像转换为灰度图。

```python
def to_grayscale(self, image: Optional[np.ndarray] = None) -> np.ndarray
```

##### apply_threshold

应用二值化处理。

```python
def apply_threshold(
    self,
    image: Optional[np.ndarray] = None,
    method: str = "adaptive_gaussian",
    block_size: Optional[int] = None,
    c: Optional[int] = None
) -> np.ndarray
```

**参数:**
- `method`: 二值化方法 ('adaptive_gaussian', 'adaptive_mean', 'otsu')
- `block_size`: 邻域大小
- `c`: 常数C

##### apply_gaussian_blur

应用高斯模糊。

```python
def apply_gaussian_blur(
    self,
    image: Optional[np.ndarray] = None,
    kernel_size: Optional[Tuple[int, int]] = None,
    sigma: Optional[float] = None
) -> np.ndarray
```

##### apply_median_blur

应用中值滤波。

```python
def apply_median_blur(
    self,
    image: Optional[np.ndarray] = None,
    kernel_size: Optional[int] = None
) -> np.ndarray
```

##### detect_skew_angle

检测图像倾斜角度。

```python
def detect_skew_angle(self, image: Optional[np.ndarray] = None) -> float
```

**返回:**
- `float`: 检测到的倾斜角度（度）

##### rotate_image

旋转图像。

```python
def rotate_image(
    self,
    image: Optional[np.ndarray] = None,
    angle: Optional[float] = None,
    auto_detect: bool = False
) -> np.ndarray
```

##### resize_image

调整图像尺寸。

```python
def resize_image(
    self,
    image: Optional[np.ndarray] = None,
    target_size: Optional[Tuple[int, int]] = None,
    max_dimension: Optional[int] = None,
    scale_factor: Optional[float] = None,
    maintain_aspect: bool = True
) -> np.ndarray
```

##### preprocess_pipeline

执行完整的预处理流程。

```python
def preprocess_pipeline(
    self,
    image_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    auto_rotate: bool = True,
    denoise: bool = True,
    binarize: bool = True,
    max_dimension: Optional[int] = None
) -> np.ndarray
```

### ProcessingConfig

图像处理配置数据类。

```python
@dataclass
class ProcessingConfig:
    binary_block_size: int = 11          # 二值化块大小
    binary_c: int = 2                     # 二值化常数C
    gaussian_kernel_size: Tuple[int, int] = (5, 5)  # 高斯核大小
    gaussian_sigma: float = 0             # 高斯标准差
    median_kernel_size: int = 5           # 中值滤波核大小
    angle_threshold: float = 0.5          # 旋转角度阈值
    max_dimension: int = 4096             # 最大尺寸限制
    target_dpi: int = 300                 # 目标DPI
```

---

## OCR引擎模块

### OCREngine

OCR文本识别引擎，基于Tesseract实现。

#### 构造函数

```python
OCREngine(config: Optional[OCREngineConfig] = None)
```

#### 方法

##### recognize

识别图像中的文本。

```python
def recognize(
    self,
    image: Union[str, Path, np.ndarray],
    region: Optional[Tuple[int, int, int, int]] = None,
    preprocess: bool = True
) -> OCRResult
```

**参数:**
- `image`: 图像路径或numpy数组
- `region`: 指定识别区域 (x, y, width, height)
- `preprocess`: 是否进行预处理

**返回:**
- `OCRResult`: OCR识别结果

##### recognize_full_image

识别全图文本。

```python
def recognize_full_image(
    self,
    image: Union[str, Path, np.ndarray],
    preprocess: bool = True
) -> OCRResult
```

##### recognize_region

识别指定区域的文本。

```python
def recognize_region(
    self,
    image: Union[str, Path, np.ndarray],
    x: int,
    y: int,
    width: int,
    height: int,
    preprocess: bool = True
) -> OCRResult
```

##### recognize_text_only

仅返回识别的文本字符串。

```python
def recognize_text_only(
    self,
    image: Union[str, Path, np.ndarray],
    preprocess: bool = True
) -> str
```

##### get_supported_languages

获取支持的语言列表。

```python
def get_supported_languages(self) -> List[str]
```

##### set_language

设置识别语言。

```python
def set_language(self, lang: str) -> None
```

### OCREngineConfig

OCR引擎配置数据类。

```python
@dataclass
class OCREngineConfig:
    tesseract_cmd: Optional[str] = None   # Tesseract可执行文件路径
    lang: str = "chi_sim+eng"              # 语言包
    oem: int = 3                            # OCR引擎模式
    psm: int = 3                            # 页面分割模式
    enable_preprocessing: bool = True       # 是否启用预处理
    preprocessing_config: Optional[ProcessingConfig] = None
    min_confidence: float = 30.0            # 最小置信度阈值
    filter_low_confidence: bool = True      # 是否过滤低置信度
```

### OCRResult

OCR识别结果数据类。

```python
@dataclass
class OCRResult:
    text_regions: List[TextRegion]          # 文本区域列表
    image_width: int = 0
    image_height: int = 0
    processing_time: float = 0.0
    language: str = "auto"
```

**属性:**
- `full_text`: 完整文本（按行排序）
- `region_count`: 文本区域数量
- `average_confidence`: 平均置信度
- `high_confidence_regions`: 高置信度区域列表
- `low_confidence_regions`: 低置信度区域列表

**方法:**
```python
def get_regions_by_type(self, region_type: TextRegionType) -> List[TextRegion]
def get_regions_in_area(self, x: int, y: int, width: int, height: int) -> List[TextRegion]
def get_regions_by_confidence(self, min: float = 0.0, max: float = 100.0) -> List[TextRegion]
def to_dict(self) -> Dict[str, Any]
def to_json(self, indent: Optional[int] = None) -> str
```

---

## 参数解析模块

### ParameterParser

参数解析器主类。

#### 构造函数

```python
ParameterParser(rules_config_path: Optional[str] = None)
```

**参数:**
- `rules_config_path`: 规则配置文件路径

#### 方法

##### parse

解析文本，提取参数。

```python
def parse(
    self,
    text: str,
    filter_types: Optional[List[ParameterType]] = None
) -> Dict[str, Any]
```

**参数:**
- `text`: 要解析的文本
- `filter_types`: 过滤的参数类型列表

**返回:**
```python
{
    "parameters": List[Dict],  # 提取的参数列表
    "metadata": {
        "total_count": int,
        "rule_count": int,
        "errors": List[str]
    }
}
```

##### parse_single

使用指定规则解析单个参数。

```python
def parse_single(self, text: str, rule_name: str) -> Optional[ExtractedParameter]
```

##### add_custom_rule

添加自定义规则。

```python
def add_custom_rule(self, rule: ParsingRule) -> Tuple[bool, List[str]]
```

##### get_rules_summary

获取规则摘要。

```python
def get_rules_summary(self) -> Dict[str, Any]
```

### ParsingRule

解析规则数据类。

```python
@dataclass
class ParsingRule:
    name: str                               # 规则名称
    parser_type: ParserType                 # 解析器类型
    parameter_type: ParameterType           # 参数类型
    pattern: str                            # 匹配模式
    description: str = ""                   # 规则描述
    enabled: bool = True                    # 是否启用
    priority: int = 100                     # 优先级
    group_names: List[str] = field(default_factory=list)
    position_range: Optional[Tuple[int, int]] = None
    context_keywords: List[str] = field(default_factory=list)
    value_transform: Optional[str] = None
    validation_rules: List[str] = field(default_factory=list)
```

### ExtractedParameter

提取的参数数据类。

```python
@dataclass
class ExtractedParameter:
    name: str                               # 参数名称
    value: Union[str, float, int]           # 参数值
    parameter_type: ParameterType           # 参数类型
    raw_text: str                           # 原始文本
    confidence: float = 1.0                 # 置信度
    position: Optional[Tuple[int, int]] = None  # 文本位置
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### 枚举类型

```python
class ParserType(Enum):
    REGEX = "regex"
    KEYWORD = "keyword"
    POSITION = "position"

class ParameterType(Enum):
    DIMENSION = "dimension"
    TOLERANCE = "tolerance"
    MATERIAL = "material"
    SURFACE_ROUGHNESS = "roughness"
    ANGLE = "angle"
    DIAMETER = "diameter"
    LENGTH = "length"
    DEPTH = "depth"
    THREAD = "thread"
    HARDNESS = "hardness"
    OTHER = "other"
```

---

## MSOP生成模块

### MSOPGenerator

MSOP文档生成器。

#### 构造函数

```python
MSOPGenerator(template_path: Optional[str] = None)
```

#### 方法

##### load_template

加载Word模板文件。

```python
def load_template(self, template_path: Optional[str] = None) -> 'MSOPGenerator'
```

##### create_blank_document

创建空白文档。

```python
def create_blank_document(self) -> 'MSOPGenerator'
```

##### replace_placeholders

替换文档中的占位符。

```python
def replace_placeholders(self, data: Dict[str, Any]) -> 'MSOPGenerator'
```

**支持的占位符:**
- `{{title}}`: 标题
- `{{product_name}}`: 产品名称
- `{{product_code}}`: 产品代码
- `{{version}}`: 版本
- `{{author}}`: 作者
- `{{date}}`: 日期

##### add_title

添加标题。

```python
def add_title(self, text: str, level: int = 0) -> 'MSOPGenerator'
```

##### add_paragraph

添加段落。

```python
def add_paragraph(
    self,
    text: str,
    bold: bool = False,
    alignment: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT
) -> 'MSOPGenerator'
```

##### add_parameter_table

添加参数表格。

```python
def add_parameter_table(
    self,
    parameters: List[ParameterTableRow],
    title: str = "参数列表"
) -> 'MSOPGenerator'
```

##### add_operation_steps

添加操作步骤表格。

```python
def add_operation_steps(
    self,
    steps: List[OperationStep],
    title: str = "操作步骤"
) -> 'MSOPGenerator'
```

##### add_precautions

添加注意事项列表。

```python
def add_precautions(
    self,
    precautions: List[str],
    title: str = "注意事项"
) -> 'MSOPGenerator'
```

##### generate_from_data

从MSOPData生成完整文档。

```python
def generate_from_data(self, data: MSOPData) -> 'MSOPGenerator'
```

##### save

保存文档。

```python
def save(self, output_path: str) -> str
```

**返回:**
- `str`: 保存的文件路径

### MSOPData

MSOP文档数据结构。

```python
@dataclass
class MSOPData:
    title: str
    product_name: str
    product_code: str
    version: str = "1.0"
    author: str = ""
    date: str = ""
    parameters: List[ParameterTableRow] = None
    operation_steps: List[OperationStep] = None
    precautions: List[str] = None
    custom_data: Dict[str, Any] = None
```

### ParameterTableRow

参数表格行数据。

```python
@dataclass
class ParameterTableRow:
    parameter_name: str
    parameter_value: str
    unit: str = ""
    tolerance: str = ""
    description: str = ""
```

### OperationStep

操作步骤数据。

```python
@dataclass
class OperationStep:
    step_number: int
    description: str
    notes: str = ""
```

---

## 管道处理模块

### PipelineConfig

管道配置数据类。

```python
@dataclass
class PipelineConfig:
    image_config: Optional[ProcessingConfig] = None
    ocr_config: Optional[OCREngineConfig] = None
    parsing_rules_path: Optional[str] = None
    output_dir: str = "output"
    output_format: str = "docx"
    enable_preprocessing: bool = True
    enable_auto_rotate: bool = True
    max_image_dimension: int = 4096
    max_workers: int = 4
    batch_size: int = 10
    msop_template_path: Optional[str] = None
```

### ProcessingResult

处理结果数据类。

```python
@dataclass
class ProcessingResult:
    success: bool
    input_path: str
    output_path: Optional[str] = None
    stage: ProcessingStage = ProcessingStage.INITIALIZED
    extracted_parameters: List[Dict[str, Any]] = field(default_factory=list)
    ocr_result: Optional[OCRResult] = None
    processing_time: float = 0.0
    error_message: Optional[str] = None
    error_traceback: Optional[str] = None
```

**方法:**
```python
def to_dict(self) -> Dict[str, Any]
```

### ProgressInfo

进度信息数据类。

```python
@dataclass
class ProgressInfo:
    current: int
    total: int
    stage: ProcessingStage
    current_file: Optional[str] = None
    message: str = ""
    percentage: float = 0.0
```

**属性:**
- `is_completed`: 是否已完成

### ProcessingStage

处理阶段枚举。

```python
class ProcessingStage(Enum):
    INITIALIZED = "initialized"
    IMAGE_LOADING = "image_loading"
    IMAGE_PREPROCESSING = "image_preprocessing"
    OCR_RECOGNITION = "ocr_recognition"
    PARAMETER_PARSING = "parameter_parsing"
    MSOP_GENERATION = "msop_generation"
    COMPLETED = "completed"
    FAILED = "failed"
```

### 工厂函数

#### create_pipeline

创建处理管道。

```python
def create_pipeline(
    output_dir: str = "output",
    enable_preprocessing: bool = True,
    max_workers: int = 4
) -> DrawingProcessingPipeline
```

#### get_pipeline

获取全局管道实例（单例模式）。

```python
def get_pipeline(
    output_dir: str = "output",
    enable_preprocessing: bool = True
) -> DrawingProcessingPipeline
```

---

## 工具模块

### Logger

日志管理器类。

```python
from src.utils.logger import get_logger

logger = get_logger()

logger.debug("调试信息")
logger.info("普通信息")
logger.warning("警告信息")
logger.error("错误信息")
logger.critical("严重错误")
logger.exception("异常信息")
```

### 便捷函数

```python
from src.utils.logger import debug, info, warning, error, critical, exception

info("系统启动")
error("发生错误: %s", error_message)
```

---

## 异常类

### PipelineError
管道处理错误基类。

### PipelineConfigurationError
管道配置错误。

### PipelineProcessingError
管道处理错误。

### OCRError
OCR引擎错误基类。

### OCREngineNotInitializedError
OCR引擎未初始化错误。

### OCRRecognitionError
OCR识别错误。

### MSOPGeneratorError
MSOP生成器错误基类。

### TemplateNotFoundError
模板文件未找到异常。

### InvalidPlaceholderError
无效占位符异常。

---

## 完整示例

### 示例1: 基本使用

```python
from src.core.pipeline import create_pipeline

# 创建管道
pipeline = create_pipeline()

# 处理单张图纸
result = pipeline.process_single("drawing.png")

if result.success:
    print(f"成功生成: {result.output_path}")
    print(f"提取参数: {len(result.extracted_parameters)} 个")
else:
    print(f"失败: {result.error_message}")
```

### 示例2: 批量处理

```python
from src.core.pipeline import create_pipeline
from pathlib import Path

pipeline = create_pipeline(output_dir="batch_output")

# 收集所有图纸
drawings_dir = Path("drawings")
image_files = list(drawings_dir.glob("*.png"))

# 批量处理
results = pipeline.process_batch(
    image_paths=image_files,
    output_prefix="msop",
    continue_on_error=True
)

# 统计结果
stats = pipeline.get_statistics(results)
print(f"成功率: {stats['success_rate']:.1%}")
```

### 示例3: 自定义配置

```python
from src.core.pipeline import (
    DrawingProcessingPipeline,
    PipelineConfig
)
from src.core.image_processor import ProcessingConfig
from src.core.ocr_engine import OCREngineConfig

# 自定义配置
image_config = ProcessingConfig(
    max_dimension=2048,
    angle_threshold=1.0
)

ocr_config = OCREngineConfig(
    lang="chi_sim+eng",
    min_confidence=50.0
)

config = PipelineConfig(
    image_config=image_config,
    ocr_config=ocr_config,
    output_dir="custom_output",
    enable_auto_rotate=True
)

# 创建管道
pipeline = DrawingProcessingPipeline(config)

# 处理图纸
result = pipeline.process_single("drawing.png")
```

### 示例4: 进度跟踪

```python
from src.core.pipeline import create_pipeline, ProgressInfo

pipeline = create_pipeline()

# 定义进度回调
def on_progress(info: ProgressInfo):
    bar_length = 30
    filled = int(bar_length * info.percentage / 100)
    bar = "█" * filled + "░" * (bar_length - filled)
    print(f"\r[{bar}] {info.percentage:.1f}% {info.message}", end="", flush=True)

pipeline.set_progress_callback(on_progress)

# 处理
result = pipeline.process_single("drawing.png")
print()  # 换行
```

---

## 类型提示

所有API都支持Python类型提示，可以在IDE中获得自动补全和类型检查支持。

```python
from typing import List, Dict, Any, Optional
from src.core.pipeline import DrawingProcessingPipeline, ProcessingResult

def process_drawings(
    pipeline: DrawingProcessingPipeline,
    files: List[str]
) -> Dict[str, Any]:
    results: List[ProcessingResult] = []
    
    for file in files:
        result = pipeline.process_single(file)
        results.append(result)
    
    return pipeline.get_statistics(results)
```
