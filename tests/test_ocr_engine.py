"""
OCR文本识别引擎单元测试
"""

import os
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import cv2
import numpy as np

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.ocr_engine import (
    OCREngine,
    OCREngineConfig,
    OCREngineType,
    OCRError,
    OCREngineNotInitializedError,
    OCRRecognitionError,
    create_ocr_engine,
    get_ocr_engine
)
from src.core.text_region import (
    TextRegion,
    OCRResult,
    BoundingBox,
    TextRegionType,
    RegionFilter
)
from src.core.image_processor import ProcessingConfig


class TestBoundingBox(unittest.TestCase):
    """边界框测试类"""

    def setUp(self):
        """测试前准备"""
        self.bbox = BoundingBox(x=10, y=20, width=100, height=50)

    def test_basic_properties(self):
        """测试基本属性"""
        self.assertEqual(self.bbox.x, 10)
        self.assertEqual(self.bbox.y, 20)
        self.assertEqual(self.bbox.width, 100)
        self.assertEqual(self.bbox.height, 50)

    def test_computed_properties(self):
        """测试计算属性"""
        self.assertEqual(self.bbox.left, 10)
        self.assertEqual(self.bbox.top, 20)
        self.assertEqual(self.bbox.right, 110)
        self.assertEqual(self.bbox.bottom, 70)
        self.assertEqual(self.bbox.center, (60, 45))
        self.assertEqual(self.bbox.area, 5000)

    def test_to_tuple(self):
        """测试转换为元组"""
        self.assertEqual(self.bbox.to_tuple(), (10, 20, 100, 50))

    def test_to_corners(self):
        """测试转换为角点"""
        corners = self.bbox.to_corners()
        expected = ((10, 20), (110, 20), (110, 70), (10, 70))
        self.assertEqual(corners, expected)

    def test_contains_point(self):
        """测试点包含检测"""
        self.assertTrue(self.bbox.contains_point(50, 40))
        self.assertTrue(self.bbox.contains_point(10, 20))  # 边界点
        self.assertTrue(self.bbox.contains_point(110, 70))  # 边界点
        self.assertFalse(self.bbox.contains_point(5, 40))   # 外部点
        self.assertFalse(self.bbox.contains_point(50, 100)) # 外部点

    def test_intersects(self):
        """测试相交检测"""
        # 相交的框
        bbox2 = BoundingBox(x=50, y=30, width=100, height=50)
        self.assertTrue(self.bbox.intersects(bbox2))

        # 不相交的框
        bbox3 = BoundingBox(x=200, y=200, width=50, height=50)
        self.assertFalse(self.bbox.intersects(bbox3))

        # 包含关系
        bbox4 = BoundingBox(x=20, y=30, width=50, height=30)
        self.assertTrue(self.bbox.intersects(bbox4))

    def test_intersection_area(self):
        """测试交集面积计算"""
        # 相交50x40
        bbox2 = BoundingBox(x=60, y=30, width=50, height=40)
        self.assertEqual(self.bbox.intersection_area(bbox2), 2000)

        # 不相交
        bbox3 = BoundingBox(x=200, y=200, width=50, height=50)
        self.assertEqual(self.bbox.intersection_area(bbox3), 0)

    def test_iou(self):
        """测试IoU计算"""
        # 完全重合
        bbox_same = BoundingBox(x=10, y=20, width=100, height=50)
        self.assertEqual(self.bbox.iou(bbox_same), 1.0)

        # 不相交
        bbox_far = BoundingBox(x=200, y=200, width=50, height=50)
        self.assertEqual(self.bbox.iou(bbox_far), 0.0)

        # 部分相交
        bbox_partial = BoundingBox(x=60, y=30, width=100, height=50)
        expected_iou = 2000 / (5000 + 5000 - 2000)  # 交集/并集
        self.assertAlmostEqual(self.bbox.iou(bbox_partial), expected_iou)

    def test_expand(self):
        """测试扩展边界框"""
        expanded = self.bbox.expand(10)
        self.assertEqual(expanded.x, 0)  # 10-10=0，但最小为0
        self.assertEqual(expanded.y, 10)  # 20-10=10
        self.assertEqual(expanded.width, 120)  # 100+20
        self.assertEqual(expanded.height, 70)  # 50+20

    def test_to_dict(self):
        """测试转换为字典"""
        d = self.bbox.to_dict()
        expected = {'x': 10, 'y': 20, 'width': 100, 'height': 50}
        self.assertEqual(d, expected)

    def test_from_dict(self):
        """测试从字典创建"""
        d = {'x': 10, 'y': 20, 'width': 100, 'height': 50}
        bbox = BoundingBox.from_dict(d)
        self.assertEqual(bbox.x, 10)
        self.assertEqual(bbox.y, 20)
        self.assertEqual(bbox.width, 100)
        self.assertEqual(bbox.height, 50)

    def test_from_xyxy(self):
        """测试从xyxy坐标创建"""
        bbox = BoundingBox.from_xyxy(10, 20, 110, 70)
        self.assertEqual(bbox.x, 10)
        self.assertEqual(bbox.y, 20)
        self.assertEqual(bbox.width, 100)
        self.assertEqual(bbox.height, 50)

        # 反向坐标
        bbox2 = BoundingBox.from_xyxy(110, 70, 10, 20)
        self.assertEqual(bbox2.x, 10)
        self.assertEqual(bbox2.y, 20)
        self.assertEqual(bbox2.width, 100)
        self.assertEqual(bbox2.height, 50)


