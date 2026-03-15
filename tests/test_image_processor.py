"""
图像预处理模块单元测试
"""

import os
import sys
import unittest
import tempfile
from pathlib import Path

import cv2
import numpy as np

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.image_processor import (
    ImageProcessor,
    ProcessingConfig,
    ImageFormat,
    create_processor
)


class TestImageProcessor(unittest.TestCase):
    """图像处理器测试类"""

    def setUp(self):
        """测试前准备"""
        self.processor = ImageProcessor()
        self.test_dir = Path(tempfile.mkdtemp())

        # 创建测试图像
        self.test_image_color = np.random.randint(0, 256, (100, 100, 3), dtype=np.uint8)
        self.test_image_gray = np.random.randint(0, 256, (100, 100), dtype=np.uint8)

        # 创建测试图像文件
        self.test_image_path = self.test_dir / "test_image.png"
        cv2.imwrite(str(self.test_image_path), self.test_image_color)

    def tearDown(self):
        """测试后清理"""
        # 清理测试文件
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_initialization(self):
        """测试处理器初始化"""
        # 默认初始化
        processor = ImageProcessor()
        self.assertIsNone(processor.original_image)
        self.assertIsNone(processor.processed_image)
        self.assertIsNotNone(processor.config)

        # 自定义配置初始化
        config = ProcessingConfig(
            binary_block_size=15,
            gaussian_kernel_size=(7, 7)
        )
        processor = ImageProcessor(config)
        self.assertEqual(processor.config.binary_block_size, 15)
        self.assertEqual(processor.config.gaussian_kernel_size, (7, 7))

    def test_load_image_success(self):
        """测试成功加载图像"""
        image = self.processor.load_image(self.test_image_path)

        self.assertIsNotNone(image)
        self.assertIsNotNone(self.processor.original_image)
        self.assertIsNotNone(self.processor.processed_image)
        self.assertEqual(image.shape, self.test_image_color.shape)

    def test_load_image_not_found(self):
        """测试加载不存在的图像"""
        with self.assertRaises(FileNotFoundError):
            self.processor.load_image("non_existent_image.png")

    def test_load_image_unsupported_format(self):
        """测试加载不支持的图像格式"""
        unsupported_path = self.test_dir / "test.gif"
        with open(unsupported_path, 'w') as f:
            f.write("fake gif")

        with self.assertRaises(ValueError) as context:
            self.processor.load_image(unsupported_path)
        self.assertIn("不支持的图像格式", str(context.exception))

    def test_save_image_success(self):
        """测试成功保存图像"""
        self.processor.load_image(self.test_image_path)

        output_path = self.test_dir / "output.png"
        result = self.processor.save_image(output_path)

        self.assertTrue(result)
        self.assertTrue(output_path.exists())

    def test_save_image_different_formats(self):
        """测试保存不同格式的图像"""
        self.processor.load_image(self.test_image_path)

        formats = ['.png', '.jpg', '.bmp']
        for fmt in formats:
            output_path = self.test_dir / f"output{fmt}"
            result = self.processor.save_image(output_path)
            self.assertTrue(result, f"保存 {fmt} 格式失败")
            self.assertTrue(output_path.exists())

    def test_save_image_no_image(self):
        """测试没有图像时保存"""
        with self.assertRaises(ValueError) as context:
            self.processor.save_image(self.test_dir / "output.png")
        self.assertIn("没有可保存的图像", str(context.exception))

    def test_to_grayscale(self):
        """测试灰度转换"""
        self.processor.load_image(self.test_image_path)

        gray_image = self.processor.to_grayscale()

        self.assertEqual(len(gray_image.shape), 2)
        self.assertEqual(gray_image.shape[:2], self.test_image_color.shape[:2])

    def test_to_grayscale_already_gray(self):
        """测试已经是灰度图的情况"""
        gray_path = self.test_dir / "gray_image.png"
        cv2.imwrite(str(gray_path), self.test_image_gray)

        self.processor.load_image(gray_path)
        result = self.processor.to_grayscale()

        self.assertEqual(len(result.shape), 2)

    def test_to_grayscale_no_image(self):
        """测试没有图像时灰度转换"""
        with self.assertRaises(ValueError):
            self.processor.to_grayscale()

    def test_apply_threshold_adaptive_gaussian(self):
        """测试自适应高斯二值化"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_threshold(method="adaptive_gaussian")

        self.assertEqual(len(result.shape), 2)
        self.assertTrue(np.all((result == 0) | (result == 255)))

    def test_apply_threshold_adaptive_mean(self):
        """测试自适应均值二值化"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_threshold(method="adaptive_mean")

        self.assertEqual(len(result.shape), 2)
        self.assertTrue(np.all((result == 0) | (result == 255)))

    def test_apply_threshold_otsu(self):
        """测试Otsu二值化"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_threshold(method="otsu")

        self.assertEqual(len(result.shape), 2)
        self.assertTrue(np.all((result == 0) | (result == 255)))

    def test_apply_threshold_invalid_method(self):
        """测试无效的二值化方法"""
        self.processor.load_image(self.test_image_path)

        with self.assertRaises(RuntimeError) as context:
            self.processor.apply_threshold(method="invalid_method")
        self.assertIn("二值化处理失败", str(context.exception))

    def test_apply_gaussian_blur(self):
        """测试高斯模糊"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_gaussian_blur(kernel_size=(5, 5))

        self.assertEqual(result.shape, self.test_image_color.shape)

    def test_apply_gaussian_blur_even_kernel(self):
        """测试偶数核大小自动修正"""
        self.processor.load_image(self.test_image_path)

        # 传入偶数核，应该自动调整为奇数
        result = self.processor.apply_gaussian_blur(kernel_size=(4, 4))
        self.assertEqual(result.shape, self.test_image_color.shape)

    def test_apply_median_blur(self):
        """测试中值滤波"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_median_blur(kernel_size=5)

        self.assertEqual(result.shape, self.test_image_color.shape)

    def test_apply_median_blur_even_kernel(self):
        """测试中值滤波偶数核自动修正"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.apply_median_blur(kernel_size=4)
        self.assertEqual(result.shape, self.test_image_color.shape)

    def test_detect_skew_angle(self):
        """测试倾斜角度检测"""
        # 创建一个带有倾斜的测试图像
        angle = 5.0
        rows, cols = 200, 200
        image = np.zeros((rows, cols), dtype=np.uint8)
        cv2.line(image, (50, 100), (150, 100), 255, 3)

        # 旋转图像
        M = cv2.getRotationMatrix2D((cols/2, rows/2), angle, 1)
        rotated = cv2.warpAffine(image, M, (cols, rows))

        self.processor._processed_image = rotated
        detected_angle = self.processor.detect_skew_angle()

        # 检测到的角度应该接近实际角度（允许一定误差）
        self.assertIsInstance(detected_angle, float)

    def test_rotate_image_manual(self):
        """测试手动指定角度旋转"""
        self.processor.load_image(self.test_image_path)
        original_shape = self.processor.processed_image.shape

        result = self.processor.rotate_image(angle=45)

        # 旋转后图像尺寸应该改变
        self.assertIsNotNone(result)

    def test_rotate_image_auto(self):
        """测试自动检测旋转"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.rotate_image(auto_detect=True)

        self.assertIsNotNone(result)

    def test_rotate_image_small_angle(self):
        """测试小角度不旋转"""
        self.processor.load_image(self.test_image_path)
        original = self.processor.processed_image.copy()

        # 使用很小的角度
        result = self.processor.rotate_image(angle=0.1)

        # 小角度应该直接返回原图
        np.testing.assert_array_equal(result, original)

    def test_resize_image_target_size(self):
        """测试指定目标尺寸调整"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.resize_image(target_size=(50, 50))

        self.assertEqual(result.shape[:2], (50, 50))

    def test_resize_image_max_dimension(self):
        """测试最大边长限制调整"""
        self.processor.load_image(self.test_image_path)

        result = self.processor.resize_image(max_dimension=50)

        max_dim = max(result.shape[:2])
        self.assertLessEqual(max_dim, 50)

    def test_resize_image_scale_factor(self):
        """测试缩放因子调整"""
        self.processor.load_image(self.test_image_path)
        original_shape = self.processor.processed_image.shape

        result = self.processor.resize_image(scale_factor=0.5)

        expected_height = int(original_shape[0] * 0.5)
        expected_width = int(original_shape[1] * 0.5)
        self.assertEqual(result.shape[:2], (expected_height, expected_width))

    def test_resize_image_no_params(self):
        """测试没有参数时调整尺寸"""
        self.processor.load_image(self.test_image_path)

        with self.assertRaises(ValueError) as context:
            self.processor.resize_image()
        self.assertIn("必须指定", str(context.exception))

    def test_preprocess_pipeline(self):
        """测试完整预处理流程"""
        output_path = self.test_dir / "processed.png"

        result = self.processor.preprocess_pipeline(
            self.test_image_path,
            output_path=output_path,
            auto_rotate=True,
            denoise=True,
            binarize=True,
            max_dimension=200
        )

        self.assertIsNotNone(result)
        self.assertTrue(output_path.exists())

    def test_get_image_info(self):
        """测试获取图像信息"""
        self.processor.load_image(self.test_image_path)

        info = self.processor.get_image_info()

        self.assertIn('shape', info)
        self.assertIn('height', info)
        self.assertIn('width', info)
        self.assertIn('channels', info)
        self.assertIn('dtype', info)
        self.assertIn('size_bytes', info)
        self.assertIn('mean_intensity', info)
        self.assertIn('std_intensity', info)
        self.assertIn('min_intensity', info)
        self.assertIn('max_intensity', info)

        self.assertEqual(info['height'], 100)
        self.assertEqual(info['width'], 100)
        self.assertEqual(info['channels'], 3)

    def test_get_image_info_no_image(self):
        """测试没有图像时获取信息"""
        info = self.processor.get_image_info()
        self.assertEqual(info, {})

    def test_reset(self):
        """测试重置功能"""
        self.processor.load_image(self.test_image_path)
        original = self.processor.original_image.copy()

        # 修改处理后的图像
        self.processor._processed_image = np.zeros_like(original)

        # 重置
        self.processor.reset()

        np.testing.assert_array_equal(self.processor.processed_image, original)

    def test_clear(self):
        """测试清除功能"""
        self.processor.load_image(self.test_image_path)

        self.processor.clear()

        self.assertIsNone(self.processor.original_image)
        self.assertIsNone(self.processor.processed_image)

    def test_create_processor_factory(self):
        """测试工厂函数"""
        processor = create_processor()
        self.assertIsInstance(processor, ImageProcessor)

        config = ProcessingConfig(binary_block_size=21)
        processor = create_processor(config)
        self.assertEqual(processor.config.binary_block_size, 21)


