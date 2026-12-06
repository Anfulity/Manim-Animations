import os
import tempfile
import cairosvg
import numpy as np
import manim as mn
from svgelements import (
    SVG, Path, Circle, Rect, Ellipse, Polygon, Polyline, Line,
    Move, Close, CubicBezier, QuadraticBezier, Arc
)


class AnimatedSVG(mn.Scene):
    def construct(self):
        svg_file = "YOUR .svg PATH"
        self.animate_svg(svg_file, label="ENTER TEXT", height=4.2, draw_time=1.8, fade_time=0.8)

    def animate_svg(self, svg_file, label="", height=4.2, draw_time=1, fade_time=0.8):
        if not os.path.exists(svg_file):
            self.add(mn.Text(f"Error: '{svg_file}' not found.", font_size=36).center())
            return

        # 1. Render full-detail PNG at high resolution
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_png:
            png_path = tmp_png.name
        cairosvg.svg2png(url=svg_file, write_to=png_path, output_height=1000)

        final_image = mn.ImageMobject(png_path)
        y_offset = 0.4 if label else 0.0
        final_image.scale_to_fit_height(height).move_to([0, y_offset, 0])

        # Prepare the bottom text label
        caption = None
        if label:
            caption = mn.Text(label, font_size=42, weight=mn.BOLD, color=mn.WHITE)
            caption.next_to(final_image, mn.DOWN, buff=0.45)

        # 2. Parse SVG and extract visible vector shapes
        parsed_svg = SVG.parse(svg_file)
        vb_x = parsed_svg.viewbox.x if parsed_svg.viewbox else 0
        vb_y = parsed_svg.viewbox.y if parsed_svg.viewbox else 0
        vb_w = parsed_svg.viewbox.width if parsed_svg.viewbox else parsed_svg.width
        vb_h = parsed_svg.viewbox.height if parsed_svg.viewbox else parsed_svg.height

        shapes = mn.VGroup()
        original_fills = []

        if vb_w and vb_h:
            anchor = mn.Rectangle(width=vb_w, height=vb_h, stroke_opacity=0, fill_opacity=0)
            anchor.move_to([vb_x + vb_w / 2.0, -(vb_y + vb_h / 2.0), 0.0])
            shapes.add(anchor)

        for element in parsed_svg.elements():
            if element.values.get("visibility") == "hidden" or element.values.get("display") == "none":
                continue
            tag = getattr(element, "values", {}).get("tag", "")
            if tag in ("clipPath", "mask", "defs", "pattern", "symbol", "filter"):
                continue
            if not isinstance(element, (Path, Circle, Rect, Ellipse, Polygon, Polyline, Line)):
                continue

            has_fill = element.fill is not None and element.fill.value is not None
            has_stroke = element.stroke is not None and element.stroke.value is not None
            if not has_fill and not has_stroke:
                continue

            path = Path(element)
            path.reify()
            if len(path) == 0:
                continue

            bbox = path.bbox()
            if bbox is None:
                continue
            xmin, ymin, xmax, ymax = bbox
            w, h = xmax - xmin, ymax - ymin

            if vb_w and vb_h:
                if xmax < vb_x or xmin > vb_x + vb_w or ymax < vb_y or ymin > vb_y + vb_h:
                    continue
                if w > vb_w * 1.15 or h > vb_h * 1.15:
                    continue
                if w < vb_w * 0.04 and h < vb_h * 0.04:
                    continue

            vmob = mn.VMobject()
            for segment in path:
                if isinstance(segment, Move):
                    vmob.start_new_path(np.array([segment.end.x, -segment.end.y, 0.0]))
                elif isinstance(segment, (Line, Close)):
                    if segment.start is not None and segment.end is not None:
                        vmob.add_line_to(np.array([segment.end.x, -segment.end.y, 0.0]))
                elif isinstance(segment, QuadraticBezier):
                    vmob.add_quadratic_bezier_curve_to(
                        np.array([segment.control.x, -segment.control.y, 0.0]),
                        np.array([segment.end.x, -segment.end.y, 0.0]),
                    )
                elif isinstance(segment, CubicBezier):
                    vmob.add_cubic_bezier_curve_to(
                        np.array([segment.control1.x, -segment.control1.y, 0.0]),
                        np.array([segment.control2.x, -segment.control2.y, 0.0]),
                        np.array([segment.end.x, -segment.end.y, 0.0]),
                    )
                elif isinstance(segment, Arc):
                    for cub in segment.as_cubic_curves():
                        vmob.add_cubic_bezier_curve_to(
                            np.array([cub.control1.x, -cub.control1.y, 0.0]),
                            np.array([cub.control2.x, -cub.control2.y, 0.0]),
                            np.array([cub.end.x, -cub.end.y, 0.0]),
                        )

            if not vmob.has_points():
                continue

            fill_hex = element.fill.hexrgb if has_fill else mn.WHITE
            stroke_hex = element.stroke.hexrgb if has_stroke else fill_hex
            if stroke_hex.lower() == "#000000":
                stroke_hex = mn.WHITE

            vmob.set_fill(color=fill_hex, opacity=0)
            vmob.set_stroke(color=stroke_hex, width=2.5, opacity=1)
            shapes.add(vmob)
            original_fills.append((vmob, fill_hex, has_fill))

        if len(original_fills) > 0:
            shapes.scale_to_fit_height(final_image.height)
            shapes.move_to(final_image.get_center())

            drawable = mn.VGroup(*[item[0] for item in original_fills])
            self.play(mn.Create(drawable, lag_ratio=0.15), run_time=draw_time)
            self.wait(0.2)

            fill_anims = [
                vmob.animate.set_fill(color=color, opacity=1.0 if has_fill else 0.0)
                for vmob, color, has_fill in original_fills
            ]
            self.play(mn.AnimationGroup(*fill_anims), run_time=0.55)

            reveal_anims = [mn.FadeIn(final_image, run_time=fade_time)]
            if caption is not None:
                reveal_anims.append(mn.Write(caption, run_time=0.9))

            self.play(*reveal_anims)
            self.remove(shapes)
        else:
            reveal_anims = [mn.FadeIn(final_image, run_time=1.0)]
            if caption is not None:
                reveal_anims.append(mn.Write(caption, run_time=0.9))
            self.play(*reveal_anims)

        self.wait(1.5)
        os.remove(png_path)
