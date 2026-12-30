class FrameTrace:
    def __init__(self):
        self.unit = 0x84C0
        self.bindings = {}

    def bind(self, target, texture):
        if target == 0x0DE1:
            self.bindings[self.unit] = texture

    def sampled(self):
        return self.bindings.get(0x84C0, 0)