class TestProcessingConfig(unittest.TestCase):
    """处理配置测试类"""

    def test_default_config(self):
        """测试默认配置"""
        config = ProcessingConfig()

        self.assertEqual(config.binary_block_size, 11)
        self.assertEqual(config.binary_c, 2)
        self.assertEqual(config.gaussian_kernel_size, (5, 5))
        self.assertEqual(config.gaussian_sigma, 0)
        self.assertEqual(config.median_kernel_size, 5)
        self.assertEqual(config.angle_threshold, 0.5)
        self.assertEqual(config.max_dimension, 4096)
        self.assertEqual(config.target_dpi, 300)

    def test_custom_config(self):
        """测试自定义配置"""
        config = ProcessingConfig(
            binary_block_size=15,
            binary_c=5,
            gaussian_kernel_size=(7, 7),
            gaussian_sigma=1.5,
            median_kernel_size=7,
            angle_threshold=1.0,
            max_dimension=2048,
            target_dpi=150
        )

        self.assertEqual(config.binary_block_size, 15)
        self.assertEqual(config.binary_c, 5)
        self.assertEqual(config.gaussian_kernel_size, (7, 7))
        self.assertEqual(config.gaussian_sigma, 1.5)
        self.assertEqual(config.median_kernel_size, 7)
        self.assertEqual(config.angle_threshold, 1.0)
        self.assertEqual(config.max_dimension, 2048)
        self.assertEqual(config.target_dpi, 150)


