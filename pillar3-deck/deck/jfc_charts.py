# -*- coding: utf-8 -*-
"""原生图表（可编辑数据）：条形对比 + 环形构成。不用图片贴图，客户可直接改数。"""
from lxml import etree
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from jfc_deck import (CORAL, EN, INK, LINE, MUTED, PAPER, TEAL, TEAL_L,  # noqa
                      TEAL_PALE, WHITE)


def _oxml(tag, **attrs):
    el = etree.Element(qn(tag))
    for k, v in attrs.items():
        el.set(k, str(v))
    return el


def _no_frame(chart):
    """图表区无填充、无边框；spPr 必须紧跟 c:chart，否则 PowerPoint 会报修复。"""
    cs = chart._chartSpace
    old = cs.find(qn("c:spPr"))
    if old is not None:
        cs.remove(old)
    sp = etree.Element(qn("c:spPr"))
    etree.SubElement(sp, qn("a:noFill"))
    ln = etree.SubElement(sp, qn("a:ln"))
    etree.SubElement(ln, qn("a:noFill"))
    chart_el = cs.find(qn("c:chart"))
    chart_el.addnext(sp)


def _text_style(chart, size=9, color=MUTED, bold=False):
    chart.font.size = Pt(size)
    chart.font.name = EN
    chart.font.bold = bold
    chart.font.color.rgb = color


def bar(slide, x, y, w, h, labels, values, colors, *, max_scale=None,
        number_format='0', label_size=11, cat_size=9.5, gap=62,
        label_color=INK, bar_height_shadow=False, series_name="Series 1",
        label_pos=XL_LABEL_POSITION.OUTSIDE_END):
    data = CategoryChartData()
    data.categories = labels
    data.add_series(series_name, values)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y),
                                Inches(w), Inches(h), data)
    chart = gf.chart
    _no_frame(chart)
    _text_style(chart)
    chart.has_title = False
    chart.has_legend = False
    plot = chart.plots[0]
    plot.gap_width = gap
    plot.vary_by_categories = False
    ser = plot.series[0]
    for i, pt in enumerate(ser.points):
        fill = pt.format.fill
        fill.solid()
        fill.fore_color.rgb = colors[i % len(colors)]
        pt.format.line.fill.background()
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.font.size = Pt(label_size)
    dl.font.bold = True
    dl.font.name = EN
    dl.font.color.rgb = label_color
    dl.position = label_pos

    va = chart.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.has_minor_gridlines = False
    if max_scale:
        va.maximum_scale = max_scale
    ca = chart.category_axis
    ca.has_major_gridlines = False
    ca.format.line.color.rgb = LINE
    ca.format.line.width = Pt(0.75)
    ca.tick_labels.font.size = Pt(cat_size)
    ca.tick_labels.font.name = EN
    ca.tick_labels.font.color.rgb = INK
    from pptx.enum.chart import XL_TICK_MARK
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.minor_tick_mark = XL_TICK_MARK.NONE
    # 自上而下：反转类目轴
    scaling = ca._element.find(qn("c:scaling"))
    if scaling is not None and scaling.find(qn("c:orientation")) is None:
        scaling.insert(0, _oxml("c:orientation", val="maxMin"))
    return chart


def doughnut(slide, x, y, w, h, labels, values, colors, *, hole=62,
             label_fmt='0%', label_size=10, show_labels=True,
             legend=True, legend_size=9, first_angle=0, total_label=None):
    data = CategoryChartData()
    data.categories = labels
    data.add_series("Series 1", values)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(x), Inches(y),
                                Inches(w), Inches(h), data)
    chart = gf.chart
    _no_frame(chart)
    _text_style(chart)
    chart.has_title = False
    plot = chart.plots[0]
    plot.vary_by_categories = True
    ser = plot.series[0]
    for i, pt in enumerate(ser.points):
        fill = pt.format.fill
        fill.solid()
        fill.fore_color.rgb = colors[i % len(colors)]
        pt.format.line.color.rgb = RGBColor(0xF5, 0xF3, 0xEE)
        pt.format.line.width = Pt(1.6)
    plot.has_data_labels = show_labels
    if show_labels:
        dl = plot.data_labels
        dl.show_value = False
        dl.show_category_name = False
        dl.show_series_name = False
        dl.show_percentage = True
        dl.number_format = label_fmt
        dl.number_format_is_linked = False
        dl.font.size = Pt(label_size)
        dl.font.bold = True
        dl.font.name = EN
        dl.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        dl.position = XL_LABEL_POSITION.CENTER
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.RIGHT
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(legend_size)
        chart.legend.font.color.rgb = INK
        chart.legend.font.name = EN
    # 环径
    dough = chart._chartSpace.findall(".//" + qn("c:doughnutChart"))
    if dough:
        dch = dough[0]
        old = dch.find(qn("c:holeSize"))
        if old is not None:
            dch.remove(old)
        if dch.find(qn("c:firstSliceAng")) is None:
            fs = _oxml("c:firstSliceAng", val=int(first_angle))
            dch.append(fs)
        dch.append(_oxml("c:holeSize", val=int(hole)))
    return chart

def column(slide, x, y, w, h, labels, values, colors, *, max_scale=None,
           number_format='0', label_size=11, cat_size=9, gap=58,
           label_color=INK, label_pos=XL_LABEL_POSITION.OUTSIDE_END,
           axis_label=""):
    """竖向柱状图（对比）：每根柱一个色，数值在柱顶，类目标签在下方。"""
    data = CategoryChartData()
    data.categories = labels
    data.add_series("Series 1", values)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y),
                                Inches(w), Inches(h), data)
    chart = gf.chart
    _no_frame(chart)
    _text_style(chart)
    chart.has_title = False
    chart.has_legend = False
    plot = chart.plots[0]
    plot.gap_width = gap
    plot.vary_by_categories = False
    ser = plot.series[0]
    for i, pt in enumerate(ser.points):
        fill = pt.format.fill
        fill.solid()
        fill.fore_color.rgb = colors[i % len(colors)]
        pt.format.line.fill.background()
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.font.size = Pt(label_size)
    dl.font.bold = True
    dl.font.name = EN
    dl.font.color.rgb = label_color
    dl.position = label_pos

    va = chart.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.has_minor_gridlines = False
    if max_scale:
        va.maximum_scale = max_scale
        va.minimum_scale = 0
    ca = chart.category_axis
    ca.has_major_gridlines = False
    ca.format.line.color.rgb = LINE
    ca.format.line.width = Pt(0.75)
    ca.tick_labels.font.size = Pt(cat_size)
    ca.tick_labels.font.name = EN
    ca.tick_labels.font.color.rgb = INK
    from pptx.enum.chart import XL_TICK_MARK
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.minor_tick_mark = XL_TICK_MARK.NONE
    if axis_label:
        ca.has_title = True
        ca.axis_title.text_frame.text = axis_label
        ca.axis_title.text_frame.paragraphs[0].font.size = Pt(8)
        ca.axis_title.text_frame.paragraphs[0].font.color.rgb = MUTED
    return chart
