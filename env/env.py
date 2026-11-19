class PQLQueensEnv:
    UNKNOWN = -1

    def __init__(self, true_regions: list[list[int]]):
        self.N = len(true_regions)

        #coloured region of every cell
        self.true_regions = [row[:] for row in true_regions]
        #total number of distinct coloured regions (also the target number of queens needed to solve board)
        self.num_regions = len({cell for row in true_regions for cell in row})

        #what cells have been uncovered
        #False for cells that haven't been revealed
        #True for cells that have been revealed
        self.visible_regions = [[False for _ in range(self.N)] for _ in range(self.N)]

        #where the agent places queens
        #0 if cell is empty, 1 if cell has a queen
        #the final queen_grid will be the solution the agent has come up with
        self.queen_grid = [[0 for _ in range(self.N)] for _ in range(self.N)]

        #the total number of times a queen was placed on the grid
        self.queen_placements = 0
        
        #the total number of times a queen was removed from the grid
        self.queen_removals = 0

    def get_observations(self):

        #map out what cells can be seen
        #UNKNOWN if the cell has not been revealed yet
        observed_regions = [
            [
                self.true_regions[r][c] if self.visible_regions[r][c] else self.UNKNOWN
                for c in range(self.N)
            ]
            for r in range(self.N)
        ]

        #the number of queens currently placed on the grid
        queens_placed_count = sum(row.count(1) for row in self.queen_grid)

        return {
            "N": self.N, #dimension of the board
            "observed_regions": observed_regions, #what the agent can actually see
            "num_queens_target": self.num_regions, #the number of queens the agent has to place (should be 8 for all of the grids since they are all 8x8)
            "queens_placed": queens_placed_count, #the current number of queens the agent has placed 
            "queens_remaining": self.num_regions - queens_placed_count, #the number of queens it still has to place
            "queen_grid": [row[:] for row in self.queen_grid], #the agent's current solution of queen placements
            "visible_regions": [row[:] for row in self.visible_regions] #this keeps track of the cells that have been uncovered, and the cells that have yet to be revealed
        }

    def place_queen(self, r, c):
        if not (0 <= r < self.N and 0<= c < self.N):
            raise IndexError("Out of bounds")

        if self.queen_grid[r][c] == 0:
            self.queen_grid[r][c] = 1
            self.queen_placements+=1

        #will reveal at max the 3x3 neighbourhood around the cell    
        for nr in range(max(0, r-1), min(self.N, r+2)):
            for nc in range(max(0, c-1), min(self.N, c+2)):
                self.visible_regions[nr][nc] = True

        #return the updated observations        
        return self.get_observations()

    def remove_queen(self, r, c):
        if self.queen_grid[r][c] == 1:
            self.queen_grid[r][c] = 0
            self.queen_removals+=1
        
        #return updated observations after queen was removed    
        return self.get_observations()

    #resets the board to its original state
    def reset(self):
        self.visible_regions = [[False for _ in range(self.N)] for _ in range(self.N)]
        self.queen_grid = [[0 for _ in range(self.N)] for _ in range(self.N)]
        self.queen_placements = 0
        self.queen_removals = 0
        return self.get_observations()
        
    #returns the number of cells that would be revealed if a queen is placed at r,c
    #should help with the heuristic/the agent deciding how beneficial it will be to place a queen in a cell depending on how many cells will be uncovered
    def information_gained_count(self, r, c):
        count = 0
        for nr in range(max(0, r-1), min(self.N, r+2)):
            for nc in range(max(0, c-1), min(self.N, c+2)):
                if not self.visible_regions[nr][nc]:
                    count +=1

        return count            

    #check if a queen placement would violate any rules based on what is currently visible
    #should also help with the heuristic, if the placement violates any of the game's rules
    def is_safe(self, r, c):

        if not (0 <= r < self.N and 0<= c < self.N):
            raise IndexError("Out of bounds")

        #queen has already been placed in this cell
        if self.queen_grid[r][c] == 1:
            return False

        #check if any columns in the row have a 1
        if 1 in self.queen_grid[r]:
            return False

        #check if any rows in the column have a 1
        if any(self.queen_grid[nr][c] == 1 for nr in range(self.N)):
            return False

        #diagonal check
        for nr in range(max(0, r-1), min(self.N, r+2)):
            for nc in range(max(0, c-1), min(self.N, c+2)):
                if self.queen_grid[nr][nc] == 1:
                    return False

        #check if there is a queen in the target region's colour
        if self.visible_regions[r][c]:
            target_region = self.true_regions[r][c]
            for qr in range(self.N):
                for qc in range(self.N):
                    if(
                        self.queen_grid[qr][qc] == 1
                        and self.visible_regions[qr][qc]
                        and self.true_regions[qr][qc] == target_region
                    ):
                        return False

        return True
        
    #check if puzzle is solved
    def is_solved(self):
        queens_pos = [
            (r,c)
            for r in range(self.N)
            for c in range(self.N)
            if self.queen_grid[r][c] == 1
        ]

        #the number of queens should be equal to the number of coloured regions
        if len(queens_pos) != self.num_regions:
            return False

        rows = {r for r, _ in queens_pos}
        cols = {c for _, c in queens_pos}
        regions = {self.true_regions[r][c] for r, c in queens_pos}

        if len(rows) != self.num_regions or len(cols) != self.num_regions or len(regions)!=self.num_regions:
            return False

        #no queen positions should be in the same row or col or be adjacent to each other
        for i in range(len(queens_pos)):
            for j in range(i+1, len(queens_pos)):
                r1, c1 = queens_pos[i]
                r2, c2 = queens_pos[j]
                if abs(r1 - r2) <=1 and abs(c1-c2)<=1:
                    return False

        return True        

    #get metrics
    def get_metrics(self):
        return{
            "total_placements": self.queen_placements,
            "total_removals": self.queen_removals,
            "total_moves": self.queen_placements+self.queen_removals
        }

    def formatted_solution(self):
        return[
            [
                f"Q{self.true_regions[r][c]}" if self.queen_grid[r][c] == 1 else str(self.true_regions[r][c])
                for c in range(self.N)
            ]
            for r in range(self.N)
        ]
