"""QR Code SVG generator for permanent GreenRoots Tree Identity tags."""

from __future__ import annotations

import io
from xml.sax.saxutils import escape


def generate_qr_svg(payload_url: str, tree_code: str) -> str:
    """Generate a crisp, scannable QR code SVG string for `payload_url`.

    Uses `qrcode` when installed (standard from requirements.txt) and degrades
    gracefully to a clean labeled badge SVG if the optional library is missing.
    """
    try:
        import qrcode
        import qrcode.image.svg

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(payload_url)
        qr.make(fit=True)
        img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
        buf = io.BytesIO()
        img.save(buf)
        svg_text = buf.getvalue().decode("utf-8")
        # Ensure clean dark-forest fill on white background
        return svg_text.replace('fill="#000000"', 'fill="#0e3b2c"')
    except ImportError:
        safe_code = escape(tree_code)
        safe_url = escape(payload_url)
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 220" width="220" height="220">'
            '<rect width="220" height="220" rx="12" fill="#ffffff" stroke="#0e3b2c" stroke-width="4"/>'
            '<text x="110" y="96" text-anchor="middle" font-family="monospace" font-size="20" '
            f'font-weight="700" fill="#0e3b2c">{safe_code}</text>'
            '<text x="110" y="122" text-anchor="middle" font-family="sans-serif" font-size="11" '
            'fill="#586a5d">Install qrcode package for scannable SVG</text>'
            f'<title>{safe_url}</title></svg>'
        )
