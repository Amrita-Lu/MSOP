"""
图像预处理模块
提供图纸图像的加载、预处理和保存功能
"""

import os
from pathlib import Path
from typing import Optional, Tuple, Union, List
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger()


class ImageFormat(Enum):
    """支持的图像格式"""
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    BMP = "bmp"
    TIFF = "tiff"


@dataclass
class ProcessingConfig:
    """图像处理配置"""
    # 二值化参数
    binary_block_size: int = 11
    binary_c: int = 2
    # 高斯模糊参数
    gaussian_kernel_size: Tuple[int, int] = (5, 5)
    gaussian_sigma: float = 0
    # 中值滤波参数
    median_kernel_size: int = 5
    # 旋转校正参数
    angle_threshold: float = 0.5
    # 尺寸调整参数
    max_dimension: int = 4096
    target_dpi: int = 300


class ImageProcessor:
    """
    图像处理器类
    提供图纸图像的加载、预处理和保存功能
    """

    # 支持的图像格式
    SUPPORTED_FORMATS = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif'}

    def __init__(self, config: Optional[ProcessingConfig] = None):
        """
        初始化图像处理器

        Args:
            config: 处理配置，使用默认配置如果为None
        """
        self.config = config or ProcessingConfig()
        self._original_image: Optional[np.ndarray] = None
        self._processed_image: Optional[np.ndarray] = None
        logger.info("图像处理器初始化完成")

    @property
    def original_image(self) -> Optional[np.ndarray]:
        """获取原始图像"""
        return self._original_image

    @property
    def processed_image(self) -> Optional[np.ndarray]:
        """获取处理后的图像"""
        return self._processed_image

    def load_image(self, image_path: Union[str, Path]) -> np.ndarray:
        """
        加载图像文件

        Args:
            image_path: 图像文件路径

        Returns:
            np.ndarray: 加载的图像数据 (BGR格式)

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 不支持的图像格式
            RuntimeError: 图像加载失败
        """
        image_path = Path(image_path)

        # 检查文件是否存在
        if not image_path.exists():
            logger.error(f"图像文件不存在: {image_path}")
            raise FileNotFoundError(f"图像文件不存在: {image_path}")

        # 检查文件格式
        if image_path.suffix.lower() not in self.SUPPORTED_FORMATS:
            logger.error(f"不支持的图像格式: {image_path.suffix}")
            raise ValueError(f"不支持的图像格式: {image_path.suffix}. "
                           f"支持的格式: {', '.join(self.SUPPORTED_FORMATS)}")

        # 加载图像
        image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
        if image is None:
            logger.error(f"无法加载图像: {image_path}")
            raise RuntimeError(f"无法加载图像: {image_path}")

        self._original_image = image
        self._processed_image = image.copy()

        logger.info(f"图像加载成功: {image_path}, 尺寸: {image.shape}")
        return image

    def save_image(
        self,
        output_path: Union[str, Path],
        image: Optional[np.ndarray] = None,
        quality: int = 95
    ) -> bool:
        """
        保存图像到文件

        Args:
            output_path: 输出文件路径
            image: 要保存的图像，使用处理后的图像如果为None
            quality: JPEG质量 (1-100)

        Returns:
            bool: 保存是否成功

        Raises:
            ValueError: 没有可保存的图像
            RuntimeError: 保存失败
        """
        output_path = Path(output_path)

        # 确定要保存的图像
        img_to_save = image if image is not None else self._processed_image
        if img_to_save is None:
            logger.error("没有可保存的图像")
            raise ValueError("没有可保存的图像，请先加载或处理图像")

        # 确保输出目录存在
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 根据格式设置保存参数
        suffix = output_path.suffix.lower()
        save_params = []

        if suffix in ['.jpg', '.jpeg']:
            save_params = [cv2.IMWRITE_JPEG_QUALITY, quality]
        elif suffix == '.png':
            save_params = [cv2.IMWRITE_PNG_COMPRESSION, 3]

        # 保存图像
        success = cv2.imwrite(str(output_path), img_to_save, save_params)

        if not success:
            logger.error(f"保存图像失败: {output_path}")
            raise RuntimeError(f"保存图像失败: {output_path}")

        logger.info(f"图像保存成功: {output_path}")
        return True

    def to_grayscale(self, image: Optional[np.ndarray] = None) -> np.ndarray:
        """
        将图像转换为灰度图

        Args:
            image: 输入图像，使用处理后的图像如果为None

        Returns:
            np.ndarray: 灰度图像

        Raises:
            ValueError: 没有输入图像
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        # 检查是否已经是灰度图
        if len(img.shape) == 2:
            logger.debug("图像已经是灰度图")
            return img

        # 转换为灰度图
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        if image is None:
            self._processed_image = gray

        logger.debug(f"灰度转换完成，输出尺寸: {gray.shape}")
        return gray

    def apply_threshold(
        self,
        image: Optional[np.ndarray] = None,
        method: str = "adaptive_gaussian",
        block_size: Optional[int] = None,
        c: Optional[int] = None
    ) -> np.ndarray:
        """
        应用二值化处理

        Args:
            image: 输入图像，使用处理后的图像如果为None
            method: 二值化方法 ('adaptive_gaussian', 'adaptive_mean', 'otsu')
            block_size: 邻域大小，使用配置值如果为None
            c: 常数C，使用配置值如果为None

        Returns:
            np.ndarray: 二值化图像

        Raises:
            ValueError: 参数错误或没有输入图像
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        # 确保是灰度图
        if len(img.shape) == 3:
            img = self.to_grayscale(img)

        block_size = block_size or self.config.binary_block_size
        c = c or self.config.binary_c

        # 确保block_size为奇数
        if block_size % 2 == 0:
            block_size += 1

        try:
            if method == "adaptive_gaussian":
                result = cv2.adaptiveThreshold(
                    img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                    cv2.THRESH_BINARY, block_size, c
                )
            elif method == "adaptive_mean":
                result = cv2.adaptiveThreshold(
                    img, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                    cv2.THRESH_BINARY, block_size, c
                )
            elif method == "otsu":
                _, result = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            else:
                raise ValueError(f"未知的二值化方法: {method}")

            if image is None:
                self._processed_image = result

            logger.debug(f"二值化完成，方法: {method}")
            return result

        except Exception as e:
            logger.error(f"二值化处理失败: {e}")
            raise RuntimeError(f"二值化处理失败: {e}")

    def apply_gaussian_blur(
        self,
        image: Optional[np.ndarray] = None,
        kernel_size: Optional[Tuple[int, int]] = None,
        sigma: Optional[float] = None
    ) -> np.ndarray:
        """
        应用高斯模糊

        Args:
            image: 输入图像，使用处理后的图像如果为None
            kernel_size: 高斯核大小，使用配置值如果为None
            sigma: 标准差，使用配置值如果为None

        Returns:
            np.ndarray: 模糊后的图像

        Raises:
            ValueError: 没有输入图像
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        kernel_size = kernel_size or self.config.gaussian_kernel_size
        sigma = sigma if sigma is not None else self.config.gaussian_sigma

        # 确保kernel_size为奇数
        kernel_size = (
            kernel_size[0] if kernel_size[0] % 2 == 1 else kernel_size[0] + 1,
            kernel_size[1] if kernel_size[1] % 2 == 1 else kernel_size[1] + 1
        )

        result = cv2.GaussianBlur(img, kernel_size, sigma)

        if image is None:
            self._processed_image = result

        logger.debug(f"高斯模糊完成，核大小: {kernel_size}")
        return result

    def apply_median_blur(
        self,
        image: Optional[np.ndarray] = None,
        kernel_size: Optional[int] = None
    ) -> np.ndarray:
        """
        应用中值滤波

        Args:
            image: 输入图像，使用处理后的图像如果为None
            kernel_size: 核大小，使用配置值如果为None

        Returns:
            np.ndarray: 滤波后的图像

        Raises:
            ValueError: 没有输入图像
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        kernel_size = kernel_size or self.config.median_kernel_size

        # 确保kernel_size为奇数且大于1
        if kernel_size % 2 == 0:
            kernel_size += 1
        kernel_size = max(3, kernel_size)

        result = cv2.medianBlur(img, kernel_size)

        if image is None:
            self._processed_image = result

        logger.debug(f"中值滤波完成，核大小: {kernel_size}")
        return result

    def detect_skew_angle(self, image: Optional[np.ndarray] = None) -> float:
        """
        检测图像倾斜角度

        Args:
            image: 输入图像，使用处理后的图像如果为None

        Returns:
            float: 检测到的倾斜角度（度）

        Raises:
            ValueError: 没有输入图像
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        # 转换为灰度图
        if len(img.shape) == 3:
            gray = self.to_grayscale(img)
        else:
            gray = img.copy()

        # 二值化
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # 检测轮廓
        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            logger.warning("未检测到轮廓，无法计算倾斜角度")
            return 0.0

        # 计算所有轮廓的最小外接矩形角度
        angles = []
        for contour in contours:
            if len(contour) < 5:
                continue
            area = cv2.contourArea(contour)
            if area < 100:  # 过滤小轮廓
                continue

            rect = cv2.minAreaRect(contour)
            angle = rect[2]

            # 标准化角度到 [-45, 45] 范围
            if angle < -45:
                angle = 90 + angle
            elif angle > 45:
                angle = angle - 90

            angles.append(angle)

        if not angles:
            logger.warning("未找到有效的倾斜角度")
            return 0.0

        # 使用中位数作为最终角度（更鲁棒）
        median_angle = np.median(angles)

        logger.info(f"检测到倾斜角度: {median_angle:.2f}度")
        return float(median_angle)

    def rotate_image(
        self,
        image: Optional[np.ndarray] = None,
        angle: Optional[float] = None,
        auto_detect: bool = False
    ) -> np.ndarray:
        """
        旋转图像

        Args:
            image: 输入图像，使用处理后的图像如果为None
            angle: 旋转角度（度），自动检测如果为None且auto_detect为True
            auto_detect: 是否自动检测倾斜角度

        Returns:
            np.ndarray: 旋转后的图像

        Raises:
            ValueError: 没有输入图像或角度
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        # 确定旋转角度
        if angle is None:
            if auto_detect:
                angle = self.detect_skew_angle(img)
            else:
                logger.error("未指定旋转角度且未启用自动检测")
                raise ValueError("必须指定旋转角度或启用自动检测")

        # 如果角度很小，不需要旋转
        if abs(angle) < self.config.angle_threshold:
            logger.debug(f"角度 {angle:.2f} 小于阈值，跳过旋转")
            return img

        # 获取图像尺寸
        height, width = img.shape[:2]
        center = (width // 2, height // 2)

        # 计算旋转矩阵
        rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)

        # 计算旋转后的图像尺寸
        cos_angle = abs(rotation_matrix[0, 0])
        sin_angle = abs(rotation_matrix[0, 1])

        new_width = int((height * sin_angle) + (width * cos_angle))
        new_height = int((height * cos_angle) + (width * sin_angle))

        # 调整旋转矩阵
        rotation_matrix[0, 2] += (new_width / 2) - center[0]
        rotation_matrix[1, 2] += (new_height / 2) - center[1]

        # 执行旋转
        result = cv2.warpAffine(
            img, rotation_matrix, (new_width, new_height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(255, 255, 255) if len(img.shape) == 3 else 255
        )

        if image is None:
            self._processed_image = result

        logger.info(f"图像旋转完成，角度: {angle:.2f}度")
        return result

    def resize_image(
        self,
        image: Optional[np.ndarray] = None,
        target_size: Optional[Tuple[int, int]] = None,
        max_dimension: Optional[int] = None,
        scale_factor: Optional[float] = None,
        maintain_aspect: bool = True
    ) -> np.ndarray:
        """
        调整图像尺寸

        Args:
            image: 输入图像，使用处理后的图像如果为None
            target_size: 目标尺寸 (宽, 高)
            max_dimension: 最大边长（保持比例）
            scale_factor: 缩放因子
            maintain_aspect: 是否保持宽高比

        Returns:
            np.ndarray: 调整后的图像

        Raises:
            ValueError: 没有输入图像或尺寸参数
        """
        img = image if image is not None else self._processed_image
        if img is None:
            logger.error("没有可处理的图像")
            raise ValueError("没有可处理的图像，请先加载图像")

        height, width = img.shape[:2]
        new_width, new_height = width, height

        # 根据参数计算新尺寸
        if target_size is not None:
            new_width, new_height = target_size
        elif max_dimension is not None:
            max_dim = max_dimension or self.config.max_dimension
            if max(width, height) > max_dim:
                scale = max_dim / max(width, height)
                new_width = int(width * scale)
                new_height = int(height * scale)
        elif scale_factor is not None:
            new_width = int(width * scale_factor)
            new_height = int(height * scale_factor)
        else:
            logger.error("未指定尺寸调整参数")
            raise ValueError("必须指定 target_size、max_dimension 或 scale_factor")

        # 确保尺寸有效
        new_width = max(1, new_width)
        new_height = max(1, new_height)

        # 调整尺寸
        result = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_AREA)

        if image is None:
            self._processed_image = result

        logger.info(f"图像尺寸调整: ({width}, {height}) -> ({new_width}, {new_height})")
        return result

    def preprocess_pipeline(
        self,
        image_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        auto_rotate: bool = True,
        denoise: bool = True,
        binarize: bool = True,
        max_dimension: Optional[int] = None
    ) -> np.ndarray:
        """
        执行完整的预处理流程

        Args:
            image_path: 输入图像路径
            output_path: 输出图像路径，不保存如果为None
            auto_rotate: 是否自动旋转校正
            denoise: 是否去噪
            binarize: 是否二值化
            max_dimension: 最大边长限制

        Returns:
            np.ndarray: 处理后的图像
        """
        logger.info("开始图像预处理流程")

        # 加载图像
        self.load_image(image_path)

        # 尺寸限制
        if max_dimension:
            self.resize_image(max_dimension=max_dimension)

        # 自动旋转校正
        if auto_rotate:
            self.rotate_image(auto_detect=True)

        # 去噪
        if denoise:
            # 先应用高斯模糊
            self.apply_gaussian_blur()
            # 再应用中值滤波
            self.apply_median_blur()

        # 二值化
        if binarize:
            self.apply_threshold()

        # 保存结果
        if output_path:
            self.save_image(output_path)

        logger.info("图像预处理流程完成")
        return self._processed_image

    def get_image_info(self, image: Optional[np.ndarray] = None) -> dict:
        """
        获取图像信息

        Args:
            image: 输入图像，使用处理后的图像如果为None

        Returns:
            dict: 图像信息字典
        """
        img = image if image is not None else self._processed_image
        if img is None:
            return {}

        info = {
            'shape': img.shape,
            'height': img.shape[0],
            'width': img.shape[1],
            'channels': img.shape[2] if len(img.shape) > 2 else 1,
            'dtype': str(img.dtype),
            'size_bytes': img.nbytes
        }

        # 计算统计信息
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img

        info['mean_intensity'] = float(np.mean(gray))
        info['std_intensity'] = float(np.std(gray))
        info['min_intensity'] = int(np.min(gray))
        info['max_intensity'] = int(np.max(gray))

        return info

    def reset(self) -> None:
        """重置处理器状态，恢复到原始图像"""
        if self._original_image is not None:
            self._processed_image = self._original_image.copy()
            logger.debug("处理器状态已重置")

    def clear(self) -> None:
        """清除所有图像数据"""
        self._original_image = None
        self._processed_image = None
        logger.debug("图像数据已清除")


def create_processor(config: Optional[ProcessingConfig] = None) -> ImageProcessor:
    """
    创建图像处理器实例的工厂函数

    Args:
        config: 处理配置

    Returns:
        ImageProcessor: 图像处理器实例
    """
    return ImageProcessor(config)
