import json
import os
from enum import Enum
from typing import List, Dict, Any, Optional, Union, Literal
from dataclasses import dataclass, field, asdict


# 1. 定义枚举几何类
class LayerType(Enum):
    POINT = "point"
    # 改回
    LINE = "line"
    POLYGON = "polygon"
    LABEL = "annotation"  # 注记


# 2. 定义枚举符号类
class SymbolType(Enum):
    SIMPLE = "simple"
    CATEGORICAL = "categorical"
    GRADUATED = "graduated"


# class ScaleRule:
#     def __init__(self, min_zoom: int, max_zoom: int):
#         self.min_zoom = min_zoom
#         self.max_zoom = max_zoom

#     @staticmethod
#     def from_dict(data: Dict[str, int]) -> "ScaleRule":
#         return ScaleRule(min_zoom=data["min_zoom"], max_zoom=data["max_zoom"])

#     def to_dict(self) -> Dict[str, int]:
#         return {"min_zoom": self.min_zoom, "max_zoom": self.max_zoom}


# --- 定义 Polygon 的配置类 ---
@dataclass
class PolygonStyleStop:
    """面图层样式 Stop 对象"""

    value: Optional[str] = None  # 分类的值，如 "内层"

    fill_color: Optional[str] = None
    fill_opacity: Optional[float] = 1.0

    fill_outline_color: Optional[str] = None
    fill_outline_width: Optional[float] = None

    visible: Optional[bool] = True  # "visible" | "unvisible"

    def to_dict(self) -> Dict[str, Any]:
        # 过滤掉 None 值，保持 JSON 干净
        return {k: v for k, v in asdict(self).items() if v is not None}


