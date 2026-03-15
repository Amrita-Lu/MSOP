"""
图纸处理流程管道模块
提供端到端的图纸参数提取和MSOP文档生成功能
"""

import os
import time
import traceback
from pathlib import Path
from typing import Callable, Dict, List, Optional, Union, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from src.core.image_processor import ImageProcessor, ProcessingConfig
from src.core.ocr_engine import OCREngine, OCREngineConfig, OCRResult
from src.core.parameter_parser import ParameterParser, ExtractedParameter, ParameterType
from src.services.msop_generator import (
    MSOPGenerator, MSOPData, ParameterTableRow, OperationStep
)
from src.utils.logger import get_logger

logger = get_logger()


class ProcessingStage(Enum):
    """处理阶段枚举"""
    INITIALIZED = "initialized"
    IMAGE_LOADING = "image_loading"
    IMAGE_PREPROCESSING = "image_preprocessing"
    OCR_RECOGNITION = "ocr_recognition"
    PARAMETER_PARSING = "parameter_parsing"
    MSOP_GENERATION = "msop_generation"
    COMPLETED = "completed"
    FAILED = "failed"


class PipelineError(Exception):
    """管道处理错误"""
    pass


class PipelineConfigurationError(PipelineError):
    """管道配置错误"""
    pass


class PipelineProcessingError(PipelineError):
    """管道处理错误"""
    pass


@dataclass
class ProcessingResult:
    """处理结果数据类"""
    success: bool
    input_path: str
    output_path: Optional[str] = None
    stage: ProcessingStage = ProcessingStage.INITIALIZED
    extracted_parameters: List[Dict[str, Any]] = field(default_factory=list)
    ocr_result: Optional[OCRResult] = None
    processing_time: float = 0.0
    error_message: Optional[str] = None
    error_traceback: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "input_path": self.input_path,
            "output_path": self.output_path,
            "stage": self.stage.value,
            "extracted_parameters": self.extracted_parameters,
            "ocr_result": {
                "region_count": self.ocr_result.region_count,
                "average_confidence": self.ocr_result.average_confidence,
                "full_text": self.ocr_result.full_text[:500] + "..." if len(self.ocr_result.full_text) > 500 else self.ocr_result.full_text
            } if self.ocr_result else None,
            "processing_time": self.processing_time,
            "error_message": self.error_message,
            "metadata": self.metadata
        }


@dataclass
class PipelineConfig:
    """管道配置类"""
    # 图像处理配置
    image_config: Optional[ProcessingConfig] = None
    
    # OCR配置
    ocr_config: Optional[OCREngineConfig] = None
    
    # 解析规则配置路径
    parsing_rules_path: Optional[str] = None
    
    # 输出配置
    output_dir: str = "output"
    output_format: str = "docx"
    
    # 处理配置
    enable_preprocessing: bool = True
    enable_auto_rotate: bool = True
    max_image_dimension: int = 4096
    
    # 批量处理配置
    max_workers: int = 4
    batch_size: int = 10
    
    # MSOP模板配置
    msop_template_path: Optional[str] = None
    
    def __post_init__(self):
        if self.image_config is None:
            self.image_config = ProcessingConfig()
        if self.ocr_config is None:
            self.ocr_config = OCREngineConfig()


@dataclass
class ProgressInfo:
    """进度信息数据类"""
    current: int
    total: int
    stage: ProcessingStage
    current_file: Optional[str] = None
    message: str = ""
    percentage: float = 0.0
    
    @property
    def is_completed(self) -> bool:
        return self.current >= self.total


ProgressCallback = Callable[[ProgressInfo], None]


