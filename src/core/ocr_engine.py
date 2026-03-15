"""
OCR文本识别引擎模块
提供基于Tesseract的文本识别功能
"""

import os
import time
from pathlib import Path
from typing import Optional, Union, List, Tuple, Dict, Any
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
import pytesseract
from PIL import Image

from src.utils.logger import get_logger
from src.core.text_region import (
    TextRegion, OCRResult, BoundingBox, TextRegionType, RegionFilter
)
from src.core.image_processor import ImageProcessor, ProcessingConfig

logger = get_logger()


class OCREngineType(Enum):
    """OCR引擎类型"""
    TESSERACT = "tesseract"


class OCRError(Exception):
    """OCR引擎错误"""
    pass


class OCREngineNotInitializedError(OCRError):
    """OCR引擎未初始化错误"""
    pass


class OCRRecognitionError(OCRError):
    """OCR识别错误"""
    pass


@dataclass
class OCREngineConfig:
    """OCR引擎配置"""
    # Tesseract配置
    tesseract_cmd: Optional[str] = None          # Tesseract可执行文件路径
    lang: str = "chi_sim+eng"                    # 语言包 (中英文混合)
    oem: int = 3                                  # OCR引擎模式 (3=默认)
    psm: int = 3                                  # 页面分割模式 (3=自动分页)
    
    # 预处理配置
    enable_preprocessing: bool = True             # 是否启用预处理
    preprocessing_config: Optional[ProcessingConfig] = None
    
    # 识别配置
    min_confidence: float = 30.0                  # 最小置信度阈值
    filter_low_confidence: bool = True            # 是否过滤低置信度结果
    
    # 自定义配置参数
    custom_config: Optional[str] = None
    
    def __post_init__(self):
        """初始化后处理"""
        if self.preprocessing_config is None:
            self.preprocessing_config = ProcessingConfig()
        
        # 构建Tesseract配置字符串
        if self.custom_config is None:
            self.custom_config = self._build_config_string()
    
    def _build_config_string(self) -> str:
        """构建Tesseract配置字符串"""
        config_parts = [
            f"--oem {self.oem}",
            f"--psm {self.psm}",
            "-c tessedit_do_invert=0",  # 禁用反转检测，提高速度
        ]
        return " ".join(config_parts)