class TestTextRegion(unittest.TestCase):
    """文本区域测试类"""

    def setUp(self):
        """测试前准备"""
        self.bbox = BoundingBox(x=10, y=20, width=100, height=30)
        self.region = TextRegion(
            text="测试文本",
            bbox=self.bbox,
            confidence=85.5,
            region_type=TextRegionType.LABEL,
            language="zh"
        )

    def test_basic_properties(self):
        """测试基本属性"""
        self.assertEqual(self.region.text, "测试文本")
        self.assertEqual(self.region.confidence, 85.5)
        self.assertEqual(self.region.region_type, TextRegionType.LABEL)
        self.assertEqual(self.region.language, "zh")

    def test_confidence_clamping(self):
        """测试置信度范围限制"""
        # 超过100
        region_high = TextRegion(text="test", bbox=self.bbox, confidence=150)
        self.assertEqual(region_high.confidence, 100.0)

        # 负数
        region_low = TextRegion(text="test", bbox=self.bbox, confidence=-10)
        self.assertEqual(region_low.confidence, 0.0)

    def test_is_chinese(self):
        """测试中文检测"""
        self.assertTrue(self.region.is_chinese)

        region_en = TextRegion(text="Hello", bbox=self.bbox)
        self.assertFalse(region_en.is_chinese)

        region_mixed = TextRegion(text="Hello世界", bbox=self.bbox)
        self.assertTrue(region_mixed.is_chinese)

    def test_is_english(self):
        """测试英文检测"""
        region_en = TextRegion(text="Hello World", bbox=self.bbox)
        self.assertTrue(region_en.is_english)

        region_zh = TextRegion(text="中文", bbox=self.bbox)
        self.assertFalse(region_zh.is_english)

    def test_text_length(self):
        """测试文本长度"""
        self.assertEqual(self.region.text_length, 4)

    def test_confidence_levels(self):
        """测试置信度级别"""
        # 高置信度
        region_high = TextRegion(text="test", bbox=self.bbox, confidence=85)
        self.assertTrue(region_high.is_high_confidence)
        self.assertFalse(region_high.is_low_confidence)

        # 中置信度
        region_mid = TextRegion(text="test", bbox=self.bbox, confidence=70)
        self.assertTrue(region_mid.is_medium_confidence)
        self.assertFalse(region_mid.is_high_confidence)
        self.assertFalse(region_mid.is_low_confidence)

        # 低置信度
        region_low = TextRegion(text="test", bbox=self.bbox, confidence=50)
        self.assertTrue(region_low.is_low_confidence)
        self.assertFalse(region_low.is_high_confidence)

    def test_to_dict(self):
        """测试转换为字典"""
        d = self.region.to_dict()
        self.assertEqual(d['text'], "测试文本")
        self.assertEqual(d['confidence'], 85.5)
        self.assertEqual(d['region_type'], "label")
        self.assertEqual(d['language'], "zh")

    def test_to_json(self):
        """测试转换为JSON"""
        json_str = self.region.to_json()
        self.assertIn("测试文本", json_str)
        self.assertIn("label", json_str)

    def test_from_dict(self):
        """测试从字典创建"""
        d = {
            'text': '测试',
            'bbox': {'x': 10, 'y': 20, 'width': 100, 'height': 30},
            'confidence': 90.0,
            'region_type': 'value',
            'language': 'zh',
            'line_number': 1,
            'block_number': 2
        }
        region = TextRegion.from_dict(d)
        self.assertEqual(region.text, '测试')
        self.assertEqual(region.confidence, 90.0)
        self.assertEqual(region.region_type, TextRegionType.VALUE)

    def test_from_tesseract_data(self):
        """测试从Tesseract数据创建"""
        region = TextRegion.from_tesseract_data(
            text="Hello World",
            x=10, y=20, width=100, height=30,
            confidence=85.0,
            line_num=1,
            block_num=2
        )
        self.assertEqual(region.text, "Hello World")
        self.assertEqual(region.language, "en")
        self.assertEqual(region.line_number, 1)
        self.assertEqual(region.block_number, 2)

        # 中文检测
        region_zh = TextRegion.from_tesseract_data(
            text="中文测试",
            x=10, y=20, width=100, height=30,
            confidence=90.0
        )
        self.assertEqual(region_zh.language, "zh")

        # 混合检测
        region_mixed = TextRegion.from_tesseract_data(
            text="Hello中文",
            x=10, y=20, width=100, height=30,
            confidence=90.0
        )
        self.assertEqual(region_mixed.language, "mixed")