class VisualPolygon:
    """面图层的visual属性"""

    def to_dict(self) -> Dict[str, Any]:
        raise NotImplementedError

    @staticmethod
    def from_dict(data: Dict[str, Any], renderer: SymbolType) -> "VisualPolygon":
        """从字典/JSON 对象实例化"""
        if renderer == SymbolType.SIMPLE:
            return SimpleVisualPolygon.from_dict(data)
        if renderer == SymbolType.CATEGORICAL:
            return CategoricalVisualPolygon.from_dict(data)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典/JSON 格式"""
        if isinstance(self, SimpleVisualPolygon):
            return self.to_dict()
        if isinstance(self, CategoricalVisualPolygon):
            return self.to_dict()


class SimpleVisualPolygon(VisualPolygon):
    """simple类面图层样式"""

    def __init__(
        self,
        fill_color: str,
        fill_opacity: float = 1.0,
        fill_outline_color: Optional[str] = None,
        fill_outline_width: Optional[float] = None,
        visible: bool = True,
    ):
        self.fill_color = fill_color
        self.fill_opacity = fill_opacity
        self.fill_outline_color = fill_outline_color
        self.fill_outline_width = fill_outline_width
        self.visible = visible

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "SimpleVisualPolygon":
        return SimpleVisualPolygon(
            fill_color=data.get("fill_color"),
            fill_opacity=data.get("fill_opacity", 1.0),
            fill_outline_color=data.get("fill_outline_color"),
            fill_outline_width=data.get("fill_outline_width"),
            visible=data.get("visible", True),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fill_color": self.fill_color,
            "fill_opacity": self.fill_opacity,
            "fill_outline_color": self.fill_outline_color,
            "fill_outline_width": self.fill_outline_width,
            "visible": self.visible,
        }


class CategoricalVisualPolygon(VisualPolygon):
    """categorical类面图层样式"""

    def __init__(
        self,
        by_field: str,
        stops: List[PolygonStyleStop],
        default: Optional[Union[Dict[str, Any], PolygonStyleStop]] = None,
        type: SymbolType = SymbolType.CATEGORICAL,
    ):
        self.type = type
        self.by_field = by_field
        self.stops = stops
        self.default = default

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "CategoricalVisualPolygon":
        # 解析 stops
        raw_stops = data.get("stops", [])
        stops = []
        for s in raw_stops:
            # 这里根据实际 JSON 结构调整，假设 value 可能是 list 也可能是 str
            val = s.get("value")
            if isinstance(val, list):
                val = val[0]  # 取第一个值，或者你可以保留列表逻辑

            stops.append(
                PolygonStyleStop(
                    value=val,
                    fill_color=s.get("fill_color"),
                    fill_opacity=s.get("fill_opacity", 1.0),
                    fill_outline_color=s.get("fill_outline_color"),
                    fill_outline_width=s.get("fill_outline_width"),
                    visible=s.get("visible", True),
                )
            )
        default_val = data.get("default")

        # 如果 default_val 是一个字典，将其转换为 PolygonStyleStop 实例
        if isinstance(default_val, dict):
            default_val = PolygonStyleStop(**default_val)

        return CategoricalVisualPolygon(
            type=data.get("type", SymbolType.CATEGORICAL),
            by_field=data.get("by_field"),
            stops=stops,
            default=default_val,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value if hasattr(self.type, "value") else str(self.type),
            "by_field": self.by_field,
            "stops": [stop.to_dict() for stop in self.stops],
            "default": (
                self.default.to_dict()
                if isinstance(self.default, PolygonStyleStop)
                else self.default
            ),
        }


# --- 定义 Line 的配置类 ---
# ==========================================
# 1. 基础Line数据类
# ==========================================
@dataclass
class LineStyle:
    """基础线样式：对应 simple 模式中的单线\虚线属性"""

    line_color: str = "#000000"
    line_width: float = 1.0
    line_cap: str = "butt"  # round, butt, square
    line_join: str = "miter"  # round, miter, bevel
    line_dasharray: Optional[List[float]] = None  # [4, 2] for dashed

    def to_dict(self) -> Dict[str, Any]:
        # 过滤掉 None 值，保持 JSON 干净
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class CompositeLineStyle:
    """复合线样式：包含 sub_layers，用于双线或复杂符号"""

    sub_layers: List[LineStyle] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        processed_styles = []

        for index, sublayer in enumerate(self.sub_layers):
            # 1. 获取基础样式的字典
            sublayer_dict = sublayer.to_dict()

            # 2. 注入 order 字段 (使用 enumerate 的索引作为 order 值)
            sublayer_dict["order"] = index

            processed_styles.append(sublayer_dict)

        return {"sub_layers": processed_styles}


# ==========================================
# 2. Line视觉配置基类
# ==========================================


class VisualLine:
    """
    线要素视觉配置基类
    负责根据 JSON 结构分发到具体的实现类 (Simple, Graduated, Categorical)
    """

    def to_dict(self) -> Dict[str, Any]:
        raise NotImplementedError

    @staticmethod
    def from_dict(data: Dict[str, Any], renderer_val: SymbolType) -> "VisualLine":
        """工厂方法：根据 type 字段自动实例化子类"""
        if renderer_val == SymbolType.GRADUATED:
            return GraduatedVisualLine.from_dict(data)
        elif renderer_val == SymbolType.CATEGORICAL:
            return CategoricalVisualLine.from_dict(data)
        else:
            # 默认为 simple 模式
            return SimpleVisualLine.from_dict(data)


# ==========================================
# 3. Simple Line 模式实现
# ==========================================


class SimpleVisualLine(VisualLine):
    """Simple类线样式：支持单线、虚线或复合线"""

    def __init__(
        self,
        simple: Optional[LineStyle] = None,
        composite: Optional[CompositeLineStyle] = None,
        visible: Optional[bool] = True,
    ):
        self.simple = simple  # 用于单线
        self.composite = composite  # 用于 sub_layers
        self.visible = visible

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "SimpleVisualLine":
        is_visible = data.get("visible", True)
        # 检查是否存在 sub_layers
        if "sub_layers" in data:
            raw_styles = data.get("sub_layers", [])
            sub_layers = []
            for sublayer in raw_styles:
                sublayer_data = sublayer.copy()
                sublayer_data.pop("order", None)
                sub_layers.append(LineStyle(**sublayer_data))

            return SimpleVisualLine(
                composite=CompositeLineStyle(sub_layers=sub_layers), visible=is_visible
            )
        else:
            # 普通单线或虚线
            # 过滤掉非 LineStyle 的字段
            style_fields = {
                k: v for k, v in data.items() if k in LineStyle.__dataclass_fields__
            }
            return SimpleVisualLine(
                simple=LineStyle(**style_fields), visible=is_visible
            )

    def to_dict(self) -> Dict[str, Any]:
        result = {}

        if self.composite:
            result.update(self.composite.to_dict())
        elif self.simple:
            result.update(self.simple.to_dict())
        if self.visible is not None:
            result["visible"] = self.visible

        return result


# ==========================================
# 4. Graduated Line 模式实现 (分级)
# ==========================================


@dataclass
class GraduatedStop:
    """分级样式的一个区间"""

    min: Optional[float]
    max: Optional[float]
    simple: Optional[LineStyle] = None
    composite: Optional[CompositeLineStyle] = None
    visible: Optional[bool] = True  # "visible" | "unvisible"

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "min": self.min,
            "max": self.max,
        }
        if self.composite:
            result.update(self.composite.to_dict())
        elif self.simple:
            result.update(self.simple.to_dict())
        if self.visible is not None:
            result["visible"] = self.visible
        return result


class GraduatedVisualLine(VisualLine):
    """分级线样式：根据数值区间改变线宽"""

    def __init__(
        self,
        type: SymbolType,
        by_field: str,
        stops: List[GraduatedStop],
        default: Union[LineStyle, CompositeLineStyle],
    ):
        self.type = type
        self.by_field = by_field
        self.stops = stops
        self.default = default

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "GraduatedVisualLine":
        raw_stops = data.get("stops", [])
        # 解析 stops
        stops = []
        for s in raw_stops:
            min=s.get("min")
            max=s.get("max")
            is_visible=s.get("visible", True)

            # 判断该分类是简单线还是复合线
            if "sub_layers" in s:
                sub_layers = []
                for sublayer in s.get("sub_layers", []):
                    # 复制数据以免修改原始引用
                    sublayer_data = sublayer.copy()
                    # 剔除 order 字段，因为 LineStyle 类定义中没有它
                    sublayer_data.pop("order", None)
                    sub_layers.append(LineStyle(**sublayer_data))

                stops.append(
                    GraduatedStop(
                        min=min,
                        max=max,
                        composite=CompositeLineStyle(sub_layers=sub_layers),
                        visible=is_visible,
                    )
                )
            else:
                # 提取 LineStyle 字段
                style_fields = {
                    k: v for k, v in s.items() if k in LineStyle.__dataclass_fields__
                }
                stops.append(
                    GraduatedStop(
                        min=min,max=max, simple=LineStyle(**style_fields), visible=is_visible
                    )
                )

        # 解析 default
        raw_default = data.get("default", {})
        default_obj = None
        if "sub_layers" in raw_default:
            sub_layers = []
            for sublayer in raw_default.get("sub_layers", []):
                # 剔除 order 字段
                sublayer_data = sublayer.copy()
                sublayer_data.pop("order", None)
                sub_layers.append(LineStyle(**sublayer_data))

            default_obj = CompositeLineStyle(sub_layers=sub_layers)
        else:
            default_obj = LineStyle(**raw_default)

        return GraduatedVisualLine(
            type=data.get("type"),
            by_field=data.get("by_field"),
            stops=stops,
            default=default_obj,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value if hasattr(self.type, "value") else str(self.type),
            "by_field": self.by_field,
            "stops": [s.to_dict() for s in self.stops],
            "default": (
                self.default.to_dict()
                if hasattr(self.default, "to_dict")
                else self.default
            ),
        }


# ==========================================
# 5. Categorical Line 模式实现 (分类)
# ==========================================


@dataclass
class CategoricalStop:
    """分类样式的一个条目"""

    value: List[str]  # 例如 ["420901", "430200"]
    simple: Optional[LineStyle] = None
    composite: Optional[CompositeLineStyle] = None
    visible: Optional[bool] = True  # "visible" | "unvisible"

    def to_dict(self) -> Dict[str, Any]:
        result = {"value": self.value}
        if self.composite:
            result.update(self.composite.to_dict())
        elif self.simple:
            result.update(self.simple.to_dict())
        if self.visible is not None:
            result["visible"] = self.visible
        return result


class CategoricalVisualLine(VisualLine):
    """分类线样式"""

    def __init__(
        self,
        type: SymbolType,
        by_field: str,
        stops: List[CategoricalStop],
        default: Union[LineStyle, CompositeLineStyle],
    ):
        self.type = type
        self.by_field = by_field
        self.stops = stops
        self.default = default

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "CategoricalVisualLine":
        raw_stops = data.get("stops", [])
        stops = []

        for s in raw_stops:
            val = s.get("value")
            is_visible = s.get("visible", True)
            if not isinstance(val, list):
                val = [val]  # 确保 value 是列表

            # 判断该分类是简单线还是复合线
            if "sub_layers" in s:
                sub_layers = []
                for sublayer in s.get("sub_layers", []):
                    # 复制数据以免修改原始引用
                    sublayer_data = sublayer.copy()
                    # 剔除 order 字段，因为 LineStyle 类定义中没有它
                    sublayer_data.pop("order", None)
                    sub_layers.append(LineStyle(**sublayer_data))

                stops.append(
                    CategoricalStop(
                        value=val,
                        composite=CompositeLineStyle(sub_layers=sub_layers),
                        visible=is_visible,
                    )
                )
            else:
                # 提取 LineStyle 字段
                style_fields = {
                    k: v for k, v in s.items() if k in LineStyle.__dataclass_fields__
                }
                stops.append(
                    CategoricalStop(
                        value=val, simple=LineStyle(**style_fields), visible=is_visible
                    )
                )

        # 解析 default
        raw_default = data.get("default", {})
        default_obj = None
        if "sub_layers" in raw_default:
            sub_layers = []
            for sublayer in raw_default.get("sub_layers", []):
                # 剔除 order 字段
                sublayer_data = sublayer.copy()
                sublayer_data.pop("order", None)
                sub_layers.append(LineStyle(**sublayer_data))

            default_obj = CompositeLineStyle(sub_layers=sub_layers)
        else:
            default_obj = LineStyle(**raw_default)

        return CategoricalVisualLine(
            type=data.get("type"),
            by_field=data.get("by_field"),
            stops=stops,
            default=default_obj,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value if hasattr(self.type, "value") else str(self.type),
            "by_field": self.by_field,
            "stops": [s.to_dict() for s in self.stops],
            "default": (
                self.default.to_dict()
                if hasattr(self.default, "to_dict")
                else self.default
            ),
        }


# --- 定义 Point 的配置类 ---
# ==========================================
# VisualPoint (点要素)
# ==========================================


@dataclass
class PointStyle:
    """点样式：对应 simple 模式下的图标属性"""

    icon_image: str = ""  # 符号库 key
    icon_size: float = 1.0  # 缩放比例
    icon_color: str = "#000000"
    icon_opacity: float = 1.0
    visible: bool = True  # "visible" | "unvisible"

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class PointStop:
    """分类点样式的一个条目"""

    value: List[str]
    style: PointStyle

    def to_dict(self) -> Dict[str, Any]:
        result = {"value": self.value}
        result.update(self.style.to_dict())
        return result


class VisualPoint:
    """
    点要素视觉配置
    支持 simple 和 categorical 模式
    """

    def __init__(
        self,
        type: SymbolType = SymbolType.SIMPLE,
        by_field: Optional[str] = None,
        simple: Optional[PointStyle] = None,  # simple 模式用
        stops: Optional[List[PointStop]] = None,  # categorical 模式用
        default: Optional[PointStyle] = None,  # categorical 模式默认值
    ):
        self.type = type
        self.by_field = by_field
        self.simple = simple
        self.stops = stops if stops is not None else []
        self.default = default

    @staticmethod
    def from_dict(data: Dict[str, Any], renderer_val: SymbolType) -> "VisualPoint":
        if renderer_val == SymbolType.CATEGORICAL:
            # --- 解析 Categorical ---
            raw_stops = data.get("stops", [])
            stops = []
            for s in raw_stops:
                val = s.get("value")
                if not isinstance(val, list):
                    val = [val]

                # 提取 PointStyle 字段
                style_fields = {
                    k: v for k, v in s.items() if k in PointStyle.__dataclass_fields__
                }
                stops.append(PointStop(value=val, style=PointStyle(**style_fields)))

            # 解析 default
            default_fields = {
                k: v
                for k, v in data.get("default", {}).items()
                if k in PointStyle.__dataclass_fields__
            }
            default_style = PointStyle(**default_fields) if default_fields else None

            return VisualPoint(
                type=SymbolType.CATEGORICAL,
                by_field=data.get("by_field"),
                stops=stops,
                default=default_style,
            )
        else:
            # --- 解析 Simple ---
            style_fields = {
                k: v for k, v in data.items() if k in PointStyle.__dataclass_fields__
            }
            return VisualPoint(
                type=SymbolType.SIMPLE, simple=PointStyle(**style_fields)
            )

    def to_dict(self) -> Dict[str, Any]:
        renderer = self.type.value if hasattr(self.type, "value") else str(self.type)
        if renderer == SymbolType.CATEGORICAL.value:
            return {
                "type": (
                    self.type.value if hasattr(self.type, "value") else str(self.type)
                ),
                "by_field": self.by_field,
                "stops": [s.to_dict() for s in self.stops],
                "default": self.default.to_dict() if self.default else {},
            }
        else:
            return self.simple.to_dict() if self.simple else {}


# --- 定义 Label 的配置类 ---
# ==========================================
# VisualLabel (注记/文本)
# ==========================================


@dataclass
class LabelStyle:
    """注记样式：对应 simple 模式下的文本属性"""

    text_field: str = ""
    text_font: List[str] = field(default_factory=lambda: ["SimHei", "NotoSansCJK-Bold"])
    text_size: float = 9.0
    text_color: str = "#000000"
    text_halo_color: str = None
    text_halo_width: float = None
    text_anchor: str = "center"
    text_placement: str = "point"
    text_offset: Optional[List[float]] = None  # [x, y]
    visible: bool = True  # "visible" | "unvisible"

    def to_dict(self) -> Dict[str, Any]:
        # 过滤掉 None 值
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class LabelStop:
    """分类注记样式的一个条目"""

    value: List[str]
    # 分类注记通常只覆盖部分属性（如大小、颜色），其他继承 default
    # 所以这里直接存一个字典或者部分填充的 LabelStyle
    style_overrides: LabelStyle

    def to_dict(self) -> Dict[str, Any]:
        result = {"value": self.value}
        result.update(self.style_overrides.to_dict())
        return result


class VisualLabel:
    """
    注记/文本视觉配置
    支持 simple 和 categorical 模式
    """

    def __init__(
        self,
        type: SymbolType = SymbolType.SIMPLE,
        by_field: Optional[str] = None,
        simple: Optional[LabelStyle] = None,
        stops: Optional[List[LabelStop]] = None,
        default: Optional[LabelStyle] = None,
    ):
        self.type = type
        self.by_field = by_field
        self.simple = simple
        self.stops = stops if stops is not None else []
        self.default = default

    @staticmethod
    def from_dict(data: Dict[str, Any], renderer_val: SymbolType) -> "VisualLabel":
        if renderer_val == SymbolType.CATEGORICAL:
            # --- 解析 Categorical ---
            # 改回
            raw_stops = data.get("stops", [])
            stops = []
            for s in raw_stops:
                val = s.get("value")
                if not isinstance(val, list):
                    val = [val]

                # 改回
                # 提取除 value 以外的所有字段作为 overrides
                overrides = {k: v for k, v in s.items() if k != "value"}
                stops.append(
                    LabelStop(value=val, style_overrides=LabelStyle(**overrides))
                )

            # 解析 default
            default_fields = {
                k: v
                for k, v in data.get("default", {}).items()
                if k in LabelStyle.__dataclass_fields__
            }
            default_style = LabelStyle(**default_fields) if default_fields else None

            return VisualLabel(
                type=SymbolType.CATEGORICAL,
                # 改回
                by_field=data.get("by_field"),
                stops=stops,
                default=default_style,
            )
        else:
            # --- 解析 Simple ---
            style_fields = {
                k: v for k, v in data.items() if k in LabelStyle.__dataclass_fields__
            }
            return VisualLabel(
                type=SymbolType.SIMPLE, simple=LabelStyle(**style_fields)
            )

    def to_dict(self) -> Dict[str, Any]:
        renderer = self.type.value if hasattr(self.type, "value") else str(self.type)
        if renderer == SymbolType.CATEGORICAL.value:
            return {
                "type": (
                    self.type.value if hasattr(self.type, "value") else str(self.type)
                ),
                "by_field": self.by_field,
                "stops": [s.to_dict() for s in self.stops],
                "default": self.default.to_dict() if self.default else {},
            }
        else:
            return self.simple.to_dict() if self.simple else {}


class Layer:
    def __init__(
        self,
        layer_id: str,
        z_index: int,
        type: LayerType,
        concept_ref: str,
        data_ref: str,
        source_ref: int,
        # scale_rule: ScaleRule,
        description: str,
        renderer: SymbolType,
        visual: Dict[str, Any],
        visible: Optional[bool] = True,
    ):
        # --- 标识信息 ---
        # layer_id: 图层的唯一标识符 (如 "city_fill", "road_line")
        self.layer_id = layer_id

        # --- 叠加顺序 ---
        # z_index: 绘制顺序索引。数值越大，图层越靠上 (覆盖在底层之上)
        self.z_index = z_index

        # --- 几何类型 ---
        # type: 枚举类型。label, point, line, polygon
        self.type = type

        # --- 制图概念引用 ---
        # concept_ref: 该图层的引用名称 (如 "c_admin_polygon")
        self.concept_ref = concept_ref

        # --- 数据文件引用 ---
        # data_ref: 实际数据文件的路径或名称 (如 "湖北省_行政区划_市.shp")
        self.data_ref = data_ref

        # --- 数据源索引 ---
        # source_ref: 指向外部数据源列表的索引位置 (通常为 0)
        self.source_ref = source_ref

        # --- 显示缩放范围 ---
        # scale_rule: ScaleRule 对象，控制该图层在何时显示/隐藏
        # self.scale_rule = scale_rule

        # --- 图层设计意图 ---
        # description: 图层的说明文本，包含制图意图和设计说明
        self.description = description

        # --- 渲染器 ---
        # renderer：符号样式
        self.renderer = renderer  # simple, categorical, graduated

        # --- 视觉样式 ---
        # visual: 样式配置字典。根据 type 的不同，结构差异巨大。
        self.visual = visual  # 根据 type 的不同，结构差异很大

        # --- 图层可见性 ---
        # visible: 控制图层是否可见 (True/False)
        self.visible = visible

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "Layer":
        type_val = LayerType(data["type"])
        renderer_val = SymbolType(data.get("renderer", "simple"))
        # scale_rule_obj = ScaleRule.from_dict(data["scale_rule"])
        # 根据 layer 类型处理 visual 字段的差异
        visual_data = data.get("visual", {})

        # --- 根据 type 动态解析 visual ---
        parsed_visual: Union[
            VisualLabel,
            VisualPoint,
            VisualLine,
            VisualPolygon,
            Dict[str, Any],
        ] = {}

        if type_val == LayerType.LABEL:
            parsed_visual = VisualLabel.from_dict(visual_data, renderer_val)
        elif type_val == LayerType.POINT:
            parsed_visual = VisualPoint.from_dict(visual_data, renderer_val)
        elif type_val == LayerType.LINE:
            parsed_visual = VisualLine.from_dict(visual_data, renderer_val)
        elif type_val == LayerType.POLYGON:
            parsed_visual = VisualPolygon.from_dict(visual_data, renderer_val)
        else:
            # 其他未知类型：保留为字典
            parsed_visual = visual_data

        return Layer(
            layer_id=data["layer_id"],
            z_index=data["z_index"],
            type=type_val,
            concept_ref=data["concept_ref"],
            data_ref=data["data_ref"],
            source_ref=data["source_ref"],
            # scale_rule=scale_rule_obj,
            description=data["description"],
            renderer=renderer_val,
            visual=parsed_visual,
            visible=data.get("visible", True),
        )

    def to_dict(self) -> Dict[str, Any]:
        visual_dict: Dict[str, Any] = {}

        if isinstance(self.visual, VisualLabel):
            visual_dict = self.visual.to_dict()
        elif isinstance(self.visual, VisualPoint):
            visual_dict = self.visual.to_dict()
        elif isinstance(self.visual, VisualLine):
            visual_dict = self.visual.to_dict()
        elif isinstance(self.visual, VisualPolygon):
            visual_dict = self.visual.to_dict()
        elif isinstance(self.visual, dict):
            visual_dict = self.visual

        return {
            "layer_id": self.layer_id,
            "z_index": self.z_index,
            "type": self.type.value if hasattr(self.type, "value") else str(self.type),
            "concept_ref": self.concept_ref,
            "data_ref": self.data_ref,
            "source_ref": self.source_ref,
            # "scale_rule": self.scale_rule.to_dict(),
            "description": self.description,
            "renderer": (
                self.renderer.value
                if hasattr(self.renderer, "value")
                else str(self.renderer)
            ),
            "visual": visual_dict,
            "visible": self.visible
        }


class DataFrame:
    def __init__(self, spatial_reference: str, extent: List[float]):
        self.spatial_reference = spatial_reference
        self.extent = extent

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "DataFrame":
        return DataFrame(
            spatial_reference=data["spatial_reference"], extent=data["extent"]
        )

    def to_dict(self) -> Dict[str, Any]:
        return {"spatial_reference": self.spatial_reference, "extent": self.extent}


class LayoutElements:
    def __init__(
        self,
        title: Dict[str, Any],
        legend: Dict[str, Any],
        north_arrow: Dict[str, Any],
        scale_bar: Dict[str, Any],
        frame: Dict[str, Any],
    ):
        self.title = title
        self.legend = legend
        self.north_arrow = north_arrow
        self.scale_bar = scale_bar
        self.frame = frame

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "LayoutElements":
        return LayoutElements(
            title=data["title"],
            legend=data["legend"],
            north_arrow=data["north_arrow"],
            scale_bar=data["scale_bar"],
            frame=data["frame"],
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "legend": self.legend,
            "north_arrow": self.north_arrow,
            "scale_bar": self.scale_bar,
            "frame": self.frame,
        }


class CartoMap:
    """
    主地图类。
    封装了整个制图方案的所有信息，包括元数据、数据范围、图层列表和整饰要素。
    """

    def __init__(
        self,
        carto_style_meta: str,
        name: str,
        visual_units: str,
        data_frame: DataFrame,
        sources: List[str],
        layers: List[Layer],
        layout_elements: LayoutElements,
    ):
        # --- 元数据版本 ---
        # carto_style_meta: 该样式文件的版本号 (如 "1.0")
        self.carto_style_meta = carto_style_meta

        # --- 地图名称 ---
        # name: 地图的逻辑名称 (如 "hubei_admin_map")
        self.name = name

        # --- 视觉单位 ---
        # visual_units: 测量单位 (如 "px" 像素)
        self.visual_units = visual_units

        # --- 数据范围 ---
        # data_frame: DataFrame 对象，定义了地图的地理坐标范围
        self.data_frame = data_frame

        # --- 数据源 ---
        # sources: 数据源文件列表 (如 ["data1.json", "data2.json"])
        self.sources = sources

        # --- 图层集合 ---
        # layers: Layer 对象的列表，按 z_index 顺序排列
        self.layers = layers

        # --- 整饰要素 ---
        # layout_elements: LayoutElements 对象，包含地图周边的辅助元素
        self.layout_elements = layout_elements

    @staticmethod
    def from_json(json_str: str) -> "CartoMap":
        """从 JSON 字符串创建对象"""
        data = json.loads(json_str)

        data_frame = DataFrame.from_dict(data["data_frame"])
        layers = [Layer.from_dict(layer_data) for layer_data in data["layers"]]
        layout_elements = LayoutElements.from_dict(data["layout_elements"])

        return CartoMap(
            carto_style_meta=data["carto_style_meta"],
            name=data["name"],
            visual_units=data["visual_units"],
            data_frame=data_frame,
            sources=data["sources"],
            layers=layers,
            layout_elements=layout_elements,
        )

    @staticmethod
    def from_file(file_path: str) -> "CartoMap":
        """
        读取绝对路径的 JSON 文件

        Args:
            file_path (str): JSON 文件的绝对路径

        Returns:
            CartoMap: 解析后的地图对象

        Raises:
            FileNotFoundError: 如果文件不存在
            json.JSONDecodeError: 如果文件内容不是有效的 JSON
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"未找到文件: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            return CartoMap.from_json(content)

    def to_json(self, indent: int = 2) -> str:
        """将对象转换为 JSON 字符串"""
        data = {
            "carto_style_meta": self.carto_style_meta,
            "name": self.name,
            "visual_units": self.visual_units,
            "data_frame": self.data_frame.to_dict(),
            "sources": self.sources,
            "layers": [layer.to_dict() for layer in self.layers],
            "layout_elements": self.layout_elements.to_dict(),
        }
        return json.dumps(data, ensure_ascii=False, indent=indent)

    def save_to_file(self, file_path: str):
        """
        将对象保存到指定的绝对路径文件

        Args:
            file_path (str): 保存文件的绝对路径
        """
        json_str = self.to_json()
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(json_str)


# --- 使用示例 ---
if __name__ == "__main__":
    # 1. 读取绝对路径的文件 (请将路径替换为你实际的 cart.txt 路径)
    # 例如: absolute_path = "C:/data/cart.txt" (Windows) 或 "/home/user/cart.txt" (Linux/Mac)

    try:
        # 在这里输入你的绝对路径
        absolute_path = (
            "D:/smart_designer/Smart_map_designer/Designer/carto_map/carto_style.json"
        )

        map_obj = CartoMap.from_file(absolute_path)
        print(f"成功加载地图: {map_obj.name}")
        print(f"图层数量: {len(map_obj.layers)}")

        # 2. 保存文件 (演示保存功能)
        map_obj.save_to_file(
            "D:/smart_designer/Smart_map_designer/Designer/carto_map/carto_style_终2.json"
        )

    except Exception as e:
        print(f"操作失败: {e}")
