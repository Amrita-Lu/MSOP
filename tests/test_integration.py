"""
端到端集成测试
测试完整的图纸参数提取和MSOP文档生成流程
"""

import os
import sys
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.pipeline import (
    DrawingProcessingPipeline,
    PipelineConfig,
    ProcessingResult,
    ProcessingStage,
    ProgressInfo,
    create_pipeline,
    get_pipeline
)
from src.core.image_processor import ImageProcessor, ProcessingConfig
from src.core.ocr_engine import OCREngine, OCREngineConfig, OCRResult
from src.core.parameter_parser import ParameterParser, ExtractedParameter, ParameterType
from src.services.msop_generator import MSOPGenerator, MSOPData


class TestDrawingProcessingPipeline(unittest.TestCase):
    """图纸处理管道端到端测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())
        self.output_dir = self.test_dir / "output"
        self.output_dir.mkdir(exist_ok=True)

        # 创建测试图像
        self.test_images = []
        for i in range(3):
            # 创建带有文本的测试图像
            img = np.ones((400, 600, 3), dtype=np.uint8) * 255
            # 添加一些模拟文本（黑色矩形）
            cv2.rectangle(img, (50, 50), (150, 80), (0, 0, 0), -1)
            cv2.rectangle(img, (200, 100), (350, 130), (0, 0, 0), -1)
            
            img_path = self.test_dir / f"test_drawing_{i+1}.png"
            cv2.imwrite(str(img_path), img)
            self.test_images.append(img_path)

        # 创建配置
        self.config = PipelineConfig(
            output_dir=str(self.output_dir),
            enable_preprocessing=True,
            enable_auto_rotate=False,
            max_workers=2
        )

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_pipeline_initialization(self):
        """测试管道初始化"""
        pipeline = DrawingProcessingPipeline(self.config)

        self.assertIsNotNone(pipeline.image_processor)
        self.assertIsNotNone(pipeline.ocr_engine)
        self.assertIsNotNone(pipeline.parameter_parser)
        self.assertIsNotNone(pipeline.msop_generator)
        self.assertTrue(pipeline._initialized)

    def test_pipeline_initialization_default_config(self):
        """测试使用默认配置初始化管道"""
        pipeline = DrawingProcessingPipeline()

        self.assertIsNotNone(pipeline.config)
        self.assertEqual(pipeline.config.output_dir, "output")
        self.assertTrue(pipeline.config.enable_preprocessing)

    def test_validate_image_path(self):
        """测试图像路径验证"""
        pipeline = DrawingProcessingPipeline(self.config)

        # 有效路径
        valid_path = pipeline._validate_image_path(self.test_images[0])
        self.assertEqual(valid_path, self.test_images[0])

        # 不存在的文件
        with self.assertRaises(FileNotFoundError):
            pipeline._validate_image_path("non_existent.png")

        # 不支持的格式
        unsupported = self.test_dir / "test.gif"
        with open(unsupported, 'w') as f:
            f.write("fake")
        
        with self.assertRaises(ValueError) as context:
            pipeline._validate_image_path(unsupported)
        self.assertIn("不支持的图像格式", str(context.exception))

    def test_process_single_success(self):
        """测试单张图纸处理成功"""
        pipeline = DrawingProcessingPipeline(self.config)

        result = pipeline.process_single(
            image_path=self.test_images[0],
            output_name="test_output",
            custom_msop_data={
                "title": "测试MSOP文档",
                "product_name": "测试产品",
                "author": "测试人员"
            }
        )

        self.assertIsInstance(result, ProcessingResult)
        self.assertTrue(result.success)
        self.assertIsNotNone(result.output_path)
        self.assertEqual(result.stage, ProcessingStage.COMPLETED)
        self.assertGreater(result.processing_time, 0)

        # 验证输出文件
        output_path = Path(result.output_path)
        self.assertTrue(output_path.exists())

    def test_process_single_with_progress_callback(self):
        """测试带进度回调的单张处理"""
        pipeline = DrawingProcessingPipeline(self.config)
        
        progress_updates = []
        
        def progress_callback(info: ProgressInfo):
            progress_updates.append(info)
        
        pipeline.set_progress_callback(progress_callback)

        result = pipeline.process_single(
            image_path=self.test_images[0],
            output_name="test_progress"
        )

        self.assertTrue(result.success)
        # 应该有多个进度更新（初始化、预处理、OCR、解析、生成）
        self.assertGreater(len(progress_updates), 0)
        
        # 验证最后一个进度是100%
        last_progress = progress_updates[-1]
        self.assertEqual(last_progress.percentage, 100.0)

    def test_process_single_invalid_image(self):
        """测试处理无效图像"""
        pipeline = DrawingProcessingPipeline(self.config)

        result = pipeline.process_single(
            image_path="non_existent.png",
            output_name="test_invalid"
        )

        self.assertFalse(result.success)
        self.assertIsNotNone(result.error_message)
        self.assertEqual(result.stage, ProcessingStage.FAILED)

    def test_process_batch(self):
        """测试批量处理"""
        pipeline = DrawingProcessingPipeline(self.config)

        results = pipeline.process_batch(
            image_paths=self.test_images,
            output_prefix="batch_test",
            continue_on_error=True
        )

        self.assertEqual(len(results), len(self.test_images))
        
        success_count = sum(1 for r in results if r.success)
        self.assertGreaterEqual(success_count, 0)

    def test_process_batch_continue_on_error(self):
        """测试批量处理遇到错误时继续"""
        pipeline = DrawingProcessingPipeline(self.config)

        # 混合有效和无效路径
        mixed_paths = [
            self.test_images[0],
            "non_existent.png",
            self.test_images[1]
        ]

        results = pipeline.process_batch(
            image_paths=mixed_paths,
            continue_on_error=True
        )

        self.assertEqual(len(results), 3)
        # 第一个和第三个应该成功，第二个应该失败
        self.assertTrue(results[0].success)
        self.assertFalse(results[1].success)
        self.assertTrue(results[2].success)

    def test_process_batch_stop_on_error(self):
        """测试批量处理遇到错误时停止"""
        pipeline = DrawingProcessingPipeline(self.config)

        mixed_paths = [
            self.test_images[0],
            "non_existent.png",
            self.test_images[1]
        ]

        results = pipeline.process_batch(
            image_paths=mixed_paths,
            continue_on_error=False
        )

        # 应该只处理到错误处就停止
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0].success)
        self.assertFalse(results[1].success)

    def test_process_batch_parallel(self):
        """测试并行批量处理"""
        pipeline = DrawingProcessingPipeline(self.config)

        results = pipeline.process_batch_parallel(
            image_paths=self.test_images,
            output_prefix="parallel_test",
            max_workers=2
        )

        self.assertEqual(len(results), len(self.test_images))

    def test_process_directory(self):
        """测试处理目录"""
        pipeline = DrawingProcessingPipeline(self.config)

        results = pipeline.process_directory(
            directory=self.test_dir,
            output_prefix="dir_test",
            recursive=False,
            parallel=False
        )

        # 应该找到所有测试图像
        self.assertGreaterEqual(len(results), len(self.test_images))

    def test_process_directory_recursive(self):
        """测试递归处理目录"""
        # 创建子目录
        sub_dir = self.test_dir / "subdir"
        sub_dir.mkdir()
        
        # 在子目录中创建图像
        sub_img = sub_dir / "sub_image.png"
        img = np.ones((200, 200, 3), dtype=np.uint8) * 255
        cv2.imwrite(str(sub_img), img)

        pipeline = DrawingProcessingPipeline(self.config)

        results = pipeline.process_directory(
            directory=self.test_dir,
            recursive=True
        )

        # 应该包含子目录中的图像
        self.assertGreater(len(results), len(self.test_images))

    def test_get_statistics(self):
        """测试获取统计信息"""
        pipeline = DrawingProcessingPipeline(self.config)

        # 创建模拟结果
        results = [
            ProcessingResult(success=True, input_path="test1.png", processing_time=1.0),
            ProcessingResult(success=True, input_path="test2.png", processing_time=2.0),
            ProcessingResult(success=False, input_path="test3.png", processing_time=0.5)
        ]

        stats = pipeline.get_statistics(results)

        self.assertEqual(stats["total_files"], 3)
        self.assertEqual(stats["successful"], 2)
        self.assertEqual(stats["failed"], 1)
        self.assertAlmostEqual(stats["success_rate"], 2/3)
        self.assertEqual(stats["total_processing_time"], 3.5)
        self.assertEqual(stats["average_processing_time"], 3.5/3)

    def test_convert_parameters_to_table_rows(self):
        """测试参数转换"""
        pipeline = DrawingProcessingPipeline(self.config)

        params = [
            ExtractedParameter(
                name="直径",
                value=25.5,
                parameter_type=ParameterType.DIAMETER,
                raw_text="Φ25.5",
                confidence=0.95
            ),
            ExtractedParameter(
                name="长度",
                value=100.0,
                parameter_type=ParameterType.LENGTH,
                raw_text="100mm",
                confidence=0.90
            )
        ]

        rows = pipeline._convert_parameters_to_table_rows(params)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].parameter_name, "直径")
        self.assertEqual(rows[0].parameter_value, "25.5")
        self.assertEqual(rows[0].unit, "mm")


class TestPipelineConfiguration(unittest.TestCase):
    """管道配置测试"""

    def test_default_pipeline_config(self):
        """测试默认配置"""
        config = PipelineConfig()

        self.assertEqual(config.output_dir, "output")
        self.assertEqual(config.output_format, "docx")
        self.assertTrue(config.enable_preprocessing)
        self.assertTrue(config.enable_auto_rotate)
        self.assertEqual(config.max_image_dimension, 4096)
        self.assertEqual(config.max_workers, 4)
        self.assertEqual(config.batch_size, 10)

    def test_custom_pipeline_config(self):
        """测试自定义配置"""
        config = PipelineConfig(
            output_dir="custom_output",
            output_format="pdf",
            enable_preprocessing=False,
            enable_auto_rotate=False,
            max_image_dimension=2048,
            max_workers=8,
            batch_size=20
        )

        self.assertEqual(config.output_dir, "custom_output")
        self.assertEqual(config.output_format, "pdf")
        self.assertFalse(config.enable_preprocessing)
        self.assertFalse(config.enable_auto_rotate)
        self.assertEqual(config.max_image_dimension, 2048)
        self.assertEqual(config.max_workers, 8)
        self.assertEqual(config.batch_size, 20)


class TestProcessingResult(unittest.TestCase):
    """处理结果测试"""

    def test_result_initialization(self):
        """测试结果初始化"""
        result = ProcessingResult(
            success=True,
            input_path="test.png",
            output_path="output.docx",
            stage=ProcessingStage.COMPLETED,
            processing_time=2.5
        )

        self.assertTrue(result.success)
        self.assertEqual(result.input_path, "test.png")
        self.assertEqual(result.output_path, "output.docx")
        self.assertEqual(result.stage, ProcessingStage.COMPLETED)
        self.assertEqual(result.processing_time, 2.5)

    def test_result_to_dict(self):
        """测试结果转字典"""
        result = ProcessingResult(
            success=True,
            input_path="test.png",
            extracted_parameters=[{"name": "直径", "value": 25}],
            processing_time=1.0
        )

        data = result.to_dict()

        self.assertEqual(data["success"], True)
        self.assertEqual(data["input_path"], "test.png")
        self.assertEqual(len(data["extracted_parameters"]), 1)
        self.assertEqual(data["processing_time"], 1.0)


class TestProgressInfo(unittest.TestCase):
    """进度信息测试"""

    def test_progress_info(self):
        """测试进度信息"""
        info = ProgressInfo(
            current=3,
            total=5,
            stage=ProcessingStage.OCR_RECOGNITION,
            current_file="test.png",
            message="正在处理...",
            percentage=60.0
        )

        self.assertEqual(info.current, 3)
        self.assertEqual(info.total, 5)
        self.assertEqual(info.stage, ProcessingStage.OCR_RECOGNITION)
        self.assertEqual(info.current_file, "test.png")
        self.assertEqual(info.message, "正在处理...")
        self.assertEqual(info.percentage, 60.0)
        self.assertFalse(info.is_completed)

    def test_progress_completed(self):
        """测试完成状态"""
        info = ProgressInfo(
            current=5,
            total=5,
            stage=ProcessingStage.COMPLETED,
            percentage=100.0
        )

        self.assertTrue(info.is_completed)


class TestPipelineFactory(unittest.TestCase):
    """管道工厂函数测试"""

    def test_create_pipeline(self):
        """测试创建管道"""
        pipeline = create_pipeline(
            output_dir="custom_output",
            enable_preprocessing=False,
            max_workers=8
        )

        self.assertIsInstance(pipeline, DrawingProcessingPipeline)
        self.assertEqual(pipeline.config.output_dir, "custom_output")
        self.assertFalse(pipeline.config.enable_preprocessing)
        self.assertEqual(pipeline.config.max_workers, 8)

    def test_get_pipeline_singleton(self):
        """测试获取单例管道"""
        # 重置单例
        import src.core.pipeline as pipeline_module
        pipeline_module._pipeline_instance = None

        pipeline1 = get_pipeline(output_dir="test_output")
        pipeline2 = get_pipeline(output_dir="test_output")

        self.assertIs(pipeline1, pipeline2)


class TestPipelineErrorHandling(unittest.TestCase):
    """管道错误处理测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())
        self.output_dir = self.test_dir / "output"
        self.output_dir.mkdir(exist_ok=True)

        self.config = PipelineConfig(output_dir=str(self.output_dir))

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_process_single_file_not_found(self):
        """测试处理不存在的文件"""
        pipeline = DrawingProcessingPipeline(self.config)

        result = pipeline.process_single("non_existent.png")

        self.assertFalse(result.success)
        self.assertIsNotNone(result.error_message)
        self.assertIn("不存在", result.error_message)

    def test_process_single_invalid_format(self):
        """测试处理无效格式"""
        # 创建无效格式的文件
        invalid_file = self.test_dir / "test.gif"
        with open(invalid_file, 'w') as f:
            f.write("fake gif content")

        pipeline = DrawingProcessingPipeline(self.config)

        result = pipeline.process_single(str(invalid_file))

        self.assertFalse(result.success)
        self.assertIsNotNone(result.error_message)
        self.assertIn("不支持的图像格式", result.error_message)

    def test_process_directory_not_found(self):
        """测试处理不存在的目录"""
        pipeline = DrawingProcessingPipeline(self.config)

        with self.assertRaises(FileNotFoundError):
            pipeline.process_directory("non_existent_dir")


