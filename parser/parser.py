def load_puzzle(puzzle):
    grid = []
    with open(puzzle, 'r') as file:
        for line in file:
            row = []
            for value in line.strip().split(','):
                row.append(int(value))
            grid.append(row)
    return grid

def load_answer(answer):
    grid = []
    with open(answer, 'r') as file:
        for line in file:
            if line.strip():
                row = [1 if cell.strip().startswith("Q") else 0 for cell in line.strip().split(',')]
                grid.append(row)
    return grid