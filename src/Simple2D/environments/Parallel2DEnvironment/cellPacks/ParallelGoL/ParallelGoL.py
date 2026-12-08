from base_classes.CellBrain import CellBrain

_MOORE_OFFSETS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0),           (1, 0),
    (-1, 1),  (0, 1),  (1, 1),
)


class _GoLCellBrain(CellBrain):
    def __init__(self, environment):
        super().__init__(environment)
        self.neighborCount = 0

    def _countAliveNeighbors(self):
        count = 0
        for dx, dy in _MOORE_OFFSETS:
            if self._environment.checkIfCellTypeEqual(dx, dy, AliveCell):
                count += 1
        return count


class DeadCell(_GoLCellBrain):
    COLOR = (0, 64, 255)

    def run(self):
        phase = self._environment.getCurrentStepNumber() % 2

        if phase == 0:
            if self._countAliveNeighbors() == 0:
                self._environment.deleteCurrentCell()
        else:
            aliveNeighbors = self._countAliveNeighbors()
            self.neighborCount = aliveNeighbors
            if aliveNeighbors == 3:
                self._environment.deleteCurrentSpawnNewCell(AliveCell(self._environment))


class AliveCell(_GoLCellBrain):
    COLOR = (0, 255, 255)

    def run(self):
        phase = self._environment.getCurrentStepNumber() % 2

        if phase == 0:
            for dx, dy in _MOORE_OFFSETS:
                self._environment.spawnCell(dx, dy, DeadCell(self._environment))
        else:
            aliveNeighbors = self._countAliveNeighbors()
            self.neighborCount = aliveNeighbors
            if aliveNeighbors < 2 or aliveNeighbors > 3:
                self._environment.deleteCurrentSpawnNewCell(DeadCell(self._environment))