from itertools import product

from base_classes.CellBrain import CellBrain


NEIGHBOR_OFFSETS = tuple(
    (dx, dy, dz)
    for dx, dy, dz in product((-1, 0, 1), repeat=3)
    if (dx, dy, dz) != (0, 0, 0)
)


class _LifeCell(CellBrain):
    def run(self):
        env = self._environment

        if env.getCurrentStepNumber() % 2 == 0:
            if isinstance(self, AliveCell):
                for dx, dy, dz in NEIGHBOR_OFFSETS:
                    env.spawnCell(dx, dy, dz, DeadCell(env))
            return

        neighborCount = env.countNeighborsOfType(NEIGHBOR_OFFSETS, AliveCell)

        if isinstance(self, AliveCell):
            if neighborCount < 2 or neighborCount > 3:
                env.deleteCurrentSpawnNewCell(DeadCell(env))
        elif neighborCount == 3:
            env.deleteCurrentSpawnNewCell(AliveCell(env))
        elif neighborCount == 0:
            env.deleteCurrentCell()


class AliveCell(_LifeCell):
    COLOR = (0, 255, 255)


class DeadCell(_LifeCell):
    COLOR = (0, 64, 255, 10)
