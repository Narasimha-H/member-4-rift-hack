class RetryController:
    def __init__(self, limit: int = 5):
        self.limit = int(limit)
        self.count = 0

    def next(self) -> bool:
        self.count += 1
        return self.count <= self.limit

    def remaining(self) -> int:
        return max(0, self.limit - self.count)
