import json
from typing import Dict, Any

# 这里要导入一些carto_map的结构解析模板
from Adapter.carto_map import CartoMap, DataFrame, Layer, LayerType, SymbolType, LayoutElements, VisualPolygon, VisualLine, VisualPoint, VisualLabel

class CartoStyleConverter:
    """
    负责将 C# 导出的对齐 JSON 转换成目标 CartoMap 结构。
    核心职责：展平树状结构，并委托给各对象的 from_dict 完成实例化。
    """
    def __init__(self, csharp_json_path: str):
        self.csharp_json_path = csharp_json_path
        self.raw_data = self._load_json()

    def _load_json(self) -> Dict[str, Any]:
        with open(self.csharp_json_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def convert_to_carto_map(self) -> CartoMap:
        """主入口：执行完整转换并返回 CartoMap 对象"""
        # 展平所有图层，初始 z_index 为 1000
        layers = self._flatten_layers(self.raw_data.get("Layers", []), 1000)
        
        return CartoMap(
            carto_style_meta="1.0",
            name=self.raw_data.get("MapName", "Imported_Map"),
            visual_units="pt",
            data_frame=DataFrame(spatial_reference=self.raw_data.get("SpatialReference", "EPSG:4326"), extent=[]),
            sources=[],
            layers=layers,
            layout_elements=LayoutElements({}, {}, {}, {}, {})
        )

    def _flatten_layers(self, raw_layers: list[Dict[str, Any]], start_z_index: int) -> list[Layer]:
        """递归展平所有图层，跳过 GroupLayer"""
        flat_layers = []
        current_z = start_z_index

        for raw_layer in raw_layers:
            # 1. 直接获取明确的图层类型和名称
            layer_type = raw_layer.get("type", "")
            layer_name = raw_layer.get("name", "Unknown")
            
            # 拼接层级路径（非常有用的上下文）
            
            # 2. 如果明确是 GroupLayer，递归钻进去！
            if layer_type == "GroupLayer":
                sub_layers = self._flatten_layers(
                    raw_layers=raw_layer.get("children", []), 
                    start_z_index=current_z,
                )
                flat_layers.extend(sub_layers)
                current_z -= len(sub_layers)
                continue
            
            layer_obj = self._parse_single_layer(raw_layer, current_z)
            if layer_obj:
                flat_layers.append(layer_obj)
                current_z -= 1

        return flat_layers

    def _parse_single_layer(self, raw_layer: Dict[str, Any], z_index: int) -> Layer:
        """组装单个图层：完全委托给 DTO 的 from_dict"""
        raw_geometry_type = raw_layer.get("geometry_type") or raw_layer.get("Type", "polygon")
        raw_renderer = raw_layer.get("renderer") or raw_layer.get("Renderer", {})

        # 1. 获取基础枚举类型
        layer_type = self._map_layer_type(raw_geometry_type)
        if layer_type == "polyline":  # 兼容 C# 中的 Polyline 类型
            layer_type = LayerType.LINE
        symbol_type = self._map_symbol_type(raw_renderer.get("types") or raw_renderer.get("Type", "Simple"))
        
        # 2. 路由到具体的 Visual 对象，直接调用 from_dict！
        # 因为 C# 已经把字段名对齐，这里一行代码搞定解析！
        visual_data = None
        if layer_type == LayerType.POLYGON:
            visual_data = VisualPolygon.from_dict(raw_renderer, symbol_type)
        elif layer_type == LayerType.LINE:
            visual_data = VisualLine.from_dict(raw_renderer, symbol_type)
        elif layer_type == LayerType.POINT:
            visual_data = VisualPoint.from_dict(raw_renderer, symbol_type)
        elif layer_type == LayerType.LABEL:
            visual_data = VisualLabel.from_dict(raw_renderer, symbol_type)

        # 3. 返回完整的 Layer 对象
        return Layer(
            layer_id=raw_layer.get("name", f"layer_{z_index}"),
            z_index=z_index,
            type=layer_type,
            concept_ref="auto_mapped",
            data_ref="",
            source_ref=0,
            description=raw_layer.get("description", ""),
            renderer=symbol_type,
            visual=visual_data,
            visible=raw_layer.get("visible", True)
        )

    def _map_layer_type(self, layer_type_str: str) -> LayerType:
        """将 C# 中的图层类型字符串映射到 CartoMap 的 LayerType 枚举"""
        mapping = {
            "polygon": LayerType.POLYGON,
            "polyline": LayerType.LINE,
            "line": LayerType.LINE,
            "point": LayerType.POINT,
            "Annotation": LayerType.LABEL,
            "annotation": LayerType.LABEL
        }
        return mapping.get(layer_type_str.lower() if layer_type_str else "polygon", LayerType.POLYGON)

    def _map_symbol_type(self, renderer_type_str: str) -> SymbolType:
        """将 C# 中的符号类型字符串映射到 CartoMap 的 SymbolType 枚举"""
        mapping = {
            "simple": SymbolType.SIMPLE,
            "uniquevalue": SymbolType.CATEGORICAL,
            "classbreaks": SymbolType.GRADUATED
        }
        return mapping.get(renderer_type_str.lower() if renderer_type_str else "simple", SymbolType.SIMPLE)

if __name__ == '__main__':
    import sys
    import os
    import json

    # 定义一个安全的打印函数，避免 Windows 控制台编码报错
    def safe_print(*args, **kwargs):
        try:
            print(*args, **kwargs)
        except UnicodeEncodeError:
            # 如果打印失败，尝试用 ignore 忽略无法显示的字符
            print(*args, **kwargs, flush=True)

    # 1. 检查命令行参数的数量
    if len(sys.argv) < 3:
        safe_print(" 错误: 缺少必要的参数！")
        safe_print(" 正确用法: python adapter.py <输入JSON路径> <输出JSON路径>")
        sys.exit(1)

    # 2. 获取传入的参数
    input_file = sys.argv[1]
    output_file = sys.argv[2]

    try:
        safe_print(f" 开始转换...")
        safe_print(f" 输入: {input_file}")
        
        # 3. 检查输入文件是否存在
        if not os.path.exists(input_file):
            raise FileNotFoundError(f"找不到输入文件: {input_file}")

        # 4. 实例化转换器并执行转换
        converter = CartoStyleConverter(input_file)
        carto_map_obj = converter.convert_to_carto_map()
        
        # 5. 保存到指定的输出路径
        output_dir = os.path.dirname(output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        carto_map_obj.save_to_file(output_file) 
        
        # 6. 验证结果
        safe_print(f"转换成功！")
        safe_print(f"输出: {output_file}")
        safe_print(f"- 地图名称: {carto_map_obj.name}")
        safe_print(f"- 图层数量: {len(carto_map_obj.layers)}")

    except Exception as e:
        # 错误信息也使用安全打印
        safe_print(f"转换失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)