class TestOCRResult(unittest.TestCase):
    """OCR结果测试类"""

    def setUp(self):
        """测试前准备"""
        self.regions = [
            TextRegion(
                text="文本1",
                bbox=BoundingBox(x=10, y=10, width=50, height=20),
                confidence=90.0,
                block_number=1,
                line_number=1
            ),
            TextRegion(
                text="文本2",
                bbox=BoundingBox(x=10, y=40, width=50, height=20),
                confidence=70.0,
                block_number=1,
                line_number=2
            ),
            TextRegion(
                text="文本3",
                bbox=BoundingBox(x=10, y=70, width=50, height=20),
                confidence=50.0,
                block_number=2,
                line_number=1
            )
        ]
        self.result = OCRResult(
            text_regions=self.regions,
            image_width=200,
            image_height=100,
            processing_time=1.5
        )

    def test_full_text(self):
        """测试完整文本获取"""
        full_text = self.result.full_text
        self.assertIn("文本1", full_text)
        self.assertIn("文本2", full_text)
        self.assertIn("文本3", full_text)

    def test_region_count(self):
        """测试区域数量"""
        self.assertEqual(self.result.region_count, 3)

    def test_average_confidence(self):
        """测试平均置信度"""
        expected_avg = (90.0 + 70.0 + 50.0) / 3
        self.assertEqual(self.result.average_confidence, expected_avg)

    def test_average_confidence_empty(self):
        """测试空结果平均置信度"""
        empty_result = OCRResult()
        self.assertEqual(empty_result.average_confidence, 0.0)

    def test_high_confidence_regions(self):
        """测试高置信度区域筛选"""
        high_conf = self.result.high_confidence_regions
        self.assertEqual(len(high_conf), 1)
        self.assertEqual(high_conf[0].text, "文本1")

    def test_low_confidence_regions(self):
        """测试低置信度区域筛选"""
        low_conf = self.result.low_confidence_regions
        self.assertEqual(len(low_conf), 1)
        self.assertEqual(low_conf[0].text, "文本3")

    def test_get_regions_in_area(self):
        """测试区域范围筛选"""
        regions = self.result.get_regions_in_area(5, 5, 60, 60)
        self.assertEqual(len(regions), 2)  # 文本1和文本2

    def test_get_regions_by_confidence(self):
        """测试置信度范围筛选"""
        regions = self.result.get_regions_by_confidence(60, 80)
        self.assertEqual(len(regions), 1)
        self.assertEqual(regions[0].text, "文本2")

    def test_add_region(self):
        """测试添加区域"""
        new_region = TextRegion(
            text="新文本",
            bbox=BoundingBox(x=10, y=100, width=50, height=20),
            confidence=95.0
        )
        self.result.add_region(new_region)
        self.assertEqual(self.result.region_count, 4)

    def test_merge_results(self):
        """测试结果合并"""
        other_result = OCRResult(
            text_regions=[
                TextRegion(
                    text="其他文本",
                    bbox=BoundingBox(x=10, y=10, width=50, height=20),
                    confidence=80.0
                )
            ],
            image_width=150,
            image_height=80,
            processing_time=0.5
        )
        merged = self.result.merge_results(other_result)
        self.assertEqual(merged.region_count, 4)
        self.assertEqual(merged.processing_time, 2.0)

    def test_to_dict(self):
        """测试转换为字典"""
        d = self.result.to_dict()
        self.assertEqual(d['image_width'], 200)
        self.assertEqual(d['image_height'], 100)
        self.assertEqual(d['region_count'], 3)
        self.assertIn('full_text', d)

    def test_to_json(self):
        """测试转换为JSON"""
        json_str = self.result.to_json()
        self.assertIn("文本1", json_str)
        self.assertIn("image_width", json_str)

    def test_from_dict(self):
        """测试从字典创建"""
        d = self.result.to_dict()
        new_result = OCRResult.from_dict(d)
        self.assertEqual(new_result.region_count, 3)
        self.assertEqual(new_result.image_width, 200)