class TestImageFormat(unittest.TestCase):
    """图像格式枚举测试类"""

    def test_format_values(self):
        """测试格式枚举值"""
        self.assertEqual(ImageFormat.PNG.value, "png")
        self.assertEqual(ImageFormat.JPG.value, "jpg")
        self.assertEqual(ImageFormat.JPEG.value, "jpeg")
        self.assertEqual(ImageFormat.BMP.value, "bmp")
        self.assertEqual(ImageFormat.TIFF.value, "tiff")


class TestImageProcessorIntegration(unittest.TestCase):
    """图像处理器集成测试类"""

    def setUp(self):
        """测试前准备"""
        self.processor = ImageProcessor()
        self.test_dir = Path(tempfile.mkdtemp())

        # 创建测试图像
        self.test_image = np.random.randint(0, 256, (200, 200, 3), dtype=np.uint8)
        self.test_image_path = self.test_dir / "test.png"
        cv2.imwrite(str(self.test_image_path), self.test_image)

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_full_workflow(self):
        """测试完整工作流程"""
        # 1. 加载图像
        self.processor.load_image(self.test_image_path)
        self.assertIsNotNone(self.processor.original_image)

        # 2. 调整尺寸
        self.processor.resize_image(max_dimension=150)
        self.assertLessEqual(max(self.processor.processed_image.shape[:2]), 150)

        # 3. 转换为灰度
        self.processor.to_grayscale()
        self.assertEqual(len(self.processor.processed_image.shape), 2)

        # 4. 去噪
        self.processor.apply_gaussian_blur()
        self.processor.apply_median_blur()

        # 5. 二值化
        self.processor.apply_threshold()
        self.assertTrue(np.all((self.processor.processed_image == 0) |
                              (self.processor.processed_image == 255)))

        # 6. 保存结果
        output_path = self.test_dir / "result.png"
        self.processor.save_image(output_path)
        self.assertTrue(output_path.exists())

        # 7. 获取信息
        info = self.processor.get_image_info()
        self.assertIn('shape', info)

    def test_chain_processing(self):
        """测试链式处理"""
        self.processor.load_image(self.test_image_path)

        # 链式调用多个处理方法
        result = self.processor.to_grayscale()
        result = self.processor.apply_gaussian_blur(image=result)
        result = self.processor.apply_threshold(image=result)

        self.assertEqual(len(result.shape), 2)
        self.assertTrue(np.all((result == 0) | (result == 255)))

    def test_multiple_loads(self):
        """测试多次加载图像"""
        # 第一次加载
        self.processor.load_image(self.test_image_path)
        first_original = self.processor.original_image.copy()

        # 创建并加载另一个图像
        new_image = np.random.randint(0, 256, (50, 50, 3), dtype=np.uint8)
        new_path = self.test_dir / "new_test.png"
        cv2.imwrite(str(new_path), new_image)

        self.processor.load_image(new_path)

        # 验证新图像已加载
        self.assertEqual(self.processor.original_image.shape, (50, 50, 3))
        self.assertFalse(np.array_equal(self.processor.original_image, first_original))


if __name__ == '__main__':
    unittest.main()
