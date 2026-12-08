from collections import defaultdict
from threading import RLock

from base_classes.Cell import Cell
from base_classes.Environment import Environment


class Parallel3DEnvironment(Environment):

    def __init__(self, renderer):
        super().__init__(renderer)

        self._envLock = RLock()
        self._stepCount = 0
        self._cellMap = {}

        # Spatial indices for O(1) axis candidate lookups
        self._xIndex = defaultdict(set)
        self._yIndex = defaultdict(set)
        self._zIndex = defaultdict(set)

        self._spawnRequests = None
        self._deleteRequests = None

    def _getExecutor(self):
        return getattr(self, "_cellExecutor", None)

    def _clearSpatialStructuresLocked(self):
        self._cellMap.clear()
        self._xIndex.clear()
        self._yIndex.clear()
        self._zIndex.clear()

    def _addCellToStructuresLocked(self, x, y, z, cell):
        self._cellMap[(x, y, z)] = cell
        self._xIndex[x].add(cell)
        self._yIndex[y].add(cell)
        self._zIndex[z].add(cell)

    def _removeCellFromStructuresLocked(self, x, y, z, cell=None):
        existing = cell if cell is not None else self._cellMap.pop((x, y, z), None)
        if cell is not None and self._cellMap.get((x, y, z)) is cell:
            self._cellMap.pop((x, y, z), None)

        if existing is not None:
            self._xIndex[x].discard(existing)
            self._yIndex[y].discard(existing)
            self._zIndex[z].discard(existing)

    def _rebuildCellMap(self):
        executor = self._getExecutor()
        cells = executor.getCellSnapshot() if executor is not None else []

        with self._envLock:
            self._clearSpatialStructuresLocked()
            for cell in cells:
                if cell is not None and isinstance(cell.cellData, dict):
                    x = cell.cellData["xPosition"]
                    y = cell.cellData["yPosition"]
                    z = cell.cellData["zPosition"]
                    self._addCellToStructuresLocked(x, y, z, cell)

    def _beforeCellsCycled(self):
        executor = self._getExecutor()
        cellCount = executor.getCellCount() if executor is not None else 0

        with self._envLock:
            self._spawnRequests = [[] for _ in range(cellCount)]
            self._deleteRequests = [False for _ in range(cellCount)]

    def _cellsCycledBeforeSpawning(self):
        executor = self._getExecutor()
        if executor is None:
            return

        cellListCopy = executor.getCellSnapshot()

        with self._envLock:
            deleteFlags = list(self._deleteRequests) if self._deleteRequests is not None else []
            spawnBuckets = (
                [list(bucket) for bucket in self._spawnRequests]
                if self._spawnRequests is not None
                else []
            )

        for i, cell in enumerate(cellListCopy):
            if i < len(deleteFlags) and deleteFlags[i]:
                self._removeCell(cell)

        for i in range(len(cellListCopy)):
            if i < len(spawnBuckets):
                for xCoordinate, yCoordinate, zCoordinate, newCellBrain in spawnBuckets[i]:
                    self._spawnRequestedCell(i, xCoordinate, yCoordinate, zCoordinate, newCellBrain)

    def _cellsCycledAfterSpawning(self):
        with self._envLock:
            self._stepCount += 1
            self._spawnRequests = None
            self._deleteRequests = None

    def _executorClearedCells(self):
        with self._envLock:
            self._clearSpatialStructuresLocked()

    def _cellsChangedManually(self):
        self._rebuildCellMap()

    def getCurrentStepNumber(self):
        with self._envLock:
            return self._stepCount

    def isCellType(self, relativeX, relativeY, relativeZ, cellType):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return None

        absX = relativeX + currentCell.cellData["xPosition"]
        absY = relativeY + currentCell.cellData["yPosition"]
        absZ = relativeZ + currentCell.cellData["zPosition"]

        with self._envLock:
            targetCell = self._cellMap.get((absX, absY, absZ))
            if targetCell is None:
                return None
            brain = targetCell.cellBrain

        return isinstance(brain, cellType)

    def countNeighborsOfType(self, offsets, cellType):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None or not offsets:
            return 0

        xPos = currentCell.cellData["xPosition"]
        yPos = currentCell.cellData["yPosition"]
        zPos = currentCell.cellData["zPosition"]

        count = 0
        with self._envLock:
            cellMap = self._cellMap
            for dx, dy, dz in offsets:
                targetCell = cellMap.get((xPos + dx, yPos + dy, zPos + dz))
                if targetCell is not None and isinstance(targetCell.cellBrain, cellType):
                    count += 1

        return count

    def spawnCell(self, relativeX, relativeY, relativeZ, newCellBrain):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return

        absX = relativeX + currentCell.cellData["xPosition"]
        absY = relativeY + currentCell.cellData["yPosition"]
        absZ = relativeZ + currentCell.cellData["zPosition"]

        with self._envLock:
            if (absX, absY, absZ) in self._cellMap:
                return

            parentIndex = currentCell.cellData.get("_executionOrder", -1)
            if (
                self._spawnRequests is None
                or parentIndex < 0
                or parentIndex >= len(self._spawnRequests)
            ):
                return

            self._spawnRequests[parentIndex].append((absX, absY, absZ, newCellBrain))

    def deleteCurrentCell(self):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return

        with self._envLock:
            parentIndex = currentCell.cellData.get("_executionOrder", -1)
            if (
                self._deleteRequests is None
                or parentIndex < 0
                or parentIndex >= len(self._deleteRequests)
            ):
                return

            self._deleteRequests[parentIndex] = True

    def deleteCurrentSpawnNewCell(self, newCellBrain):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return

        with self._envLock:
            parentIndex = currentCell.cellData.get("_executionOrder", -1)
            if (
                self._deleteRequests is None
                or self._spawnRequests is None
                or parentIndex < 0
                or parentIndex >= len(self._deleteRequests)
            ):
                return

            xPos = currentCell.cellData["xPosition"]
            yPos = currentCell.cellData["yPosition"]
            zPos = currentCell.cellData["zPosition"]

            self._deleteRequests[parentIndex] = True
            self._spawnRequests[parentIndex].append((xPos, yPos, zPos, newCellBrain))

    def _checkArea(self, x1, x2, y1, y2, z1, z2):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return []

        currentCellData = currentCell.cellData
        xPos = currentCellData["xPosition"]
        yPos = currentCellData["yPosition"]
        zPos = currentCellData["zPosition"]

        ax1, ax2 = x1 + xPos, x2 + xPos
        ay1, ay2 = y1 + yPos, y2 + yPos
        az1, az2 = z1 + zPos, z2 + zPos

        minX = ax1 if ax1 < ax2 else ax2
        maxX = ax2 if ax1 < ax2 else ax1
        minY = ay1 if ay1 < ay2 else ay2
        maxY = ay2 if ay1 < ay2 else ay1
        minZ = az1 if az1 < az2 else az2
        maxZ = az2 if az1 < az2 else az1

        with self._envLock:
            axisSets = []
            if minX == maxX:
                axisSets.append(self._xIndex.get(minX, ()))
            if minY == maxY:
                axisSets.append(self._yIndex.get(minY, ()))
            if minZ == maxZ:
                axisSets.append(self._zIndex.get(minZ, ()))

            if axisSets:
                axisSets.sort(key=len)
                if not axisSets[0]:
                    return []
                candidates = set(axisSets[0])
                for otherSet in axisSets[1:]:
                    if not otherSet:
                        return []
                    candidates.intersection_update(otherSet)
                    if not candidates:
                        return []
            else:
                candidates = self._cellMap.values()

            foundCells = []
            for cell in candidates:
                cellData = cell.cellData
                if cellData is currentCellData:
                    continue

                cx = cellData["xPosition"]
                cy = cellData["yPosition"]
                cz = cellData["zPosition"]
                if minX <= cx <= maxX and minY <= cy <= maxY and minZ <= cz <= maxZ:
                    foundCells.append(cell)

            return foundCells

    def checkAreaForCells(self, x1, x2, y1, y2, z1, z2):
        foundCells = self._checkArea(x1, x2, y1, y2, z1, z2)
        foundTypes = []
        for cell in foundCells:
            foundType = type(cell.cellBrain)
            if foundType not in foundTypes:
                foundTypes.append(foundType)
        return foundTypes

    def checkAreaForTags(self, x1, x2, y1, y2, z1, z2):
        foundCells = self._checkArea(x1, x2, y1, y2, z1, z2)
        foundTags = []

        with self._envLock:
            for cell in foundCells:
                for tag in cell.cellData.get("tags", ()):
                    if tag not in foundTags:
                        foundTags.append(tag)
        return foundTags

    def getTagsOfCellsInArea(self, x1, x2, y1, y2, z1, z2):
        foundCells = self._checkArea(x1, x2, y1, y2, z1, z2)
        with self._envLock:
            return [list(cell.cellData.get("tags", ())) for cell in foundCells]

    def addTag(self, tag):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return

        with self._envLock:
            tags = currentCell.cellData.setdefault("tags", [])
            if tag not in tags:
                tags.append(tag)

    def removeTag(self, tag):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return

        with self._envLock:
            tags = currentCell.cellData.get("tags")
            if tags and tag in tags:
                tags.remove(tag)

    def testForTag(self, tag):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None
        if currentCell is None:
            return False

        with self._envLock:
            tags = currentCell.cellData.get("tags", ())
            return tag in tags

    def _createCell(self, xCoordinate, yCoordinate, zCoordinate, newCellBrain):
        newCell = Cell(newCellBrain)
        newCell.cellData["xPosition"] = xCoordinate
        newCell.cellData["yPosition"] = yCoordinate
        newCell.cellData["zPosition"] = zCoordinate
        newCell.cellData["tags"] = []

        brainClass = type(newCellBrain)
        newCell.cellData["color"] = getattr(brainClass, "COLOR", (255, 255, 255))
        return newCell

    def _spawnRequestedCell(self, parentIndex, xCoordinate, yCoordinate, zCoordinate, newCellBrain):
        executor = self._getExecutor()
        if executor is None:
            return

        with self._envLock:
            if (xCoordinate, yCoordinate, zCoordinate) in self._cellMap:
                return

            newCell = self._createCell(xCoordinate, yCoordinate, zCoordinate, newCellBrain)
            executor.addSpawnedCell(parentIndex, newCell)
            self._addCellToStructuresLocked(xCoordinate, yCoordinate, zCoordinate, newCell)

    def _removeCell(self, cell):
        executor = self._getExecutor()
        if executor is None or cell is None:
            return

        xCoordinate = cell.cellData["xPosition"]
        yCoordinate = cell.cellData["yPosition"]
        zCoordinate = cell.cellData["zPosition"]

        executor.removeCell(cell)
        with self._envLock:
            self._removeCellFromStructuresLocked(xCoordinate, yCoordinate, zCoordinate, cell)

    def _addUserCell(self, position):
        executor = self._getExecutor()
        if executor is None:
            return

        cellBrainReference = executor.getSelectedCellBrainReference()
        if cellBrainReference is None:
            return

        xCoordinate, yCoordinate, zCoordinate = position[0], position[1], position[2]
        newCellBrain = cellBrainReference(self)

        with self._envLock:
            if (xCoordinate, yCoordinate, zCoordinate) in self._cellMap:
                return

            newCell = self._createCell(xCoordinate, yCoordinate, zCoordinate, newCellBrain)
            executor.addCell(newCell)
            self._addCellToStructuresLocked(xCoordinate, yCoordinate, zCoordinate, newCell)

    def _removeUserCell(self, position):
        executor = self._getExecutor()
        if executor is None:
            return

        xCoordinate, yCoordinate, zCoordinate = position[0], position[1], position[2]

        with self._envLock:
            cell = self._cellMap.get((xCoordinate, yCoordinate, zCoordinate))
            if cell is None:
                return
            self._removeCellFromStructuresLocked(xCoordinate, yCoordinate, zCoordinate, cell)

        executor.removeCell(cell)

    def _primaryClick(self, data):
        executor = self._getExecutor()
        snapshot = executor.getCellSnapshot() if executor is not None else []
        occupied = {
            (c.cellData["xPosition"], c.cellData["yPosition"], c.cellData["zPosition"])
            for c in snapshot
            if c is not None and isinstance(c.cellData, dict)
        }

        found = False
        previousPosition = None
        for position in data:
            coord = (position[0], position[1], position[2])
            if coord in occupied:
                if position[3] == -1:
                    return
                found = True
                break
            previousPosition = position

        target = data[0] if not found else previousPosition
        if target is not None:
            self._addUserCell(target)

    def _secondaryClick(self, data):
        executor = self._getExecutor()
        snapshot = executor.getCellSnapshot() if executor is not None else []
        occupied = {
            (c.cellData["xPosition"], c.cellData["yPosition"], c.cellData["zPosition"])
            for c in snapshot
            if c is not None and isinstance(c.cellData, dict)
        }

        found = False
        foundPosition = None
        for position in data:
            coord = (position[0], position[1], position[2])
            if coord in occupied:
                if position[3] == -1:
                    return
                foundPosition = position
                found = True
                break

        target = data[0] if not found else foundPosition
        if target is not None:
            self._removeUserCell(target)