class TestRegionFilter(unittest.TestCase):
    """区域过滤器测试类"""

    def setUp(self):
        """测试前准备"""
        self.regions = [
            TextRegion(text="高置信度", bbox=BoundingBox(0, 0, 50, 20), confidence=90),
            TextRegion(text="中置信度", bbox=BoundingBox(0, 30, 50, 20), confidence=70),
            TextRegion(text="低置信度", bbox=BoundingBox(0, 60, 50, 20), confidence=40),
        ]

    def test_filter_by_confidence(self):
        """测试置信度过滤"""
        filtered = RegionFilter.filter_by_confidence(self.regions, min_confidence=60)
        self.assertEqual(len(filtered), 2)

    def test_filter_by_size(self):
        """测试尺寸过滤"""
        filtered = RegionFilter.filter_by_size(self.regions, min_width=40, max_height=25)
        self.assertEqual(len(filtered), 3)

        filtered = RegionFilter.filter_by_size(self.regions, min_width=60)
        self.assertEqual(len(filtered), 0)

    def test_filter_by_text_length(self):
        """测试文本长度过滤"""
        filtered = RegionFilter.filter_by_text_length(self.regions, min_length=3)
        self.assertEqual(len(filtered), 3)

        filtered = RegionFilter.filter_by_text_length(self.regions, min_length=5)
        self.assertEqual(len(filtered), 0)

    def test_remove_duplicates(self):
        """测试去重"""
        # 创建有重叠的区域
        duplicate_regions = [
            TextRegion(text="文本1", bbox=BoundingBox(0, 0, 50, 20), confidence=90),
            TextRegion(text="文本1重复", bbox=BoundingBox(5, 5, 45, 15), confidence=80),  # 高IoU
            TextRegion(text="文本2", bbox=BoundingBox(100, 100, 50, 20), confidence=85),  # 不重叠
        ]
        filtered = RegionFilter.remove_duplicates(duplicate_regions, iou_threshold=0.5)
        self.assertEqual(len(filtered), 2)

    def test_sort_by_position(self):
        """测试位置排序"""
        regions = [
            TextRegion(text="C", bbox=BoundingBox(20, 10, 10, 10)),
            TextRegion(text="A", bbox=BoundingBox(10, 10, 10, 10)),
            TextRegion(text="B", bbox=BoundingBox(15, 5, 10, 10)),
        ]
        sorted_regions = RegionFilter.sort_by_position(regions, primary='y', secondary='x')
        self.assertEqual(sorted_regions[0].text, "B")  # y最小
        self.assertEqual(sorted_regions[1].text, "A")  # y相同，x较小
        self.assertEqual(sorted_regions[2].text, "C")


