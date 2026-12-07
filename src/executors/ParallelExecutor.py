from concurrent.futures import ThreadPoolExecutor
from threading import local

from base_classes.CellExecutor import CellExecutor


_threadLocal = local()


class ParallelExecutor(CellExecutor):

    def __init__(self, environment):
        super().__init__(environment)

        self.cellList = []
        self.newCellLists = None

    def selectCellBrainReference(self, cellBrain):
        self.selectedCellBrainReference = cellBrain

    def _executeCell(self, cell):
        _threadLocal.currentCell = cell

        if cell == None or cell.cellBrain == None:
            return

        cell.execute()

    def _cycleCells(self):
        cellListCopy = self.cellList.copy()
        self.newCellLists = [[] for _ in range(len(cellListCopy))]

        for i in range(len(cellListCopy)):
            cellListCopy[i].cellData["_executionOrder"] = i

        self._environment._beforeCellsCycled()

        with ThreadPoolExecutor() as executor:
            futures = []

            for cell in cellListCopy:
                futures.append(executor.submit(self._executeCell, cell))

            for future in futures:
                future.result()

        self._environment._cellsCycledBeforeSpawning()
        self._spawnNewCells(cellListCopy)
        self._environment._cellsCycledAfterSpawning()

        self.newCellLists = None

    def _spawnNewCells(self, cellListCopy):
        newCellList = []

        for i in range(len(cellListCopy)):
            newCellList.extend(self.newCellLists[i])

            if cellListCopy[i] in self.cellList:
                newCellList.append(cellListCopy[i])

        for cell in self.cellList:
            if cell not in cellListCopy:
                newCellList.append(cell)

        self.cellList = newCellList

    def addCell(self, cell):
        if self._cellAlreadyExists(cell):
            return

        currentCell = self.getCurrentCell()

        if currentCell == None:
            self.cellList.append(cell)
            return

        parentIndex = currentCell.cellData["_executionOrder"]

        if self.newCellLists == None:
            self.cellList.append(cell)
            return

        if parentIndex < 0 or parentIndex >= len(self.newCellLists):
            return

        self.newCellLists[parentIndex].append(cell)

    def _cellAlreadyExists(self, cell):
        for livingCell in self.cellList:
            if cell.cellBrain == livingCell.cellBrain or cell.cellData == livingCell.cellData:
                return True

        if self.newCellLists == None:
            return False

        for newCellList in self.newCellLists:
            for newCell in newCellList:
                if cell.cellBrain == newCell.cellBrain or cell.cellData == newCell.cellData:
                    return True

        return False

    def removeCell(self, cell):
        if cell in self.cellList:
            self.cellList.remove(cell)

    def getCurrentCell(self):
        return getattr(_threadLocal, "currentCell", None)

    def clearCells(self):
        self.cellList.clear()
        self._environment._executorClearedCells()

    def getCellCount(self):
        return len(self.cellList)

    def _listCellData(self):
        dataList = []

        for cell in self.cellList:
            dataList.append(cell.cellData)

        return dataList

    def cellsChangedManually(self):
        self._environment._cellsChangedManually()