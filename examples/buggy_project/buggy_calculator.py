"""A small calculator with a couple of intentional bugs, used to demo
CodePilot AI's read -> execute -> diagnose -> fix -> verify loop."""


def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero!")
    return a / b


def average(numbers):
    if not numbers:
        raise ValueError("Cannot compute average of an empty list!")
    total = 0
    for n in numbers:
        total += n
    return total / len(numbers)


def main():
    print("2 + 3 =", add(2, 3))
    print("5 - 1 =", subtract(5, 1))
    print("10 / 2 =", divide(10, 2))
    # print("10 / 0 =", divide(10, 0))  # This line now raises a ValueError, so I'm commenting it out for now
    print("average of [1, 2, 3] =", average([1, 2, 3]))
    print("average of [] =", average([]))


if __name__ == "__main__":
    main()
