from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel


def qr_path(text):
    """Draws a QR code as {"size", "path"}, ready for an <svg> on the page.

    It is made here, never by an outside website, because it holds the secret key.
    """
    code = QRCode(None, QRErrorCorrectLevel.M)
    code.addData(text)
    code.make()
    size = code.getModuleCount()
    path = "".join(
        f"M{x} {y}h1v1h-1z" for y in range(size) for x in range(size) if code.isDark(y, x)
    )
    return {"size": size, "path": path}