class DrawingProcessingPipeline:
    """
    图纸处理管道类
    
    提供端到端的图纸参数提取和MSOP文档生成功能，
    整合图像预处理、OCR识别、参数解析和文档生成模块。
    
    Attributes:
        config: 管道配置
        image_processor: 图像处理器
        ocr_engine: OCR引擎
        parameter_parser: 参数解析器
        msop_generator: MSOP生成器
    """
    
    # 支持的图像格式
    SUPPORTED_IMAGE_FORMATS = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif'}
    
    def __init__(self, config: Optional[PipelineConfig] = None):
        """
        初始化处理管道
        
        Args:
            config: 管道配置，使用默认配置如果为None
        """
        self.config = config or PipelineConfig()
        self._initialized = False
        self._progress_callback: Optional[ProgressCallback] = None
        self._lock = threading.Lock()
        
        # 初始化组件
        self._initialize_components()
        
        logger.info("图纸处理管道初始化完成")
    
    def _initialize_components(self) -> None:
        """初始化各个处理组件"""
        try:
            # 初始化图像处理器
            self.image_processor = ImageProcessor(self.config.image_config)
            logger.debug("图像处理器初始化完成")
            
            # 初始化OCR引擎
            self.ocr_engine = OCREngine(self.config.ocr_config)
            logger.debug("OCR引擎初始化完成")
            
            # 初始化参数解析器
            self.parameter_parser = ParameterParser(self.config.parsing_rules_path)
            logger.debug("参数解析器初始化完成")
            
            # 初始化MSOP生成器
            self.msop_generator = MSOPGenerator(self.config.msop_template_path)
            logger.debug("MSOP生成器初始化完成")
            
            # 确保输出目录存在
            Path(self.config.output_dir).mkdir(parents=True, exist_ok=True)
            
            self._initialized = True
            
        except Exception as e:
            logger.error(f"组件初始化失败: {e}")
            raise PipelineConfigurationError(f"组件初始化失败: {e}") from e
    
    def set_progress_callback(self, callback: ProgressCallback) -> None:
        """
        设置进度回调函数
        
        Args:
            callback: 进度回调函数，接收ProgressInfo参数
        """
        self._progress_callback = callback
    
    def _notify_progress(self, progress: ProgressInfo) -> None:
        """通知进度更新"""
        if self._progress_callback:
            try:
                self._progress_callback(progress)
            except Exception as e:
                logger.warning(f"进度回调执行失败: {e}")
    
    def _validate_image_path(self, image_path: Union[str, Path]) -> Path:
        """
        验证图像路径
        
        Args:
            image_path: 图像路径
            
        Returns:
            Path: 验证后的路径
            
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 不支持的格式
        """
        path = Path(image_path)
        
        if not path.exists():
            raise FileNotFoundError(f"图像文件不存在: {path}")
        
        if path.suffix.lower() not in self.SUPPORTED_IMAGE_FORMATS:
            raise ValueError(f"不支持的图像格式: {path.suffix}")
        
        return path
    
    def _convert_parameters_to_table_rows(
        self, 
        parameters: List[ExtractedParameter]
    ) -> List[ParameterTableRow]:
        """
        将提取的参数转换为表格行
        
        Args:
            parameters: 提取的参数列表
            
        Returns:
            List[ParameterTableRow]: 表格行列表
        """
        rows = []
        
        type_unit_map = {
            ParameterType.DIMENSION: "mm",
            ParameterType.LENGTH: "mm",
            ParameterType.DIAMETER: "mm",
            ParameterType.DEPTH: "mm",
            ParameterType.ANGLE: "°",
            ParameterType.SURFACE_ROUGHNESS: "μm",
            ParameterType.HARDNESS: "HRC",
        }
        
        for param in parameters:
            unit = type_unit_map.get(param.parameter_type, "")
            
            row = ParameterTableRow(
                parameter_name=param.name,
                parameter_value=str(param.value),
                unit=unit,
                tolerance="",
                description=f"类型: {param.parameter_type.value}, 置信度: {param.confidence:.2%}"
            )
            rows.append(row)
        
        return rows
    
    def process_single(
        self,
        image_path: Union[str, Path],
        output_name: Optional[str] = None,
        custom_msop_data: Optional[Dict[str, Any]] = None
    ) -> ProcessingResult:
        """
        处理单张图纸
        
        Args:
            image_path: 图像文件路径
            output_name: 输出文件名（不含扩展名）
            custom_msop_data: 自定义MSOP数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        image_path = Path(image_path)
        
        result = ProcessingResult(
            success=False,
            input_path=str(image_path),
            stage=ProcessingStage.INITIALIZED
        )
        
        try:
            # 验证输入
            self._validate_image_path(image_path)
            
            # 确定输出路径
            if output_name is None:
                output_name = image_path.stem
            output_path = Path(self.config.output_dir) / f"{output_name}.docx"
            
            logger.info(f"开始处理图纸: {image_path}")
            
            # Stage 1: 图像预处理
            result.stage = ProcessingStage.IMAGE_PREPROCESSING
            self._notify_progress(ProgressInfo(
                current=1, total=5, stage=result.stage,
                current_file=str(image_path),
                message="正在进行图像预处理...",
                percentage=20.0
            ))
            
            if self.config.enable_preprocessing:
                processed_image = self.image_processor.preprocess_pipeline(
                    image_path=image_path,
                    auto_rotate=self.config.enable_auto_rotate,
                    denoise=True,
                    binarize=False,  # OCR引擎内部会进行二值化
                    max_dimension=self.config.max_image_dimension
                )
            else:
                processed_image = self.image_processor.load_image(image_path)
            
            logger.debug("图像预处理完成")
            
            # Stage 2: OCR识别
            result.stage = ProcessingStage.OCR_RECOGNITION
            self._notify_progress(ProgressInfo(
                current=2, total=5, stage=result.stage,
                current_file=str(image_path),
                message="正在进行OCR文本识别...",
                percentage=40.0
            ))
            
            ocr_result = self.ocr_engine.recognize_full_image(
                processed_image,
                preprocess=False  # 已经预处理过了
            )
            result.ocr_result = ocr_result
            
            logger.info(f"OCR识别完成: {ocr_result.region_count} 个文本区域")
            
            # Stage 3: 参数解析
            result.stage = ProcessingStage.PARAMETER_PARSING
            self._notify_progress(ProgressInfo(
                current=3, total=5, stage=result.stage,
                current_file=str(image_path),
                message="正在解析图纸参数...",
                percentage=60.0
            ))
            
            parse_result = self.parameter_parser.parse(ocr_result.full_text)
            
            extracted_params = [
                ExtractedParameter(
                    name=p["name"],
                    value=p["value"],
                    parameter_type=ParameterType(p["parameter_type"]),
                    raw_text=p["raw_text"],
                    confidence=p["confidence"],
                    position=p.get("position"),
                    metadata=p.get("metadata", {})
                )
                for p in parse_result["parameters"]
            ]
            
            result.extracted_parameters = parse_result["parameters"]
            
            logger.info(f"参数解析完成: {len(extracted_params)} 个参数")
            
            # Stage 4: MSOP文档生成
            result.stage = ProcessingStage.MSOP_GENERATION
            self._notify_progress(ProgressInfo(
                current=4, total=5, stage=result.stage,
                current_file=str(image_path),
                message="正在生成MSOP文档...",
                percentage=80.0
            ))
            
            # 构建MSOP数据
            msop_data = MSOPData(
                title=custom_msop_data.get("title", f"{image_path.stem} 制造标准操作程序"),
                product_name=custom_msop_data.get("product_name", image_path.stem),
                product_code=custom_msop_data.get("product_code", ""),
                version=custom_msop_data.get("version", "1.0"),
                author=custom_msop_data.get("author", ""),
                date=custom_msop_data.get("date", time.strftime("%Y-%m-%d")),
                parameters=self._convert_parameters_to_table_rows(extracted_params),
                operation_steps=custom_msop_data.get("operation_steps", []),
                precautions=custom_msop_data.get("precautions", []),
                custom_data=custom_msop_data.get("custom_data", {})
            )
            
            # 生成文档
            self.msop_generator.create_blank_document()
            self.msop_generator.generate_from_data(msop_data)
            self.msop_generator.save(str(output_path))
            
            result.output_path = str(output_path)
            result.success = True
            result.stage = ProcessingStage.COMPLETED
            
            logger.info(f"MSOP文档生成完成: {output_path}")
            
        except Exception as e:
            result.stage = ProcessingStage.FAILED
            result.error_message = str(e)
            result.error_traceback = traceback.format_exc()
            logger.error(f"处理失败: {e}")
            logger.debug(traceback.format_exc())
        
        finally:
            result.processing_time = time.time() - start_time
            self._notify_progress(ProgressInfo(
                current=5, total=5, stage=result.stage,
                current_file=str(image_path),
                message="处理完成" if result.success else f"处理失败: {result.error_message}",
                percentage=100.0
            ))
        
        return result
    
    def process_batch(
        self,
        image_paths: List[Union[str, Path]],
        output_prefix: Optional[str] = None,
        custom_msop_data: Optional[Dict[str, Any]] = None,
        continue_on_error: bool = True
    ) -> List[ProcessingResult]:
        """
        批量处理图纸
        
        Args:
            image_paths: 图像文件路径列表
            output_prefix: 输出文件名前缀
            custom_msop_data: 自定义MSOP数据
            continue_on_error: 遇到错误时是否继续处理
            
        Returns:
            List[ProcessingResult]: 处理结果列表
        """
        total = len(image_paths)
        results = []
        
        logger.info(f"开始批量处理: {total} 个文件")
        
        for i, image_path in enumerate(image_paths):
            # 生成输出名称
            if output_prefix:
                output_name = f"{output_prefix}_{i+1:03d}"
            else:
                output_name = None
            
            # 处理单个文件
            try:
                result = self.process_single(
                    image_path=image_path,
                    output_name=output_name,
                    custom_msop_data=custom_msop_data
                )
                results.append(result)
                
            except Exception as e:
                logger.error(f"批量处理中出错 [{image_path}]: {e}")
                results.append(ProcessingResult(
                    success=False,
                    input_path=str(image_path),
                    stage=ProcessingStage.FAILED,
                    error_message=str(e),
                    error_traceback=traceback.format_exc()
                ))
                
                if not continue_on_error:
                    logger.error("遇到错误，停止批量处理")
                    break
        
        # 汇总结果
        success_count = sum(1 for r in results if r.success)
        logger.info(f"批量处理完成: {success_count}/{total} 成功")
        
        return results
    
    def process_batch_parallel(
        self,
        image_paths: List[Union[str, Path]],
        output_prefix: Optional[str] = None,
        custom_msop_data: Optional[Dict[str, Any]] = None,
        max_workers: Optional[int] = None
    ) -> List[ProcessingResult]:
        """
        并行批量处理图纸
        
        Args:
            image_paths: 图像文件路径列表
            output_prefix: 输出文件名前缀
            custom_msop_data: 自定义MSOP数据
            max_workers: 最大并行工作线程数
            
        Returns:
            List[ProcessingResult]: 处理结果列表
        """
        total = len(image_paths)
        max_workers = max_workers or self.config.max_workers
        results = [None] * total
        
        logger.info(f"开始并行批量处理: {total} 个文件, {max_workers} 个线程")
        
        def process_item(args):
            idx, image_path = args
            try:
                if output_prefix:
                    output_name = f"{output_prefix}_{idx+1:03d}"
                else:
                    output_name = Path(image_path).stem
                
                result = self.process_single(
                    image_path=image_path,
                    output_name=output_name,
                    custom_msop_data=custom_msop_data
                )
                return idx, result
            except Exception as e:
                logger.error(f"并行处理中出错 [{image_path}]: {e}")
                return idx, ProcessingResult(
                    success=False,
                    input_path=str(image_path),
                    stage=ProcessingStage.FAILED,
                    error_message=str(e),
                    error_traceback=traceback.format_exc()
                )
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(process_item, (i, path)): i 
                for i, path in enumerate(image_paths)
            }
            
            for future in as_completed(futures):
                idx, result = future.result()
                results[idx] = result
                
                # 通知总体进度
                completed = sum(1 for r in results if r is not None)
                self._notify_progress(ProgressInfo(
                    current=completed, total=total,
                    stage=ProcessingStage.COMPLETED,
                    message=f"已完成 {completed}/{total}",
                    percentage=(completed / total) * 100
                ))
        
        success_count = sum(1 for r in results if r and r.success)
        logger.info(f"并行批量处理完成: {success_count}/{total} 成功")
        
        return results
    
    def process_directory(
        self,
        directory: Union[str, Path],
        output_prefix: Optional[str] = None,
        recursive: bool = False,
        parallel: bool = False,
        custom_msop_data: Optional[Dict[str, Any]] = None
    ) -> List[ProcessingResult]:
        """
        处理目录中的所有图纸
        
        Args:
            directory: 输入目录路径
            output_prefix: 输出文件名前缀
            recursive: 是否递归处理子目录
            parallel: 是否并行处理
            custom_msop_data: 自定义MSOP数据
            
        Returns:
            List[ProcessingResult]: 处理结果列表
        """
        directory = Path(directory)
        
        if not directory.exists():
            raise FileNotFoundError(f"目录不存在: {directory}")
        
        # 收集所有图像文件
        image_paths = []
        
        if recursive:
            for ext in self.SUPPORTED_IMAGE_FORMATS:
                image_paths.extend(directory.rglob(f"*{ext}"))
                image_paths.extend(directory.rglob(f"*{ext.upper()}"))
        else:
            for ext in self.SUPPORTED_IMAGE_FORMATS:
                image_paths.extend(directory.glob(f"*{ext}"))
                image_paths.extend(directory.glob(f"*{ext.upper()}"))
        
        image_paths = sorted(set(image_paths))
        
        if not image_paths:
            logger.warning(f"在目录 {directory} 中未找到图像文件")
            return []
        
        logger.info(f"在目录中找到 {len(image_paths)} 个图像文件")
        
        # 处理
        if parallel:
            return self.process_batch_parallel(
                image_paths, output_prefix, custom_msop_data
            )
        else:
            return self.process_batch(
                image_paths, output_prefix, custom_msop_data
            )
    
    def get_statistics(self, results: List[ProcessingResult]) -> Dict[str, Any]:
        """
        获取处理结果统计信息
        
        Args:
            results: 处理结果列表
            
        Returns:
            Dict[str, Any]: 统计信息
        """
        total = len(results)
        successful = sum(1 for r in results if r.success)
        failed = total - successful
        
        total_time = sum(r.processing_time for r in results)
        avg_time = total_time / total if total > 0 else 0
        
        stage_counts = {}
        for r in results:
            stage = r.stage.value
            stage_counts[stage] = stage_counts.get(stage, 0) + 1
        
        total_params = sum(len(r.extracted_parameters) for r in results)
        avg_params = total_params / total if total > 0 else 0
        
        return {
            "total_files": total,
            "successful": successful,
            "failed": failed,
            "success_rate": successful / total if total > 0 else 0,
            "total_processing_time": total_time,
            "average_processing_time": avg_time,
            "stage_distribution": stage_counts,
            "total_parameters_extracted": total_params,
            "average_parameters_per_file": avg_params
        }


def create_pipeline(
    output_dir: str = "output",
    enable_preprocessing: bool = True,
    max_workers: int = 4
) -> DrawingProcessingPipeline:
    """
    创建处理管道的工厂函数
    
    Args:
        output_dir: 输出目录
        enable_preprocessing: 是否启用预处理
        max_workers: 最大并行工作线程数
        
    Returns:
        DrawingProcessingPipeline: 处理管道实例
    """
    config = PipelineConfig(
        output_dir=output_dir,
        enable_preprocessing=enable_preprocessing,
        max_workers=max_workers
    )
    return DrawingProcessingPipeline(config)


# 全局管道实例
_pipeline_instance: Optional[DrawingProcessingPipeline] = None


def get_pipeline(
    output_dir: str = "output",
    enable_preprocessing: bool = True
) -> DrawingProcessingPipeline:
    """
    获取全局管道实例（单例模式）
    
    Args:
        output_dir: 输出目录
        enable_preprocessing: 是否启用预处理
        
    Returns:
        DrawingProcessingPipeline: 处理管道实例
    """
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = create_pipeline(
            output_dir=output_dir,
            enable_preprocessing=enable_preprocessing
        )
    return _pipeline_instance