class TestOCREngineConfig(unittest.TestCase):
    """OCR引擎配置测试类"""

    def test_default_config(self):
        """测试默认配置"""
        config = OCREngineConfig()
        self.assertEqual(config.lang, "chi_sim+eng")
        self.assertEqual(config.oem, 3)
        self.assertEqual(config.psm, 3)
        self.assertTrue(config.enable_preprocessing)
        self.assertEqual(config.min_confidence, 30.0)
        self.assertTrue(config.filter_low_confidence)

    def test_custom_config(self):
        """测试自定义配置"""
        config = OCREngineConfig(
            lang="eng",
            oem=1,
            psm=6,
            min_confidence=50.0
        )
        self.assertEqual(config.lang, "eng")
        self.assertEqual(config.oem, 1)
        self.assertEqual(config.psm, 6)
        self.assertEqual(config.min_confidence, 50.0)

    def test_config_string_building(self):
        """测试配置字符串构建"""
        config = OCREngineConfig(oem=2, psm=4)
        self.assertIn("--oem 2", config.custom_config)
        self.assertIn("--psm 4", config.custom_config)


class TestOCREngine(unittest.TestCase):
    """OCR引擎测试类"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())

        # 创建测试图像
        self.test_image = np.ones((200, 300, 3), dtype=np.uint8) * 255
        # 添加一些黑色文本区域模拟
        cv2.rectangle(self.test_image, (50, 50), (150, 80), (0, 0, 0), -1)
        cv2.rectangle(self.test_image, (50, 100), (150, 130), (0, 0, 0), -1)

        self.test_image_path = self.test_dir / "test_image.png"
        cv2.imwrite(str(self.test_image_path), self.test_image)

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    @patch('src.core.ocr_engine.pytesseract')
    def test_initialization(self, mock_tesseract):
        """测试引擎初始化"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        config = OCREngineConfig()
        engine = OCREngine(config)

        self.assertTrue(engine.is_initialized)
        mock_tesseract.get_tesseract_version.assert_called_once()

    @patch('src.core.ocr_engine.pytesseract')
    def test_initialization_failure(self, mock_tesseract):
        """测试初始化失败"""
        mock_tesseract.get_tesseract_version.side_effect = Exception("Tesseract not found")

        with self.assertRaises(OCREngineNotInitializedError):
            OCREngine()

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_full_image(self, mock_tesseract):
        """测试全图识别"""
        # 模拟Tesseract返回数据
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Hello', 'World', ''],
            'conf': ['90', '85', '-1'],
            'left': [10, 100, 0],
            'top': [10, 10, 0],
            'width': [50, 60, 0],
            'height': [20, 20, 0],
            'block_num': [1, 1, 0],
            'line_num': [1, 1, 0]
        }

        engine = OCREngine()
        result = engine.recognize_full_image(self.test_image_path, preprocess=False)

        self.assertIsInstance(result, OCRResult)
        self.assertEqual(result.region_count, 2)
        mock_tesseract.image_to_data.assert_called_once()

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_region(self, mock_tesseract):
        """测试区域识别"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Region'],
            'conf': ['95'],
            'left': [5],
            'top': [5],
            'width': [40],
            'height': [15],
            'block_num': [1],
            'line_num': [1]
        }

        engine = OCREngine()
        result = engine.recognize_region(
            self.test_image_path,
            x=50, y=50, width=100, height=50,
            preprocess=False
        )

        self.assertIsInstance(result, OCRResult)
        self.assertEqual(result.region_count, 1)

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_text_only(self, mock_tesseract):
        """测试仅返回文本"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Hello', 'World'],
            'conf': ['90', '85'],
            'left': [10, 100],
            'top': [10, 10],
            'width': [50, 60],
            'height': [20, 20],
            'block_num': [1, 1],
            'line_num': [1, 1]
        }

        engine = OCREngine()
        text = engine.recognize_text_only(self.test_image_path, preprocess=False)

        self.assertIn("Hello", text)
        self.assertIn("World", text)

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_with_numpy_array(self, mock_tesseract):
        """测试使用numpy数组识别"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Test'],
            'conf': ['90'],
            'left': [10],
            'top': [10],
            'width': [50],
            'height': [20],
            'block_num': [1],
            'line_num': [1]
        }

        engine = OCREngine()
        result = engine.recognize(self.test_image, preprocess=False)

        self.assertIsInstance(result, OCRResult)

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_file_not_found(self, mock_tesseract):
        """测试文件不存在错误"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()
        with self.assertRaises(OCRRecognitionError):
            engine.recognize("non_existent_file.png")

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_invalid_image(self, mock_tesseract):
        """测试无效图像错误"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()
        with self.assertRaises(OCRRecognitionError):
            engine.recognize(None)

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_invalid_region(self, mock_tesseract):
        """测试无效区域错误"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()
        with self.assertRaises(OCRRecognitionError):
            engine.recognize(self.test_image, region=(0, 0, 0, 0))

    @patch('src.core.ocr_engine.pytesseract')
    def test_set_language(self, mock_tesseract):
        """测试设置语言"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()
        engine.set_language("eng")

        self.assertEqual(engine.config.lang, "eng")

    @patch('src.core.ocr_engine.pytesseract')
    def test_update_config(self, mock_tesseract):
        """测试更新配置"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()
        engine.update_config(min_confidence=50.0, psm=6)

        self.assertEqual(engine.config.min_confidence, 50.0)
        self.assertEqual(engine.config.psm, 6)

    @patch('src.core.ocr_engine.pytesseract')
    def test_get_supported_languages(self, mock_tesseract):
        """测试获取支持的语言"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.get_languages.return_value = ['eng', 'chi_sim']

        engine = OCREngine()
        langs = engine.get_supported_languages()

        self.assertEqual(langs, ['eng', 'chi_sim'])

    @patch('src.core.ocr_engine.pytesseract')
    def test_get_image_with_boxes(self, mock_tesseract):
        """测试绘制识别框"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()

        # 创建模拟OCR结果
        ocr_result = OCRResult(
            text_regions=[
                TextRegion(
                    text="Test",
                    bbox=BoundingBox(x=10, y=10, width=50, height=20),
                    confidence=90.0
                )
            ]
        )

        result_image = engine.get_image_with_boxes(self.test_image, ocr_result)

        self.assertEqual(result_image.shape, self.test_image.shape)

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognize_regions(self, mock_tesseract):
        """测试批量区域识别"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Region'],
            'conf': ['90'],
            'left': [5],
            'top': [5],
            'width': [40],
            'height': [15],
            'block_num': [1],
            'line_num': [1]
        }

        engine = OCREngine()
        regions = [(10, 10, 50, 50), (100, 100, 50, 50)]
        results = engine.recognize_regions(self.test_image, regions, preprocess=False)

        self.assertEqual(len(results), 2)
        for result in results:
            self.assertIsInstance(result, OCRResult)


class TestOCREngineFactory(unittest.TestCase):
    """OCR引擎工厂函数测试类"""

    @patch('src.core.ocr_engine.pytesseract')
    def test_create_ocr_engine(self, mock_tesseract):
        """测试创建引擎工厂函数"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = create_ocr_engine(lang="eng", min_confidence=40.0)

        self.assertIsInstance(engine, OCREngine)
        self.assertEqual(engine.config.lang, "eng")
        self.assertEqual(engine.config.min_confidence, 40.0)

    @patch('src.core.ocr_engine.pytesseract')
    def test_get_ocr_engine_singleton(self, mock_tesseract):
        """测试获取单例引擎"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        # 清除单例
        import src.core.ocr_engine as ocr_module
        ocr_module._ocr_engine_instance = None

        engine1 = get_ocr_engine()
        engine2 = get_ocr_engine()

        self.assertIs(engine1, engine2)


class TestOCREnginePreprocessing(unittest.TestCase):
    """OCR引擎预处理测试类"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = Path(tempfile.mkdtemp())

        # 创建测试图像
        self.test_image = np.ones((200, 300, 3), dtype=np.uint8) * 255
        self.test_image_path = self.test_dir / "test_image.png"
        cv2.imwrite(str(self.test_image_path), self.test_image)

    def tearDown(self):
        """测试后清理"""
        import shutil
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir)

    @patch('src.core.ocr_engine.pytesseract')
    def test_preprocess_image(self, mock_tesseract):
        """测试图像预处理"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Test'],
            'conf': ['90'],
            'left': [10],
            'top': [10],
            'width': [50],
            'height': [20],
            'block_num': [1],
            'line_num': [1]
        }

        config = OCREngineConfig(enable_preprocessing=True)
        engine = OCREngine(config)

        result = engine.recognize(self.test_image, preprocess=True)
        self.assertIsInstance(result, OCRResult)

    @patch('src.core.ocr_engine.pytesseract')
    def test_preprocess_disabled(self, mock_tesseract):
        """测试禁用预处理"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.return_value = {
            'text': ['Test'],
            'conf': ['90'],
            'left': [10],
            'top': [10],
            'width': [50],
            'height': [20],
            'block_num': [1],
            'line_num': [1]
        }

        config = OCREngineConfig(enable_preprocessing=False)
        engine = OCREngine(config)

        result = engine.recognize(self.test_image, preprocess=True)
        self.assertIsInstance(result, OCRResult)

    @patch('src.core.ocr_engine.pytesseract')
    def test_validate_image(self, mock_tesseract):
        """测试图像验证"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"

        engine = OCREngine()

        # 有效图像
        valid = engine._validate_image(self.test_image)
        self.assertIsNotNone(valid)

        # None图像
        with self.assertRaises(ValueError):
            engine._validate_image(None)

        # 空数组
        with self.assertRaises(ValueError):
            engine._validate_image(np.array([]))

        # 类型转换
        float_image = np.ones((100, 100, 3), dtype=np.float32) * 0.5
        converted = engine._validate_image(float_image)
        self.assertEqual(converted.dtype, np.uint8)


class TestOCREngineErrors(unittest.TestCase):
    """OCR引擎错误处理测试类"""

    def test_ocr_error_base(self):
        """测试基础OCR错误"""
        with self.assertRaises(OCRError):
            raise OCRError("Test error")

    def test_engine_not_initialized_error(self):
        """测试引擎未初始化错误"""
        with self.assertRaises(OCREngineNotInitializedError):
            raise OCREngineNotInitializedError("Not initialized")

    def test_recognition_error(self):
        """测试识别错误"""
        with self.assertRaises(OCRRecognitionError):
            raise OCRRecognitionError("Recognition failed")

    @patch('src.core.ocr_engine.pytesseract')
    def test_recognition_exception_handling(self, mock_tesseract):
        """测试识别异常处理"""
        mock_tesseract.get_tesseract_version.return_value = "4.1.1"
        mock_tesseract.image_to_data.side_effect = Exception("Tesseract error")

        engine = OCREngine()
        test_image = np.ones((100, 100, 3), dtype=np.uint8) * 255

        with self.assertRaises(OCRRecognitionError):
            engine.recognize(test_image)


if __name__ == '__main__':
    unittest.main()