class OCREngine:
    """
    OCR文本识别引擎
    基于Tesseract实现文本识别功能
    """
    
    # 支持的图像格式
    SUPPORTED_FORMATS = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif', '.gif'}
    
    # Tesseract数据输出级别
    DATA_OUTPUT_LEVEL = 3  # 包含文本、位置和置信度
    
    def __init__(self, config: Optional[OCREngineConfig] = None):
        """
        初始化OCR引擎
        
        Args:
            config: OCR引擎配置，使用默认配置如果为None
        """
        self.config = config or OCREngineConfig()
        self._initialized: bool = False
        self._image_processor: Optional[ImageProcessor] = None
        
        # 初始化
        self._initialize()
    
    def _initialize(self) -> None:
        """初始化OCR引擎"""
        try:
            # 设置Tesseract命令路径
            if self.config.tesseract_cmd:
                pytesseract.pytesseract.tesseract_cmd = self.config.tesseract_cmd
            
            # 验证Tesseract是否可用
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract版本: {version}")
            
            # 初始化图像处理器
            if self.config.enable_preprocessing:
                self._image_processor = ImageProcessor(self.config.preprocessing_config)
            
            self._initialized = True
            logger.info("OCR引擎初始化完成")
            
        except Exception as e:
            logger.error(f"OCR引擎初始化失败: {e}")
            raise OCREngineNotInitializedError(f"OCR引擎初始化失败: {e}")
    
    @property
    def is_initialized(self) -> bool:
        """检查引擎是否已初始化"""
        return self._initialized
    
    def _validate_image(self, image: np.ndarray) -> np.ndarray:
        """
        验证并转换图像格式
        
        Args:
            image: 输入图像
            
        Returns:
            np.ndarray: 验证后的图像
            
        Raises:
            ValueError: 图像格式无效
        """
        if image is None:
            raise ValueError("图像不能为空")
        
        if not isinstance(image, np.ndarray):
            raise ValueError(f"不支持的图像类型: {type(image)}")
        
        if image.size == 0:
            raise ValueError("图像数据为空")
        
        # 确保图像为uint8类型
        if image.dtype != np.uint8:
            if image.dtype == np.float32 or image.dtype == np.float64:
                image = (image * 255).astype(np.uint8)
            else:
                image = image.astype(np.uint8)
        
        return image
    
    def _preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        预处理图像以提高识别效果
        
        Args:
            image: 输入图像
            
        Returns:
            np.ndarray: 预处理后的图像
        """
        if not self.config.enable_preprocessing or self._image_processor is None:
            return image
        
        try:
            # 设置图像到处理器
            self._image_processor._processed_image = image.copy()
            
            # 转换为灰度图
            if len(image.shape) == 3:
                gray = self._image_processor.to_grayscale()
            else:
                gray = image
            
            # 应用高斯模糊去噪
            denoised = self._image_processor.apply_gaussian_blur(gray, kernel_size=(3, 3))
            
            # 自适应二值化
            binary = self._image_processor.apply_threshold(
                denoised, method="adaptive_gaussian", block_size=11, c=2
            )
            
            logger.debug("图像预处理完成")
            return binary
            
        except Exception as e:
            logger.warning(f"图像预处理失败，使用原始图像: {e}")
            return image
    
    def _parse_tesseract_data(self, data: Dict[str, Any]) -> List[TextRegion]:
        """
        解析Tesseract输出数据
        
        Args:
            data: Tesseract返回的数据字典
            
        Returns:
            List[TextRegion]: 解析后的文本区域列表
        """
        regions = []
        
        try:
            n_boxes = len(data.get('text', []))
            
            for i in range(n_boxes):
                text = data['text'][i].strip()
                conf = int(data['conf'][i])
                
                # 过滤空文本
                if not text:
                    continue
                
                # 过滤低置信度（如果启用）
                if self.config.filter_low_confidence and conf < self.config.min_confidence:
                    continue
                
                # 获取位置信息
                x = int(data['left'][i])
                y = int(data['top'][i])
                width = int(data['width'][i])
                height = int(data['height'][i])
                
                # 获取块和行号
                block_num = int(data.get('block_num', [0] * n_boxes)[i])
                line_num = int(data.get('line_num', [0] * n_boxes)[i])
                
                # 创建文本区域
                region = TextRegion.from_tesseract_data(
                    text=text,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    confidence=float(conf),
                    line_num=line_num,
                    block_num=block_num
                )
                
                regions.append(region)
            
            logger.debug(f"解析到 {len(regions)} 个文本区域")
            return regions
            
        except Exception as e:
            logger.error(f"解析Tesseract数据失败: {e}")
            raise OCRRecognitionError(f"解析Tesseract数据失败: {e}")
    
    def recognize(
        self,
        image: Union[str, Path, np.ndarray],
        region: Optional[Tuple[int, int, int, int]] = None,
        preprocess: bool = True
    ) -> OCRResult:
        """
        识别图像中的文本
        
        Args:
            image: 图像路径或numpy数组
            region: 指定识别区域 (x, y, width, height)，None表示全图
            preprocess: 是否进行预处理
            
        Returns:
            OCRResult: 识别结果
            
        Raises:
            OCREngineNotInitializedError: 引擎未初始化
            OCRRecognitionError: 识别失败
        """
        if not self._initialized:
            raise OCREngineNotInitializedError("OCR引擎未初始化")
        
        start_time = time.time()
        
        try:
            # 加载图像
            if isinstance(image, (str, Path)):
                image_path = Path(image)
                if not image_path.exists():
                    raise FileNotFoundError(f"图像文件不存在: {image_path}")
                
                img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
                if img is None:
                    raise ValueError(f"无法加载图像: {image_path}")
            else:
                img = image.copy()
            
            # 验证图像
            img = self._validate_image(img)
            
            # 获取图像尺寸
            image_height, image_width = img.shape[:2]
            
            # 裁剪指定区域
            if region is not None:
                x, y, w, h = region
                # 确保区域在图像范围内
                x = max(0, x)
                y = max(0, y)
                w = min(w, image_width - x)
                h = min(h, image_height - y)
                
                if w <= 0 or h <= 0:
                    raise ValueError(f"无效的识别区域: {region}")
                
                img = img[y:y+h, x:x+w]
                logger.debug(f"裁剪到区域: ({x}, {y}, {w}, {h})")
            
            # 预处理
            if preprocess and self.config.enable_preprocessing:
                img = self._preprocess_image(img)
            
            # 执行OCR识别
            data = pytesseract.image_to_data(
                img,
                lang=self.config.lang,
                config=self.config.custom_config,
                output_type=pytesseract.Output.DICT
            )
            
            # 解析结果
            regions = self._parse_tesseract_data(data)
            
            # 调整区域坐标（如果是子区域识别）
            if region is not None:
                offset_x, offset_y = region[0], region[1]
                for r in regions:
                    r.bbox.x += offset_x
                    r.bbox.y += offset_y
            
            # 创建结果
            processing_time = time.time() - start_time
            result = OCRResult(
                text_regions=regions,
                image_width=image_width,
                image_height=image_height,
                processing_time=processing_time,
                language=self.config.lang
            )
            
            logger.info(
                f"OCR识别完成: {result.region_count} 个区域, "
                f"平均置信度: {result.average_confidence:.2f}%, "
                f"耗时: {processing_time:.3f}s"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"OCR识别失败: {e}")
            raise OCRRecognitionError(f"OCR识别失败: {e}")
    
    def recognize_full_image(
        self,
        image: Union[str, Path, np.ndarray],
        preprocess: bool = True
    ) -> OCRResult:
        """
        识别全图文本
        
        Args:
            image: 图像路径或numpy数组
            preprocess: 是否进行预处理
            
        Returns:
            OCRResult: 识别结果
        """
        return self.recognize(image, region=None, preprocess=preprocess)
    
    def recognize_region(
        self,
        image: Union[str, Path, np.ndarray],
        x: int,
        y: int,
        width: int,
        height: int,
        preprocess: bool = True
    ) -> OCRResult:
        """
        识别指定区域的文本
        
        Args:
            image: 图像路径或numpy数组
            x: 区域左上角x坐标
            y: 区域左上角y坐标
            width: 区域宽度
            height: 区域高度
            preprocess: 是否进行预处理
            
        Returns:
            OCRResult: 识别结果
        """
        return self.recognize(image, region=(x, y, width, height), preprocess=preprocess)
    
    def recognize_regions(
        self,
        image: Union[str, Path, np.ndarray],
        regions: List[Tuple[int, int, int, int]],
        preprocess: bool = True
    ) -> List[OCRResult]:
        """
        批量识别多个区域的文本
        
        Args:
            image: 图像路径或numpy数组
            regions: 区域列表，每个区域为 (x, y, width, height)
            preprocess: 是否进行预处理
            
        Returns:
            List[OCRResult]: 各区域的识别结果列表
        """
        results = []
        for i, region in enumerate(regions):
            try:
                result = self.recognize(image, region=region, preprocess=preprocess)
                results.append(result)
            except Exception as e:
                logger.warning(f"区域 {i} {region} 识别失败: {e}")
                # 添加空结果
                results.append(OCRResult())
        
        return results
    
    def recognize_text_only(
        self,
        image: Union[str, Path, np.ndarray],
        preprocess: bool = True
    ) -> str:
        """
        仅返回识别的文本字符串
        
        Args:
            image: 图像路径或numpy数组
            preprocess: 是否进行预处理
            
        Returns:
            str: 识别的文本
        """
        result = self.recognize(image, preprocess=preprocess)
        return result.full_text
    
    def get_supported_languages(self) -> List[str]:
        """
        获取支持的语言列表
        
        Returns:
            List[str]: 支持的语言代码列表
        """
        try:
            langs = pytesseract.get_languages()
            return list(langs)
        except Exception as e:
            logger.error(f"获取语言列表失败: {e}")
            return []
    
    def set_language(self, lang: str) -> None:
        """
        设置识别语言
        
        Args:
            lang: 语言代码 (如 'chi_sim', 'eng', 'chi_sim+eng')
        """
        self.config.lang = lang
        self.config.custom_config = self.config._build_config_string()
        logger.info(f"设置识别语言: {lang}")
    
    def update_config(self, **kwargs) -> None:
        """
        更新引擎配置
        
        Args:
            **kwargs: 配置参数
        """
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
                logger.debug(f"更新配置: {key} = {value}")
        
        # 重新构建配置字符串
        self.config.custom_config = self.config._build_config_string()
    
    def get_image_with_boxes(
        self,
        image: np.ndarray,
        ocr_result: OCRResult,
        color: Tuple[int, int, int] = (0, 255, 0),
        thickness: int = 2,
        show_confidence: bool = True
    ) -> np.ndarray:
        """
        在图像上绘制识别框
        
        Args:
            image: 原始图像
            ocr_result: OCR识别结果
            color: 框颜色 (BGR)
            thickness: 线宽
            show_confidence: 是否显示置信度
            
        Returns:
            np.ndarray: 绘制后的图像
        """
        img = image.copy()
        
        for region in ocr_result.text_regions:
            bbox = region.bbox
            
            # 绘制矩形框
            cv2.rectangle(
                img,
                (bbox.x, bbox.y),
                (bbox.x + bbox.width, bbox.y + bbox.height),
                color,
                thickness
            )
            
            # 显示文本和置信度
            label = region.text
            if show_confidence:
                label = f"{region.text} ({region.confidence:.0f}%)"
            
            # 计算标签位置
            label_y = max(bbox.y - 5, 15)
            
            # 绘制标签背景
            (text_width, text_height), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
            )
            cv2.rectangle(
                img,
                (bbox.x, label_y - text_height - 5),
                (bbox.x + text_width, label_y + 5),
                color,
                -1
            )
            
            # 绘制标签文字
            cv2.putText(
                img,
                label,
                (bbox.x, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )
        
        return img


def create_ocr_engine(
    lang: str = "chi_sim+eng",
    enable_preprocessing: bool = True,
    min_confidence: float = 30.0
) -> OCREngine:
    """
    创建OCR引擎实例的工厂函数
    
    Args:
        lang: 识别语言
        enable_preprocessing: 是否启用预处理
        min_confidence: 最小置信度阈值
        
    Returns:
        OCREngine: OCR引擎实例
    """
    config = OCREngineConfig(
        lang=lang,
        enable_preprocessing=enable_preprocessing,
        min_confidence=min_confidence
    )
    return OCREngine(config)


# 全局OCR引擎实例
_ocr_engine_instance: Optional[OCREngine] = None


def get_ocr_engine(
    lang: str = "chi_sim+eng",
    enable_preprocessing: bool = True,
    min_confidence: float = 30.0
) -> OCREngine:
    """
    获取全局OCR引擎实例（单例模式）
    
    Args:
        lang: 识别语言
        enable_preprocessing: 是否启用预处理
        min_confidence: 最小置信度阈值
        
    Returns:
        OCREngine: OCR引擎实例
    """
    global _ocr_engine_instance
    if _ocr_engine_instance is None:
        _ocr_engine_instance = create_ocr_engine(
            lang=lang,
            enable_preprocessing=enable_preprocessing,
            min_confidence=min_confidence
        )
    return _ocr_engine_instance
