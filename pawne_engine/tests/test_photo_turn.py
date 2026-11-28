import io
from PIL import Image
from pawne_engine.readers.formats import read_image


def test_phone_photo_stands_up():
    im = Image.new("RGB", (40, 20), (255, 255, 255))
    ex = im.getexif(); ex[274] = 6                                   # "turn 90 degrees": the way phones store an upright photo
    b = io.BytesIO(); im.save(b, "JPEG", exif=ex.tobytes())
    assert read_image(b.getvalue()).size == (20, 40)


def test_plain_photo_unchanged():
    b = io.BytesIO(); Image.new("RGB", (40, 20)).save(b, "JPEG")
    assert read_image(b.getvalue()).size == (40, 20)
