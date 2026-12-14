from concurrent.futures import ThreadPoolExecutor
from threading import RLock, local

from base_classes.CellExecutor import CellExecutor

_threadLocal = local()


class ParallelExecutor(CellExecutor):

    def __init__(self, environment, max_workers=None):
        super().__init__(environment)

        self._lock = RLock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._shutdown = False

        self._cellList = []
        self._newCellLists = None
        self.selectedCellBrainReference = None

    def selectCellBrainReference(self, cellBrain):
        with self._lock:
            self.selectedCellBrainReference = cellBrain

    def getSelectedCellBrainReference(self):
        with self._lock:
            return self.selectedCellBrainReference

    def getCellSnapshot(self):
        with self._lock:
            return list(self._cellList)

    def getCells(self):
        return tuple(self.getCellSnapshot())

    def addSpawnedCell(self, parentIndex, cell):
        if cell is None:
            return

        with self._lock:
            if self._newCellLists is None:
                self._cellList.append(cell)
                return

            if 0 <= parentIndex < len(self._newCellLists):
                self._newCellLists[parentIndex].append(cell)
            elif len(self._newCellLists) > 0:
                self._newCellLists[-1].append(cell)
            else:
                self._cellList.append(cell)

    def _executeCell(self, cell):
        _threadLocal.currentCell = cell
        try:
            if cell is None or cell.cellBrain is None:
                return
            cell.execute()
        finally:
            _threadLocal.currentCell = None

    def _cycleCells(self):
        with self._lock:
            cellListCopy = list(self._cellList)
            self._newCellLists = [[] for _ in range(len(cellListCopy))]

            for i, cell in enumerate(cellListCopy):
                if cell is not None and isinstance(cell.cellData, dict):
                    cell.cellData["_executionOrder"] = i

        self._environment._beforeCellsCycled()

        if cellListCopy:
            futures = [
                self._executor.submit(self._executeCell, cell)
                for cell in cellListCopy
            ]
            for future in futures:
                future.result()

        self._environment._cellsCycledBeforeSpawning()
        self._spawnNewCells(cellListCopy)
        self._environment._cellsCycledAfterSpawning()

        with self._lock:
            self._newCellLists = None

    def _spawnNewCells(self, cellListCopy):
        with self._lock:
            newCellList = []
            seenBrains = set()
            seenData = set()

            def _try_append(c):
                if c is None:
                    return
                brain_id = id(c.cellBrain) if c.cellBrain is not None else None
                data_id = id(c.cellData) if c.cellData is not None else None
                if (brain_id is not None and brain_id in seenBrains) or (
                    data_id is not None and data_id in seenData
                ):
                    return
                if brain_id is not None:
                    seenBrains.add(brain_id)
                if data_id is not None:
                    seenData.add(data_id)
                newCellList.append(c)

            copied_set = set(id(c) for c in cellListCopy if c is not None)
            current_ids = set(id(c) for c in self._cellList if c is not None)

            for i, parent_cell in enumerate(cellListCopy):
                if self._newCellLists is not None and i < len(self._newCellLists):
                    for spawned in self._newCellLists[i]:
                        _try_append(spawned)

                if parent_cell is not None and id(parent_cell) in current_ids:
                    _try_append(parent_cell)

            for cell in self._cellList:
                if cell is not None and id(cell) not in copied_set:
                    _try_append(cell)

            self._cellList = newCellList

    def addCell(self, cell):
        if cell is None:
            return

        with self._lock:
            if self._cellAlreadyExists(cell):
                return

            currentCell = self.getCurrentCell()

            if currentCell is None or self._newCellLists is None:
                self._cellList.append(cell)
                return

            cell_data = getattr(currentCell, "cellData", None)
            parentIndex = (
                cell_data.get("_executionOrder", -1)
                if isinstance(cell_data, dict)
                else -1
            )

            if 0 <= parentIndex < len(self._newCellLists):
                self._newCellLists[parentIndex].append(cell)
            elif len(self._newCellLists) > 0:
                self._newCellLists[-1].append(cell)
            else:
                self._cellList.append(cell)

    def _cellAlreadyExists(self, cell):
        with self._lock:
            target_brain_id = id(cell.cellBrain) if cell.cellBrain is not None else None
            target_data_id = id(cell.cellData) if cell.cellData is not None else None

            def _matches(existing):
                if existing is None:
                    return False
                ex_brain_id = (
                    id(existing.cellBrain) if existing.cellBrain is not None else None
                )
                ex_data_id = (
                    id(existing.cellData) if existing.cellData is not None else None
                )
                return (
                    target_brain_id is not None and target_brain_id == ex_brain_id
                ) or (
                    target_data_id is not None and target_data_id == ex_data_id
                )

            for livingCell in self._cellList:
                if _matches(livingCell):
                    return True

            if self._newCellLists is not None:
                for bucket in self._newCellLists:
                    for newCell in bucket:
                        if _matches(newCell):
                            return True

            return False

    def removeCell(self, cell):
        with self._lock:
            if cell in self._cellList:
                self._cellList.remove(cell)

    def getCurrentCell(self):
        return getattr(_threadLocal, "currentCell", None)

    def clearCells(self):
        with self._lock:
            self._cellList.clear()
        self._environment._executorClearedCells()

    def getCellCount(self):
        with self._lock:
            return len(self._cellList)

    def _listCellData(self):
        with self._lock:
            return [cell.cellData for cell in self._cellList if cell is not None]

    def cellsChangedManually(self):
        self._environment._cellsChangedManually()

    def close(self):
        with self._lock:
            if not self._shutdown:
                self._executor.shutdown(wait=True)
                self._shutdown = True

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass