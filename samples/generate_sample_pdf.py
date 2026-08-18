"""生成 E2E/quickstart 样例招标文件 PDF（含四类条款要素）。

用法：python samples/generate_sample_pdf.py
输出：samples/tender_sample.pdf
"""
from pathlib import Path


def main() -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas

    # Adobe-GB1 CID 字体：自带 UniGB-UCS2 CMap，pdfminer/pypdf 可正确提取文本
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    font = "STSong-Light"

    target = Path(__file__).parent / "tender_sample.pdf"
    c = canvas.Canvas(str(target), pagesize=A4)

    c.setFont(font, 16)
    c.drawString(72, 780, "某某市政工程施工招标公告")
    c.setFont(font, 12)
    lines_p1 = [
        "一、投标人资格要求",
        "投标人须具备市政公用工程施工总承包一级资质。",
        "拟派项目经理须具备一级注册建造师执业资格。",
        "投标人须具备有效的安全生产许可证。",
        "",
        "二、评分标准",
        "评分标准：技术标占 60 分，商务标占 40 分。",
        "类似项目业绩每提供一个加 2 分，最多加 6 分。",
    ]
    y = 740
    for line in lines_p1:
        c.drawString(72, y, line)
        y -= 24
    c.showPage()

    c.setFont(font, 12)
    lines_p2 = [
        "三、废标条款",
        "有下列情形之一的，作废标处理：未按要求密封的；逾期送达的。",
        "",
        "四、时间节点",
        "投标截止时间为 2026 年 9 月 10 日 9 时 30 分。",
        "开标时间为 2026 年 9 月 10 日 10 时 00 分。",
        "",
        "五、资质证明（样例资质要素）",
        "我公司持有市政公用工程施工总承包一级资质证书，有效期至 2027 年 6 月 30 日。",
        "我公司持有安全生产许可证，有效期至 2026 年 9 月 21 日。",
    ]
    y = 780
    for line in lines_p2:
        c.drawString(72, y, line)
        y -= 24
    c.save()
    print(f"generated: {target}")


if __name__ == "__main__":
    main()
