"""寫出全景;JPEG 可帶 XMP GPano,讓檢視器認得是 360 照片。"""
from pathlib import Path

import cv2
from PIL import Image

XMP = """<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:GPano="http://ns.google.com/photos/1.0/panorama/"
    GPano:ProjectionType="equirectangular"
    GPano:UsePanoramaViewer="True"
    GPano:FullPanoWidthPixels="{width}"
    GPano:FullPanoHeightPixels="{height}"
    GPano:CroppedAreaImageWidthPixels="{width}"
    GPano:CroppedAreaImageHeightPixels="{height}"
    GPano:CroppedAreaLeftPixels="0"
    GPano:CroppedAreaTopPixels="0"/>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""


def save_panorama(image, path, metadata=True):
    """回傳是否寫入了 360 metadata(只有 JPEG 支援)。"""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        height, width = image.shape[:2]
        options = {"quality": 95}
        if metadata:
            options["xmp"] = XMP.format(width=width, height=height).encode("utf-8")
        Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)).save(path, "JPEG", **options)
        return metadata
    if suffix != ".png":
        raise ValueError(f"輸出副檔名必須是 .jpg 或 .png,得到 {path.name}")
    if not cv2.imwrite(str(path), image):
        raise OSError(f"寫入失敗:{path}")
    return False