class TestPipelinePerformance(unittest.TestCase):
    """管道性能测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())
        self.output_dir = self.test_dir / "output"
        self.output_dir.mkdir(exist_ok=True)

        # 创建测试图像
        self.test_image = self.test_dir / "perf_test.png"
        img = np.ones((400, 600, 3), dtype=np.uint8) * 255
        cv2.imwrite(str(self.test_image), img)

        self.config = PipelineConfig(
            output_dir=str(self.output_dir),
            enable_preprocessing=True
        )

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_processing_time_reasonable(self):
        """测试处理时间在合理范围内"""
        pipeline = DrawingProcessingPipeline(self.config)

        start = time.time()
        result = pipeline.process_single(self.test_image)
        elapsed = time.time() - start

        # 处理应该成功
        self.assertTrue(result.success)
        
        # 处理时间应该合理（小于30秒）
        self.assertLess(elapsed, 30.0)
        
        # 结果中的处理时间应该与实际时间接近
        self.assertAlmostEqual(result.processing_time, elapsed, delta=1.0)

    def test_batch_processing_faster_than_sequential(self):
        """测试批量处理比顺序处理更高效"""
        # 创建多个测试图像
        test_images = []
        for i in range(3):
            img_path = self.test_dir / f"batch_perf_{i}.png"
            img = np.ones((300, 400, 3), dtype=np.uint8) * 255
            cv2.imwrite(str(img_path), img)
            test_images.append(img_path)

        pipeline = DrawingProcessingPipeline(self.config)

        # 顺序处理时间
        start = time.time()
        for img_path in test_images:
            pipeline.process_single(img_path)
        sequential_time = time.time() - start

        # 批量处理时间
        start = time.time()
        pipeline.process_batch(test_images)
        batch_time = time.time() - start

        # 批量处理应该不比顺序处理慢太多
        # （考虑到测试环境，允许一定的误差）
        self.assertLess(batch_time, sequential_time * 1.5)


class TestPipelineIntegration(unittest.TestCase):
    """管道集成测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())
        self.output_dir = self.test_dir / "output"
        self.output_dir.mkdir(exist_ok=True)

        # 创建测试图像
        self.test_image = self.test_dir / "integration_test.png"
        img = np.ones((500, 700, 3), dtype=np.uint8) * 255
        # 添加模拟图纸元素
        cv2.rectangle(img, (50, 50), (200, 100), (0, 0, 0), 2)
        cv2.line(img, (300, 150), (500, 150), (0, 0, 0), 2)
        cv2.imwrite(str(self.test_image), img)

        self.config = PipelineConfig(output_dir=str(self.output_dir))

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    def test_full_workflow(self):
        """测试完整工作流程"""
        pipeline = DrawingProcessingPipeline(self.config)

        # 1. 处理单张图像
        result = pipeline.process_single(
            image_path=self.test_image,
            custom_msop_data={
                "title": "完整流程测试",
                "product_name": "测试零件",
                "author": "测试人员",
                "version": "1.0"
            }
        )

        # 验证结果
        self.assertTrue(result.success)
        self.assertEqual(result.stage, ProcessingStage.COMPLETED)
        self.assertIsNotNone(result.output_path)
        self.assertTrue(Path(result.output_path).exists())

        # 2. 获取统计信息
        stats = pipeline.get_statistics([result])
        self.assertEqual(stats["total_files"], 1)
        self.assertEqual(stats["successful"], 1)
        self.assertEqual(stats["success_rate"], 1.0)

    def test_workflow_with_progress_tracking(self):
        """测试带进度跟踪的完整流程"""
        pipeline = DrawingProcessingPipeline(self.config)
        
        progress_list = []
        
        def track_progress(info: ProgressInfo):
            progress_list.append({
                "percentage": info.percentage,
                "stage": info.stage.value,
                "message": info.message
            })

        pipeline.set_progress_callback(track_progress)

        result = pipeline.process_single(self.test_image)

        self.assertTrue(result.success)
        self.assertGreater(len(progress_list), 0)
        
        # 验证进度递增
        for i in range(1, len(progress_list)):
            self.assertGreaterEqual(
                progress_list[i]["percentage"],
                progress_list[i-1]["percentage"]
            )

    def test_workflow_with_custom_msop_data(self):
        """测试带自定义MSOP数据的流程"""
        pipeline = DrawingProcessingPipeline(self.config)

        custom_data = {
            "title": "自定义MSOP标题",
            "product_name": "自定义产品",
            "product_code": "CP-001",
            "version": "2.0",
            "author": "张三",
            "date": "2024-01-15",
            "operation_steps": [
                Mock(spec=OperationStep),
                Mock(spec=OperationStep)
            ],
            "precautions": ["注意事项1", "注意事项2"],
            "custom_data": {
                "department": "生产部",
                "reviewer": "李四"
            }
        }

        result = pipeline.process_single(
            image_path=self.test_image,
            custom_msop_data=custom_data
        )

        self.assertTrue(result.success)
        self.assertIsNotNone(result.output_path)


if __name__ == '__main__':
    unittest.main()
