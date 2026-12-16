from itertools import product

from base_classes.CellBrain import CellBrain
from ExportFunctions import ControlElement, ExportFunction


NEIGHBOR_OFFSETS = tuple(
    (dx, dy, dz)
    for dx, dy, dz in product((-1, 0, 1), repeat=3)
    if (dx, dy, dz) != (0, 0, 0)
)

SURVIVAL_RANGE = [2, 3]
REVIVAL_RANGE = [3, 3]


def _isWithinRange(neighborCount, neighborRange):
    return neighborRange[0] <= neighborCount <= neighborRange[1]


def _makeRangeControl(neighborRange, boundIndex, identifier, name):
    def setValue(value):
        neighborRange[boundIndex] = value

    def getValue():
        return neighborRange[boundIndex]

    return ExportFunction(
        setValue,
        name,
        ControlElement.SPINBOX,
        [0, len(NEIGHBOR_OFFSETS), getValue()],
        identifier=identifier,
        valueGetter=getValue,
    )


def getExportFunctions():
    return (
        "Survival range",
        _makeRangeControl(
            SURVIVAL_RANGE,
            0,
            "survival_minimum",
            "Minimum surviving neighbors",
        ),
        _makeRangeControl(
            SURVIVAL_RANGE,
            1,
            "survival_maximum",
            "Maximum surviving neighbors",
        ),
        "Revival range",
        _makeRangeControl(
            REVIVAL_RANGE,
            0,
            "revival_minimum",
            "Minimum reviving neighbors",
        ),
        _makeRangeControl(
            REVIVAL_RANGE,
            1,
            "revival_maximum",
            "Maximum reviving neighbors",
        ),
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
            if not _isWithinRange(neighborCount, SURVIVAL_RANGE):
                env.deleteCurrentSpawnNewCell(DeadCell(env))
        elif _isWithinRange(neighborCount, REVIVAL_RANGE):
            env.deleteCurrentSpawnNewCell(AliveCell(env))
        elif neighborCount == 0:
            env.deleteCurrentCell()


class AliveCell(_LifeCell):
    COLOR = (0, 255, 255)


class DeadCell(_LifeCell):
    COLOR = (0, 64, 255, 10)
