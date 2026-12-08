from threading import RLock

from base_classes.Environment import Environment
from base_classes.Cell import Cell


class Parallel2DEnvironment(Environment):

    def __init__(self, renderer):
        super().__init__(renderer)

        self._envLock = RLock()
        self._stepCount = 0
        self._cellMap = {}
        self._spawnRequests = None
        self._deleteRequests = None

    def _getExecutor(self):
        return getattr(self, "_cellExecutor", None)

    def _updateCellMap(self, x, y, cell=None):
        with self._envLock:
            if cell is None:
                self._cellMap.pop((x, y), None)
            else:
                self._cellMap[(x, y)] = cell

    def _rebuildCellMap(self):
        executor = self._getExecutor()
        if executor is None:
            with self._envLock:
                self._cellMap = {}
            return

        cells = executor.getCellSnapshot()
        rebuilt = {}
        for cell in cells:
            if cell is not None and isinstance(cell.cellData, dict):
                rebuilt[(cell.cellData["xPosition"], cell.cellData["yPosition"])] = cell

        with self._envLock:
            self._cellMap = rebuilt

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

        for i in range(len(cellListCopy)):
            if i < len(deleteFlags) and deleteFlags[i]:
                self._removeCell(cellListCopy[i])

        for i in range(len(cellListCopy)):
            if i < len(spawnBuckets):
                for xCoordinate, yCoordinate, newCellBrain in spawnBuckets[i]:
                    self._spawnRequestedCell(i, xCoordinate, yCoordinate, newCellBrain)

    def _cellsCycledAfterSpawning(self):
        with self._envLock:
            self._stepCount += 1
            self._spawnRequests = None
            self._deleteRequests = None

        self._rebuildCellMap()

    def _executorClearedCells(self):
        with self._envLock:
            self._cellMap = {}

    def _cellsChangedManually(self):
        self._rebuildCellMap()

    def _primaryClick(self, data):
        self._addUserCell(data)

    def _primaryDrag(self, originalData, newData):
        self._addUserCell(newData)

    def _secondaryClick(self, data):
        self._userRemoveCell(data)

    def _secondaryDrag(self, originalData, newData):
        self._userRemoveCell(newData)

    def _addUserCell(self, data):
        executor = self._getExecutor()
        if executor is None:
            return

        xCoordinate = data[0]
        yCoordinate = data[1]

        cellBrainReference = executor.getSelectedCellBrainReference()
        if cellBrainReference is None:
            return

        newCellBrain = cellBrainReference(self)
        self._spawnUserCell(xCoordinate, yCoordinate, newCellBrain)

    def _userRemoveCell(self, data):
        executor = self._getExecutor()
        if executor is None:
            return

        xCoordinate = data[0]
        yCoordinate = data[1]

        with self._envLock:
            cell = self._cellMap.get((xCoordinate, yCoordinate))

        if cell is None:
            return

        executor.removeCell(cell)
        self._updateCellMap(xCoordinate, yCoordinate)

    def _checkForCellAbsolute(self, xCoordinate, yCoordinate):
        with self._envLock:
            return (xCoordinate, yCoordinate) in self._cellMap

    def checkForCell(self, relativeXCoordinate, relativeYCoordinate):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None

        if currentCell is None:
            return True

        currentCellX = currentCell.cellData["xPosition"]
        currentCellY = currentCell.cellData["yPosition"]

        checkedCellX = currentCellX + relativeXCoordinate
        checkedCellY = currentCellY + relativeYCoordinate

        return self._checkForCellAbsolute(checkedCellX, checkedCellY)

    def checkIfCellTypeEqual(self, relativeXCoordinate, relativeYCoordinate, cellType):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None

        if currentCell is None:
            return True

        currentCellX = currentCell.cellData["xPosition"]
        currentCellY = currentCell.cellData["yPosition"]

        checkedCellX = currentCellX + relativeXCoordinate
        checkedCellY = currentCellY + relativeYCoordinate

        with self._envLock:
            checkedCell = self._cellMap.get((checkedCellX, checkedCellY))

        if checkedCell is None:
            return False

        return isinstance(checkedCell.cellBrain, cellType)

    def _createCell(self, xCoordinate, yCoordinate, newCellBrain):
        newCell = Cell(newCellBrain)

        newCell.cellData["xPosition"] = xCoordinate
        newCell.cellData["yPosition"] = yCoordinate

        if hasattr(type(newCellBrain), "COLOR"):
            newCell.cellData["color"] = type(newCellBrain).COLOR
        else:
            newCell.cellData["color"] = (255, 255, 255)

        return newCell

    def _spawnUserCell(self, xCoordinate, yCoordinate, newCellBrain):
        executor = self._getExecutor()
        if executor is None:
            return

        with self._envLock:
            if (xCoordinate, yCoordinate) in self._cellMap:
                return

            newCell = self._createCell(xCoordinate, yCoordinate, newCellBrain)
            executor.addCell(newCell)
            self._cellMap[(xCoordinate, yCoordinate)] = newCell

    def _spawnRequestedCell(self, parentIndex, xCoordinate, yCoordinate, newCellBrain):
        executor = self._getExecutor()
        if executor is None:
            return

        with self._envLock:
            if (xCoordinate, yCoordinate) in self._cellMap:
                return

            newCell = self._createCell(xCoordinate, yCoordinate, newCellBrain)
            executor.addSpawnedCell(parentIndex, newCell)
            self._cellMap[(xCoordinate, yCoordinate)] = newCell

    def _removeCell(self, cell):
        executor = self._getExecutor()
        if executor is None or cell is None:
            return

        xCoordinate = cell.cellData["xPosition"]
        yCoordinate = cell.cellData["yPosition"]

        executor.removeCell(cell)
        self._updateCellMap(xCoordinate, yCoordinate)

    def spawnCell(self, relativeXCoordinate, relativeYCoordinate, newCellBrain):
        executor = self._getExecutor()
        currentCell = executor.getCurrentCell() if executor is not None else None

        if currentCell is None:
            return

        currentCellX = currentCell.cellData["xPosition"]
        currentCellY = currentCell.cellData["yPosition"]

        targetX = currentCellX + relativeXCoordinate
        targetY = currentCellY + relativeYCoordinate

        with self._envLock:
            if (targetX, targetY) in self._cellMap:
                return

            parentIndex = currentCell.cellData.get("_executionOrder", -1)

            if (
                self._spawnRequests is None
                or parentIndex < 0
                or parentIndex >= len(self._spawnRequests)
            ):
                return

            self._spawnRequests[parentIndex].append([targetX, targetY, newCellBrain])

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

            xPosition = currentCell.cellData["xPosition"]
            yPosition = currentCell.cellData["yPosition"]

            self._deleteRequests[parentIndex] = True
            self._spawnRequests[parentIndex].append([xPosition, yPosition, newCellBrain])

    def getCurrentStepNumber(self):
        with self._envLock:
            return self._stepCount