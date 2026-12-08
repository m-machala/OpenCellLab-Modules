from itertools import combinations
from base_classes.CellBrain import CellBrain

PLANES = {
    "xy": tuple((x, y, 0) for x in range(-1, 2) for y in range(-1, 2) if not (x == 0 and y == 0)),
    "yz": tuple((0, y, z) for y in range(-1, 2) for z in range(-1, 2) if not (y == 0 and z == 0)),
    "zx": tuple((x, 0, z) for x in range(-1, 2) for z in range(-1, 2) if not (x == 0 and z == 0)),
}

PLANE_NAMES = tuple(PLANES.keys())

# Precompute deduplicated (dx, dy, dz) offset tuples for every non-empty plane subset.
PLANE_SUBSET_OFFSETS = {}
for _r in range(1, len(PLANE_NAMES) + 1):
    for _combo in combinations(PLANE_NAMES, _r):
        _key = frozenset(_combo)
        _seen = set()
        _offsets = []
        for _plane in _combo:
            for _offset in PLANES[_plane]:
                if _offset not in _seen:
                    _seen.add(_offset)
                    _offsets.append(_offset)
        PLANE_SUBSET_OFFSETS[_key] = tuple(_offsets)


class LifeCell(CellBrain):
    def __init__(self, environment, initialPlanes):
        super().__init__(environment)
        self.initialPlanes = initialPlanes
        self.neighborCount = 0
        self._initialized = False

    def getActivePlanes(self):
        env = self._environment
        testForTag = env.testForTag
        activePlanes = {plane for plane in PLANE_NAMES if testForTag(plane)}

        if not activePlanes:
            return []

        inherentPlanes = frozenset(activePlanes)
        getTagsOfCellsInArea = env.getTagsOfCellsInArea

        if "xy" in activePlanes or "zx" in activePlanes:
            for tags in getTagsOfCellsInArea(float("-inf"), float("inf"), 0, 0, 0, 0):
                if "anchor" in tags and not inherentPlanes.isdisjoint(tags):
                    if "xy" in tags:
                        activePlanes.add("xy")
                    if "zx" in tags:
                        activePlanes.add("zx")

        if "xy" in activePlanes or "yz" in activePlanes:
            for tags in getTagsOfCellsInArea(0, 0, float("-inf"), float("inf"), 0, 0):
                if "anchor" in tags and not inherentPlanes.isdisjoint(tags):
                    if "xy" in tags:
                        activePlanes.add("xy")
                    if "yz" in tags:
                        activePlanes.add("yz")

        if "yz" in activePlanes or "zx" in activePlanes:
            for tags in getTagsOfCellsInArea(0, 0, 0, 0, float("-inf"), float("inf")):
                if "anchor" in tags and not inherentPlanes.isdisjoint(tags):
                    if "yz" in tags:
                        activePlanes.add("yz")
                    if "zx" in tags:
                        activePlanes.add("zx")

        return list(activePlanes)

    def run(self):
        if not self._initialized:
            self.initializeTags()
            self._initialized = True

        env = self._environment
        currentStep = env.getCurrentStepNumber() % 2

        if currentStep == 0:
            if isinstance(self, AliveCell):
                activePlanes = self.getActivePlanes()
                self.spawnNeighbors(activePlanes)
            return

        activePlanes = self.getActivePlanes()
        offsets = PLANE_SUBSET_OFFSETS.get(frozenset(activePlanes), ())

        countNeighbors = getattr(env, "countNeighborsOfType", None)
        if callable(countNeighbors):
            self.neighborCount = countNeighbors(offsets, AliveCell)
        else:
            isCellType = env.isCellType
            count = 0
            for dx, dy, dz in offsets:
                if isCellType(dx, dy, dz, AliveCell):
                    count += 1
            self.neighborCount = count

        self.updateState(activePlanes)

    def initializeTags(self):
        addTag = self._environment.addTag
        for plane in self.initialPlanes:
            addTag(plane)

    def spawnNeighbors(self, activePlanes):
        pass

    def updateState(self, activePlanes):
        pass


class AliveCell(LifeCell):
    COLOR = (0, 255, 255)

    def spawnNeighbors(self, activePlanes):
        env = self._environment
        spawnCell = env.spawnCell
        for plane in activePlanes:
            planeTuple = (plane,)
            for dx, dy, dz in PLANES[plane]:
                spawnCell(dx, dy, dz, DeadCell(env, planeTuple))

    def updateState(self, activePlanes):
        # planeCount = len(activePlanes)
        # overpopulationLimit = 3 + (planeCount - 1) * 2
        overpopulationLimit = 3

        if self.neighborCount < 2 or self.neighborCount > overpopulationLimit:
            self._environment.deleteCurrentSpawnNewCell(DeadCell(self._environment, activePlanes))


class DeadCell(LifeCell):
    COLOR = (0, 64, 255, 127)

    def updateState(self, activePlanes):
        # planeCount = len(activePlanes)
        # lifeLimit = 3 + (planeCount - 1)
        lifeLimit = 3
        if self.neighborCount >= 3 and self.neighborCount <= lifeLimit:
            self._environment.deleteCurrentSpawnNewCell(AliveCell(self._environment, activePlanes))
        elif self.neighborCount == 0:
            self._environment.deleteCurrentCell()


class AliveAnchor(AliveCell):
    def initializeTags(self):
        super().initializeTags()
        self._environment.addTag("anchor")

    def updateState(self, activePlanes):
        planeCount = len(activePlanes)
        overpopulationLimit = 3 + (planeCount - 1) * 2

        if self.neighborCount < 2 or self.neighborCount > overpopulationLimit:
            self._environment.deleteCurrentSpawnNewCell(DeadAnchor(self._environment, activePlanes))


class DeadAnchor(DeadCell):
    def initializeTags(self):
        super().initializeTags()
        self._environment.addTag("anchor")

    def updateState(self, activePlanes):
        if self.neighborCount == 3:
            self._environment.deleteCurrentSpawnNewCell(AliveAnchor(self._environment, activePlanes))


class AliveXY(AliveCell):
    def __init__(self, environment): super().__init__(environment, ["xy"])

class AliveYZ(AliveCell):
    def __init__(self, environment): super().__init__(environment, ["yz"])

class AliveZX(AliveCell):
    def __init__(self, environment): super().__init__(environment, ["zx"])

class DeadXY(DeadCell):
    def __init__(self, environment): super().__init__(environment, ["xy"])

class DeadYZ(DeadCell):
    def __init__(self, environment): super().__init__(environment, ["yz"])

class DeadZX(DeadCell):
    def __init__(self, environment): super().__init__(environment, ["zx"])

class AnchorUniversal(AliveAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "yz", "zx"])

class AnchorXYYZ(AliveAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "yz"])

class AnchorXYZX(AliveAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "zx"])

class AnchorYZZX(AliveAnchor):
    def __init__(self, environment): super().__init__(environment, ["yz", "zx"])

class DeadAnchorUniversal(DeadAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "yz", "zx"])

class DeadAnchorXYYZ(DeadAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "yz"])

class DeadAnchorXYZX(DeadAnchor):
    def __init__(self, environment): super().__init__(environment, ["xy", "zx"])

class DeadAnchorYZZX(DeadAnchor):
    def __init__(self, environment): super().__init__(environment, ["yz", "zx"])