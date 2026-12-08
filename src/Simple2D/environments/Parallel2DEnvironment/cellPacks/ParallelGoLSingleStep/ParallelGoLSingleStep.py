from base_classes.CellBrain import CellBrain

_MOORE_OFFSETS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0),           (1, 0),
    (-1, 1),  (0, 1),  (1, 1),
)


class AliveCell(CellBrain):
    COLOR = (0, 255, 255)

    def __init__(self, environment):
        super().__init__(environment)
        self.neighborCount = 0

    def _countNeighborsAround(self, origin_dx=0, origin_dy=0):
        count = 0
        for ndx, ndy in _MOORE_OFFSETS:
            if self._environment.checkIfCellTypeEqual(
                origin_dx + ndx, origin_dy + ndy, AliveCell
            ):
                count += 1
        return count

    def run(self):
        aliveNeighbors = self._countNeighborsAround(0, 0)
        self.neighborCount = aliveNeighbors

        if aliveNeighbors < 2 or aliveNeighbors > 3:
            self._environment.deleteCurrentCell()

        for dx, dy in _MOORE_OFFSETS:
            if not self._environment.checkForCell(dx, dy):
                if self._countNeighborsAround(dx, dy) == 3:
                    self._environment.spawnCell(dx, dy, AliveCell(self._environment))