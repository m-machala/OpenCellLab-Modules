from base_classes.CellExecutor import CellExecutor

# This class contains a list of all the currently living cells. 
# The cycleCells method uses a for loop to go through all of them and execute their code. 
class AsynchronousExecutor(CellExecutor):
    def __init__(self, environment):
        super().__init__(environment)
        self.cellList = []
        

    def selectCellBrainReference(self, cellBrain):
        self.selectedCellBrainReference = cellBrain

    def _cycleCells(self):
        cellListCopy = self.cellList.copy()
        for i in range(len(cellListCopy)):
            self.currentCell = cellListCopy[i]
            if self.currentCell == None or self.currentCell.cellBrain == None:
                continue
            self._environment._cellSwitched()
            if self.currentCell == None or self.currentCell.cellBrain == None:
                continue
            self.currentCell.execute()

        self._environment._cellsCycled()

    def addCell(self, cell):
        for livingCell in self.cellList:
            if(cell.cellBrain == livingCell.cellBrain or cell.cellData == livingCell.cellData):
                return
        insertionIndex = 0
        if self.currentCell != None:
            insertionIndex = self.cellList.index(self.currentCell)
        self.cellList.insert(insertionIndex, cell)

    def removeCell(self, cell):
        if self.currentCell == cell:
            self.currentCell = None
        self.cellList.remove(cell)
        
    def clearCells(self):
        self.currentCell = None
        self.cellList.clear()
        self._environment._executorClearedCells()

    def getCellCount(self):
        return(len(self.cellList))

    def getCells(self):
        return tuple(self.cellList)

    def _listCellData(self):
        dataList = []

        for cell in self.cellList:
            dataList.append(cell.cellData)

        return dataList
    
    def cellsChangedManually(self):
        self._environment._cellsChangedManually()
