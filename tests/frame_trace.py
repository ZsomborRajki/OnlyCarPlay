import struct


class FrameTrace:
    def __init__(self):
        self.unit = 0x84C0
        self.bindings = {}
        self.luma = {}

    def bind(self, target, texture):
        if target == 0x0DE1:
            self.bindings[self.unit] = texture

    def upload(self, target, level, image, sub=False, offset=(0, 0)):
        texture = self.bindings.get(self.unit)
        if not texture or target != 0x0DE1 or level != 0:
            return
        if sub and (offset != (0, 0) or self.luma.get(texture, ())[:2] != image[:2]):
            return
        self.luma[texture] = image

    def sampled(self):
        image = self.luma.get(self.bindings.get(0x84C0))
        if image is not None:
            return struct.unpack_from("<I", image[2], 4)[0]
