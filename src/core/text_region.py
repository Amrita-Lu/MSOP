"""
文本区域数据结构模块
定义OCR识别结果的数据结构和相关操作
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum
import json


class TextRegionType(Enum):
    """文本区域类型"""
    UNKNOWN = "unknown"
    TITLE = "title"           # 标题
    LABEL = "label"           # 标签
    VALUE = "value"           # 数值
    UNIT = "unit"             # 单位
    PARAMETER = "parameter"   # 参数
    NOTE = "note"             # 注释
    DIMENSION = "dimension"   # 尺寸标注


@dataclass
class BoundingBox:
    """
    边界框数据结构
    表示文本在图像中的位置
    """
    x: int                    # 左上角x坐标
    y: int                    # 左上角y坐标
    width: int                # 宽度
    height: int               # 高度
    
    @property
    def left(self) -> int:
        """左边界"""
        return self.x
    
    @property
    def top(self) -> int:
        """上边界"""
        return self.y
    
    @property
    def right(self) -> int:
        """右边界"""
        return self.x + self.width
    
    @property
    def bottom(self) -> int:
        """下边界"""
        return self.y + self.height
    
    @property
    def center(self) -> Tuple[int, int]:
        """中心点坐标"""
        return (self.x + self.width // 2, self.y + self.height // 2)
    
    @property
    def area(self) -> int:
        """区域面积"""
        return self.width * self.height
    
    def to_tuple(self) -> Tuple[int, int, int, int]:
        """转换为元组 (x, y, width, height)"""
        return (self.x, self.y, self.width, self.height)
    
    def to_corners(self) -> Tuple[Tuple[int, int], Tuple[int, int], Tuple[int, int], Tuple[int, int]]:
        """转换为四个角点坐标 (左上, 右上, 右下, 左下)"""
        return (
            (self.x, self.y),                    # 左上
            (self.x + self.width, self.y),       # 右上
            (self.x + self.width, self.y + self.height),  # 右下
            (self.x, self.y + self.height)       # 左下
        )
    
    def contains_point(self, x: int, y: int) -> bool:
        """检查点是否在边界框内"""
        return self.left <= x <= self.right and self.top <= y <= self.bottom
    
    def intersects(self, other: 'BoundingBox') -> bool:
        """检查是否与另一个边界框相交"""
        return not (
            self.right < other.left or
            self.left > other.right or
            self.bottom < other.top or
            self.top > other.bottom
        )
    
    def intersection_area(self, other: 'BoundingBox') -> int:
        """计算与另一个边界框的交集面积"""
        if not self.intersects(other):
            return 0
        
        left = max(self.left, other.left)
        right = min(self.right, other.right)
        top = max(self.top, other.top)
        bottom = min(self.bottom, other.bottom)
        
        return max(0, right - left) * max(0, bottom - top)
    
    def iou(self, other: 'BoundingBox') -> float:
        """计算IoU (Intersection over Union)"""
        intersection = self.intersection_area(other)
        union = self.area + other.area - intersection
        return intersection / union if union > 0 else 0.0
    
    def expand(self, padding: int) -> 'BoundingBox':
        """扩展边界框"""
        return BoundingBox(
            x=max(0, self.x - padding),
            y=max(0, self.y - padding),
            width=self.width + 2 * padding,
            height=self.height + 2 * padding
        )
    
    def to_dict(self) -> Dict[str, int]:
        """转换为字典"""
        return {
            'x': self.x,
            'y': self.y,
            'width': self.width,
            'height': self.height
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> 'BoundingBox':
        """从字典创建"""
        return cls(
            x=data.get('x', 0),
            y=data.get('y', 0),
            width=data.get('width', 0),
            height=data.get('height', 0)
        )
    
    @classmethod
    def from_xyxy(cls, x1: int, y1: int, x2: int, y2: int) -> 'BoundingBox':
        """从左上角和右下角坐标创建"""
        return cls(
            x=min(x1, x2),
            y=min(y1, y2),
            width=abs(x2 - x1),
            height=abs(y2 - y1)
        )


@dataclass
class TextRegion:
    """
    文本区域数据结构
    表示OCR识别出的单个文本区域
    """
    text: str                                 # 识别文本
    bbox: BoundingBox                         # 边界框
    confidence: float = 0.0                   # 置信度 (0-100)
    region_type: TextRegionType = field(default=TextRegionType.UNKNOWN)
    language: str = "unknown"                 # 语言 (zh, en, mixed)
    line_number: int = 0                      # 行号
    block_number: int = 0                     # 块号
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """初始化后处理"""
        # 确保置信度在有效范围内
        self.confidence = max(0.0, min(100.0, self.confidence))
    
    @property
    def is_chinese(self) -> bool:
        """判断是否包含中文"""
        for char in self.text:
            if '\u4e00' <= char <= '\u9fff':
                return True
        return False
    
    @property
    def is_english(self) -> bool:
        """判断是否只包含英文"""
        return all(ord(c) < 128 or c.isspace() for c in self.text)
    
    @property
    def text_length(self) -> int:
        """文本长度"""
        return len(self.text)
    
    @property
    def is_high_confidence(self) -> bool:
        """判断是否高置信度"""
        return self.confidence >= 80.0
    
    @property
    def is_medium_confidence(self) -> bool:
        """判断中等置信度"""
        return 60.0 <= self.confidence < 80.0
    
    @property
    def is_low_confidence(self) -> bool:
        """判断是否低置信度"""
        return self.confidence < 60.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'text': self.text,
            'bbox': self.bbox.to_dict(),
            'confidence': self.confidence,
            'region_type': self.region_type.value,
            'language': self.language,
            'line_number': self.line_number,
            'block_number': self.block_number,
            'metadata': self.metadata
        }
    
    def to_json(self, indent: Optional[int] = None) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TextRegion':
        """从字典创建"""
        return cls(
            text=data.get('text', ''),
            bbox=BoundingBox.from_dict(data.get('bbox', {})),
            confidence=data.get('confidence', 0.0),
            region_type=TextRegionType(data.get('region_type', 'unknown')),
            language=data.get('language', 'unknown'),
            line_number=data.get('line_number', 0),
            block_number=data.get('block_number', 0),
            metadata=data.get('metadata', {})
        )
    
    @classmethod
    def from_tesseract_data(
        cls,
        text: str,
        x: int,
        y: int,
        width: int,
        height: int,
        confidence: float,
        line_num: int = 0,
        block_num: int = 0
    ) -> 'TextRegion':
        """从Tesseract数据创建"""
        # 检测语言
        language = 'en'
        has_chinese = False
        has_english = False
        
        for char in text:
            if '\u4e00' <= char <= '\u9fff':
                has_chinese = True
            elif char.isalpha() and ord(char) < 128:
                has_english = True
        
        if has_chinese and has_english:
            language = 'mixed'
        elif has_chinese:
            language = 'zh'
        
        return cls(
            text=text,
            bbox=BoundingBox(x=x, y=y, width=width, height=height),
            confidence=confidence,
            language=language,
            line_number=line_num,
            block_number=block_num
        )


@dataclass
class OCRResult:
    """
    OCR识别结果数据结构
    包含多个文本区域的完整识别结果
    """
    text_regions: List[TextRegion] = field(default_factory=list)
    image_width: int = 0
    image_height: int = 0
    processing_time: float = 0.0          # 处理时间(秒)
    language: str = "auto"                # 识别的语言
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def full_text(self) -> str:
        """获取完整文本（按行排序）"""
        sorted_regions = sorted(self.text_regions, key=lambda r: (r.block_number, r.line_number, r.bbox.y))
        return '\n'.join(region.text for region in sorted_regions)
    
    @property
    def region_count(self) -> int:
        """文本区域数量"""
        return len(self.text_regions)
    
    @property
    def average_confidence(self) -> float:
        """平均置信度"""
        if not self.text_regions:
            return 0.0
        return sum(r.confidence for r in self.text_regions) / len(self.text_regions)
    
    @property
    def high_confidence_regions(self) -> List[TextRegion]:
        """获取高置信度区域"""
        return [r for r in self.text_regions if r.is_high_confidence]
    
    @property
    def low_confidence_regions(self) -> List[TextRegion]:
        """获取低置信度区域"""
        return [r for r in self.text_regions if r.is_low_confidence]
    
    def get_regions_by_type(self, region_type: TextRegionType) -> List[TextRegion]:
        """按类型获取文本区域"""
        return [r for r in self.text_regions if r.region_type == region_type]
    
    def get_regions_in_area(
        self,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> List[TextRegion]:
        """获取指定区域内的文本"""
        search_box = BoundingBox(x=x, y=y, width=width, height=height)
        return [r for r in self.text_regions if r.bbox.intersects(search_box)]
    
    def get_regions_by_confidence(self, min_confidence: float = 0.0, max_confidence: float = 100.0) -> List[TextRegion]:
        """按置信度范围获取文本区域"""
        return [
            r for r in self.text_regions
            if min_confidence <= r.confidence <= max_confidence
        ]
    
    def add_region(self, region: TextRegion) -> None:
        """添加文本区域"""
        self.text_regions.append(region)
    
    def merge_results(self, other: 'OCRResult') -> 'OCRResult':
        """合并另一个OCR结果"""
        merged = OCRResult(
            text_regions=self.text_regions + other.text_regions,
            image_width=max(self.image_width, other.image_width),
            image_height=max(self.image_height, other.image_height),
            processing_time=self.processing_time + other.processing_time,
            language=self.language if self.language == other.language else 'mixed'
        )
        return merged
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'text_regions': [r.to_dict() for r in self.text_regions],
            'image_width': self.image_width,
            'image_height': self.image_height,
            'processing_time': self.processing_time,
            'language': self.language,
            'metadata': self.metadata,
            'full_text': self.full_text,
            'region_count': self.region_count,
            'average_confidence': self.average_confidence
        }
    
    def to_json(self, indent: Optional[int] = None) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OCRResult':
        """从字典创建"""
        result = cls(
            text_regions=[TextRegion.from_dict(r) for r in data.get('text_regions', [])],
            image_width=data.get('image_width', 0),
            image_height=data.get('image_height', 0),
            processing_time=data.get('processing_time', 0.0),
            language=data.get('language', 'auto'),
            metadata=data.get('metadata', {})
        )
        return result
    
    @classmethod
    def from_json(cls, json_str: str) -> 'OCRResult':
        """从JSON字符串创建"""
        return cls.from_dict(json.loads(json_str))


class RegionFilter:
    """文本区域过滤器"""
    
    @staticmethod
    def filter_by_confidence(regions: List[TextRegion], min_confidence: float = 60.0) -> List[TextRegion]:
        """按置信度过滤"""
        return [r for r in regions if r.confidence >= min_confidence]
    
    @staticmethod
    def filter_by_size(
        regions: List[TextRegion],
        min_width: Optional[int] = None,
        max_width: Optional[int] = None,
        min_height: Optional[int] = None,
        max_height: Optional[int] = None
    ) -> List[TextRegion]:
        """按尺寸过滤"""
        filtered = regions
        if min_width is not None:
            filtered = [r for r in filtered if r.bbox.width >= min_width]
        if max_width is not None:
            filtered = [r for r in filtered if r.bbox.width <= max_width]
        if min_height is not None:
            filtered = [r for r in filtered if r.bbox.height >= min_height]
        if max_height is not None:
            filtered = [r for r in filtered if r.bbox.height <= max_height]
        return filtered
    
    @staticmethod
    def filter_by_text_length(regions: List[TextRegion], min_length: int = 1, max_length: Optional[int] = None) -> List[TextRegion]:
        """按文本长度过滤"""
        filtered = [r for r in regions if len(r.text) >= min_length]
        if max_length is not None:
            filtered = [r for r in filtered if len(r.text) <= max_length]
        return filtered
    
    @staticmethod
    def filter_by_region_type(regions: List[TextRegion], region_types: List[TextRegionType]) -> List[TextRegion]:
        """按区域类型过滤"""
        return [r for r in regions if r.region_type in region_types]
    
    @staticmethod
    def remove_duplicates(regions: List[TextRegion], iou_threshold: float = 0.8) -> List[TextRegion]:
        """去除重复区域（基于IoU）"""
        if not regions:
            return []
        
        # 按置信度排序
        sorted_regions = sorted(regions, key=lambda r: r.confidence, reverse=True)
        unique_regions = []
        
        for region in sorted_regions:
            is_duplicate = False
            for unique in unique_regions:
                if region.bbox.iou(unique.bbox) >= iou_threshold:
                    is_duplicate = True
                    break
            if not is_duplicate:
                unique_regions.append(region)
        
        return unique_regions
    
    @staticmethod
    def sort_by_position(
        regions: List[TextRegion],
        primary: str = 'y',
        secondary: str = 'x'
    ) -> List[TextRegion]:
        """按位置排序"""
        def sort_key(r: TextRegion):
            if primary == 'y':
                return (r.bbox.y, r.bbox.x)
            else:
                return (r.bbox.x, r.bbox.y)
        
        return sorted(regions, key=sort_key)
