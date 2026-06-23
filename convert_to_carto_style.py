import json
from typing import Dict, Any

# 这里要导入一些carto_map的结构解析模板
from Adapter.carto_map import *

# 想要查找代码需要补充的可以通过搜索 待完善 即可

# 定义转换类
class CartoStyleConverter:
    """
    负责将C#解析的MXD转换成目标CartoMap结构
    """
    def __init__(self, csharp_json_path: str):
        self.csharp_json_path = csharp_json_path
        self.raw_data = self._load_json()

    def _load_json(self) -> Dict[str, Any]:
        """加载原始 C# JSON文件"""
        with open(self.csharp_json_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def convert_to_carto_map(self) -> CartoMap:
        """主入口：执行完整转换并返回 CartoMap 对象"""
        layers = self._parse_layers(self.raw_data.get("Layers", []), 1000)
        
        # 组装最终的地图对象
        return CartoMap(
            carto_style_meta="1.0",
            name=self.raw_data.get("MapName", "Imported_Map"),
            visual_units="pt",
            # 待完善：这个数据框的范围在没有数据的时候读取不了，因此测试时先略过
            data_frame=DataFrame(spatial_reference=self.raw_data.get("SpatialReference", "EPSG:4326"), extent=[]),
            sources=[],
            layers=layers,
            layout_elements=LayoutElements({}, {}, {}, {}, {})
        )

    
    def _parse_layers(self, raw_layers: list[Dict[str, Any]], start_z_index: int) -> list[Layer]:
        """解析所有图层的样式和属性"""
        parsed_layers = []
        # 在使用z-index表示时要注意,越是应该在上的图层，它的z-index应该越大
        z_index_counter = start_z_index

        for raw_layer in raw_layers:
            # 1. 直接获取明确的图层类型和名称
            layer_type = raw_layer.get("type", "")
            layer_name = raw_layer.get("name", "Unknown")
            
            # 拼接层级路径（非常有用的上下文）
            
            # 2. 如果明确是 GroupLayer，递归钻进去！
            if layer_type == "GroupLayer":
                sub_layers = self._parse_layers(
                    raw_layers=raw_layer.get("children", []), 
                    start_z_index=z_index_counter,
                )
                parsed_layers.extend(sub_layers)
                z_index_counter -= len(sub_layers)
                continue

            # 解析实际的 FeatureLayer
            layer_obj = self._parse_single_layer(raw_layer, z_index_counter)
            if layer_obj:
                parsed_layers.append(layer_obj)
                z_index_counter -= 1

        return parsed_layers


    def _parse_single_layer(self, raw_layer: Dict[str, Any], z_index: int) -> Layer:
        """解析单个图层的样式和属性"""
        raw_geometry_type = raw_layer.get("geometry_type", "polygon")
        raw_renderer = raw_layer.get("renderer", {})

        # 1、映射基础枚举
        layer_type = self._map_layer_type(raw_geometry_type)
        symbol_type = self._map_symbol_type(raw_renderer.get("types", "Simple"))
        
        # 2、路由到具体的Visual解释器
        visual_data = None
        if layer_type == LayerType.POLYGON:
            visual_data = self._parse_polygon_visual(raw_renderer, symbol_type)
        elif layer_type == LayerType.LINE:
            visual_data = self._parse_line_visual(raw_renderer, symbol_type)
        elif layer_type == LayerType.POINT:
            visual_data = self._parse_point_visual(raw_renderer, symbol_type)
        # 待完善：这里还缺少label的解析，缺一个函数

        return Layer(
            layer_id=raw_layer.get("name", f"layer_{z_index}"),
            z_index=z_index,
            type=layer_type,
            concept_ref="auto_mapped",
            data_ref="",
            source_ref=0,
            description=raw_layer.get("DefinitionQuery", ""), #后续在C#读取逻辑中补充# 可以把SQL存在这
            renderer=symbol_type,
            visual=visual_data
        )


    def _map_layer_type(self, layer_type_str: str) -> LayerType:
        """将 C# 中的图层类型字符串映射到 CartoMap 的 LayerType 枚举"""
        # 这里其实判别的是C#扫描出的geometry type
        mapping = {
            "polygon": LayerType.POLYGON,
            "polyline": LayerType.LINE,
            "point": LayerType.POINT,
            "Annotation": LayerType.LABEL
        }
        return mapping.get(layer_type_str, LayerType.POLYGON)


    def _map_symbol_type(self, renderer_type_str: str) -> SymbolType:
        """将 C# 中的符号类型字符串映射到 CartoMap 的 SymbolType 枚举"""
        mapping = {
            "Simple": SymbolType.SIMPLE,
            "UniqueValue": SymbolType.CATEGORICAL,
            "ClassBreaks": SymbolType.GRADUATED
        }
        return mapping.get(renderer_type_str, SymbolType.SIMPLE)


    def _parse_polygon_visual(self, renderer: Dict, sym_type: SymbolType) -> VisualPolygon:
        """专门去解析面要素的可视化样式"""
        if sym_type == SymbolType.SIMPLE:
            symbols = renderer.get("symbol", [])
            if not symbols:
                return SimpleVisualPolygon(fill_color="#CCCCCC")
            
            symbol = symbols[0]
            return SimpleVisualPolygon(
                fill_color=self._parse_color(symbol.get("Color")),
                # 待完善： fill_outline_color 
                # 待完善： fill_outline_width 原json读取的只有完整宽度
            )
            
        elif sym_type == SymbolType.CATEGORICAL:
            stops = []
            field_name = renderer.get("field_name", "UNKNOWN")
            for stop in renderer.get("unique_values", []):
                syms = stop.get("symbol", [])
                if syms:
                    stops.append(PolygonStyleStop(
                        value=stop.get("Value"),
                        fill_color=self._parse_color(syms[0].get("color")),
                        fill_outline_color=self._parse_color(syms[0].get("outline_color")),
                        # 有疑问：
                        # 1、这里需要提取面状的style吗； 
                        # 2、面状要素的宽带只提取outline吗，整体的宽度不管吗？
                        fill_outline_width=stop.get("width", "")
                    ))
            return CategoricalVisualPolygon(by_field=field_name, stops=stops)

        elif sym_type == SymbolType.GRADUATED:
                # 待完善：这里后续补加一个graduated_polygon的解析
                pass
        # 兜底返回
        return SimpleVisualPolygon(fill_color="#CCCCCC")


    def _parse_line_visual(self, renderer: Dict, sym_type: SymbolType) -> VisualLine:
        """专门去解析线要素的可视化样式"""
        if sym_type == SymbolType.SIMPLE:
            symbols = renderer.get("symbol", [])
            if not symbols:
                return SimpleVisualLine(
                    type=SymbolType.SIMPLE,
                    simple=LineStyle()
                )
            symbol = symbols[0]  # 目前只处理第一个符号
            simple_style = LineStyle(
                line_color=symbol.get("line_color", "#000000"),
                line_width=symbol.get("line_width", 1.0),
                # 这里要考虑是否保留esri信息
                # line_style=symbol.get("line_style", "")
            )
            return SimpleVisualLine(
                simple=simple_style
            )
        if sym_type == SymbolType.CATEGORICAL:
            stops = []
            field_name = renderer.get("field_name", "UNKNOWN")
            for stop in renderer.get("unique_values", []):
               syms = stop.get("symbol", [])
               if syms:
                    
                     sym = syms[0]  # 目前只处理第一个符号
                     stop_style = LineStyle(
                          line_color=sym.get("color", "#000000"),
                          line_width=sym.get("width", 1.0),
                        #   line_style=sym.get("style", "")
                        #  line_cap和line_join还没有从数据中提出来后续优化
                     )
                     stops.append(CategoricalStop(
                          value=stop.get("value", "UNKNOWN"),
                          simple=stop_style
                     )) 

                     # 待完善：这里后续要加一个判断是不是在这里不止一个sym，
                     # 这样要做为composite符号转换
                    
            return CategoricalVisualLine(
                by_field=field_name,
                stops=stops
            )
        
        # 待完善：这里后续补加一个graduated_line的解析

        # 兜底返回
        return VisualLine(
            type=SymbolType.SIMPLE,
            simple=LineStyle()
        )
        

    def _parse_point_visual(self, renderer: Dict, sym_type: SymbolType)-> VisualPoint:
        """专门去解析点要素的可视化样式"""
        # 用pass占位，后续根据实际数据结构进行解析
        if sym_type == SymbolType.SIMPLE:
            symbols = renderer.get("symbol", [])
            if not symbols:
                return VisualPoint(
                    type=SymbolType.SIMPLE,
                    simple=PointStyle()
                )
            symbol = symbols[0]  # 目前只处理第一个符号
            simple_style = PointStyle(
                icon_color=symbol.get("icon_color", "#000000"),
                icon_size=symbol.get("icon_size", 1.0),
                # 这里要考虑是否保留esri信息
                icon_image=symbol.get("icon_image", "")
            )
            return VisualPoint(
                type=SymbolType.SIMPLE,
                simple=simple_style
            )
        
        elif sym_type == SymbolType.CATEGORICAL:
            stops = []
            field_name = renderer.get("field_name", "UNKNOWN")
            for stop in renderer.get("unique_values", []):
               syms = stop.get("symbol", [])
               if syms:
                     sym = syms[0]  # 目前只处理第一个符号
                     stop_style = PointStyle(
                          icon_color=sym.get("icon_color", "#000000"),
                          icon_size=sym.get("icon_size", 1.0),
                          icon_image=sym.get("icon_image", "")
                     )
                     stops.append(PointStop(
                          value=stop.get("value", "UNKNOWN"),
                          style=stop_style
                     )) 
            return VisualPoint(
                type=SymbolType.CATEGORICAL,
                by_field=field_name,
                stops=stops
            )
        # 兜底返回
        return VisualPoint(
            type=SymbolType.SIMPLE,
            simple=PointStyle()
        )
    
    # ==========================================
    # 通用小工具 (Utils)
    # ==========================================
    def _parse_color(self, arc_color: str) -> str:
        """处理空值或奇葩颜色格式，兜底返回黑色"""
        if not arc_color:
            return "#000000"
        return arc_color

    # 解析label的样式
    def _parse_label_visual(self, renderer: Dict, sym_type: SymbolType) -> VisualLabel:
        """专门去解析标签的可视化样式"""
        # 待完善：这里后续根据实际数据结构进行解析
        field_name = renderer.get("field_name", "UNKNOWN")
        if sym_type == SymbolType.SIMPLE:
            symbols = renderer.get("symbol", [])           
            if not symbols:
                return VisualLabel(
                    type=SymbolType.SIMPLE,
                    simple=LabelStyle()
                )
            symbol = symbols[0]  # 目前只处理第一个符号
            simple_style = LabelStyle(
                text_color=symbol.get("font_color", "#000000"),
                text_size=symbol.get("font_size", 12),
                text_font=symbol.get("font_name", "Arial"),
                text_field = symbol.get("text_field","")
            ) 
            return VisualLabel(
                type=SymbolType.SIMPLE,
                by_field=field_name,
                simple=simple_style
            )
        elif sym_type == SymbolType.CATEGORICAL:
            stops = []
            for stop in renderer.get("unique_values", []):
               syms = stop.get("symbol", [])
               if syms:
                     sym = syms[0]  # 目前只处理第一个符号
                     stop_style = LabelStyle(
                          text_color=sym.get("font_color", "#000000"),
                          text_size=sym.get("font_size", 12),
                          text_font=sym.get("font_name", "Arial"),
                          text_field = sym.get("text_field","")
                     )
                     stops.append(LabelStop(
                          value=stop.get("value", "UNKNOWN"),
                          style=stop_style
                     )) 
            return VisualLabel(
                type=SymbolType.CATEGORICAL,
                by_field=field_name,
                stops=stops
            )
        
if __name__ == '__main__':
    import os
    import json

    # 1. 准备测试数据路径 (确保你有一个这样的 json 文件)
    # 这里假设你在同级目录下有一个 test_input.json
    input_file = "D:\\Arcgis\\Addins\\Untitled.json" 
    try:
        # 2. 实例化转换器
        print(f"🚀 开始转换: {input_file}")
        converter = CartoStyleConverter(input_file)
        
        # 3. 执行转换
        carto_map_obj = converter.convert_to_carto_map()
        carto_map_obj.save_to_file("converted_carto_map.json")  # 假设 CartoMap 有这个方法保存结果
        # 4. 验证结果
        # 这里的 print 是为了看对象是否生成成功
        print("✅ 转换成功！")
        print(f"   - 地图名称: {carto_map_obj.name}")
        print(f"   - 图层数量: {len(carto_map_obj.layers)}")
        
        # 如果你想看生成的 JSON 结构（假设你的 CartoMap 类支持 to_dict 或 json.dumps）
        print(json.dumps(carto_map_obj.__dict__, indent=2, default=str))

    except Exception as e:
        print(f"❌ 转换失败: {e}")
        import traceback
        traceback.print_exc()